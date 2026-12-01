"""
Async web spider with robots.txt handling, rate limiting, and deduplication.
"""
import asyncio, logging, hashlib, os, time
from typing import Awaitable, Callable, Set, List, Dict, Any, Optional
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse
from urllib.robotparser import RobotFileParser
import httpx
import trafilatura
from bs4 import BeautifulSoup
from datetime import datetime
from app.db import CrawlerJobStore

logger = logging.getLogger(__name__)

RATE_LIMIT = max(0.0, float(os.getenv("CRAWLER_RATE_LIMIT_DELAY", "2.0")))
CONCURRENT = max(1, int(os.getenv("CRAWLER_CONCURRENT_REQUESTS", "5")))
TIMEOUT = max(1, int(os.getenv("CRAWLER_TIMEOUT", "30")))
MAX_RETRIES = max(0, int(os.getenv("CRAWLER_MAX_RETRIES", "3")))
MAX_DOWNLOAD_BYTES = max(
    1,
    int(os.getenv("CRAWLER_MAX_DOWNLOAD_BYTES", str(30 * 1024 * 1024))),
)
USER_AGENT = os.getenv("USER_AGENT", "ArambhBot/1.0")


class ArambhSpider:
    def __init__(
        self,
        base_url: str,
        max_depth: int = 3,
        max_pages: int = 100,
        progress_callback: Optional[Callable[[str, int], Awaitable[None]]] = None,
    ):
        try:
            parsed_base = urlparse(base_url)
            _ = parsed_base.port
        except ValueError as exc:
            raise ValueError("Crawler URL has an invalid authority") from exc
        if (
            parsed_base.scheme not in {"http", "https"}
            or not parsed_base.hostname
            or parsed_base.username
            or parsed_base.password
        ):
            raise ValueError("Crawler URL must be an absolute HTTP or HTTPS URL")
        self.base_url = base_url
        self.domain = parsed_base.hostname.lower()
        self.base_host = self._normalize_host(self.domain)
        self.max_depth = max(0, max_depth)
        self.max_pages = max(1, max_pages)
        self.visited: Set[str] = set()
        self.url_hashes: Set[str] = set()
        self.semaphore = asyncio.Semaphore(CONCURRENT)
        self.rate_limit_lock = asyncio.Lock()
        self.last_request_started = 0.0
        self.progress_callback = progress_callback
        self.errors: List[str] = []
        self.robots = RobotFileParser()
        self.pages: List[Dict] = []

    @staticmethod
    def _normalize_host(host: str) -> str:
        return host.lower().removeprefix("www.")

    def _is_internal_host(self, host: str) -> bool:
        normalized = self._normalize_host(host)
        return normalized == self.base_host or normalized.endswith(f".{self.base_host}")

    async def init_robots(self, client: httpx.AsyncClient):
        robots_url = f"{urlparse(self.base_url).scheme}://{urlparse(self.base_url).netloc}/robots.txt"
        try:
            resp = await client.get(robots_url, timeout=10.0)
            if resp.status_code < 400:
                self.robots.parse(resp.text.splitlines())
            else:
                self.robots.parse([])
        except httpx.RequestError as exc:
            logger.warning("Could not retrieve robots.txt for %s: %s", self.domain, exc)
            self.robots.parse([])  # No robots.txt — proceed

    def can_fetch(self, url: str) -> bool:
        return self.robots.can_fetch(USER_AGENT, url)

    def normalize_url(self, url: str, base: str) -> Optional[str]:
        try:
            full = urljoin(base, url)
            parsed = urlparse(full)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                return None
            if not self._is_internal_host(parsed.hostname):
                return None
            if any(ext in parsed.path.lower() for ext in [
                ".jpg", ".jpeg", ".png", ".gif", ".css", ".js", ".ico", ".svg",
                ".woff", ".woff2", ".ttf", ".zip", ".exe",
            ]):
                return None
            query = [
                (key, value)
                for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                if not key.lower().startswith("utm_")
                and key.lower() not in {"fbclid", "gclid", "mc_cid", "mc_eid"}
            ]
            clean = parsed._replace(
                netloc=parsed.netloc.lower(),
                query=urlencode(query, doseq=True),
                fragment="",
            ).geturl()
            return clean
        except Exception:
            return None

    def url_hash(self, url: str) -> str:
        return hashlib.md5(url.encode()).hexdigest()

    async def _wait_for_rate_limit(self) -> None:
        async with self.rate_limit_lock:
            elapsed = time.monotonic() - self.last_request_started
            delay = max(0.0, RATE_LIMIT - elapsed)
            if delay:
                await asyncio.sleep(delay)
            self.last_request_started = time.monotonic()

    async def fetch_page(self, client: httpx.AsyncClient, url: str) -> Optional[Dict]:
        async with self.semaphore:
            for attempt in range(MAX_RETRIES + 1):
                await self._wait_for_rate_limit()
                try:
                    async with client.stream(
                        "GET",
                        url,
                        timeout=TIMEOUT,
                        headers={"User-Agent": USER_AGENT},
                        follow_redirects=True,
                    ) as response:
                        content_type = response.headers.get("content-type", "").lower()
                        if response.status_code == 429 or 500 <= response.status_code < 600:
                            if attempt < MAX_RETRIES:
                                retry_after = response.headers.get("retry-after")
                                delay = (
                                    min(float(retry_after), 30.0)
                                    if retry_after and retry_after.isdigit()
                                    else 2 ** attempt
                                )
                                await asyncio.sleep(delay)
                                continue
                        if response.status_code != 200:
                            self.errors.append(f"{url}: HTTP {response.status_code}")
                            return None
                        if "text/html" not in content_type and "application/pdf" not in content_type:
                            return None

                        final_url = str(response.url)
                        if not self._is_internal_host(urlparse(final_url).hostname or ""):
                            self.errors.append(f"{url}: redirected outside the allowed site")
                            return None

                        content = bytearray()
                        async for chunk in response.aiter_bytes():
                            if len(content) + len(chunk) > MAX_DOWNLOAD_BYTES:
                                self.errors.append(
                                    f"{url}: response exceeded the {MAX_DOWNLOAD_BYTES}-byte download limit"
                                )
                                return None
                            content.extend(chunk)
                        response_content = bytes(content)
                        encoding = response.encoding or "utf-8"

                    if "application/pdf" in content_type or urlparse(final_url).path.lower().endswith(".pdf"):
                        return {
                            "url": final_url,
                            "type": "pdf",
                            "content": response_content,
                            "html": None,
                        }

                    html = response_content.decode(encoding, errors="replace")
                    content_hash = hashlib.md5(html.encode()).hexdigest()
                    if content_hash in self.url_hashes:
                        return None
                    self.url_hashes.add(content_hash)

                    soup = BeautifulSoup(html, "html.parser")
                    title = soup.find("title")
                    title_text = title.get_text(strip=True) if title else final_url
                    text = trafilatura.extract(html, include_tables=True) or ""
                    if len(text.strip()) < 80:
                        for element in soup(["script", "style", "noscript", "svg"]):
                            element.decompose()
                        fallback_text = soup.get_text(separator="\n", strip=True)
                        if len(fallback_text) > len(text):
                            text = fallback_text

                    return {
                        "url": final_url,
                        "type": "html",
                        "title": title_text,
                        "text": text,
                        "html": html[:50000],
                        "fetched_at": datetime.utcnow().isoformat(),
                    }
                except httpx.RequestError as exc:
                    if attempt < MAX_RETRIES:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    self.errors.append(f"{url}: request failed after {MAX_RETRIES + 1} attempts ({exc})")
                    logger.warning("Failed to fetch %s after retries: %s", url, exc)
                    return None
                except (UnicodeDecodeError, ValueError) as exc:
                    self.errors.append(f"{url}: content could not be decoded ({exc})")
                    logger.warning("Could not decode %s: %s", url, exc)
                    return None
            return None

    def extract_links(self, html: str, base_url: str) -> List[str]:
        soup = BeautifulSoup(html, "html.parser")
        links = []
        for tag in soup.find_all("a", href=True):
            normalized = self.normalize_url(tag["href"], base_url)
            if normalized and normalized not in self.visited:
                links.append(normalized)
        return links

    async def crawl(self, job_id: str, college_id: Optional[str] = None) -> List[Dict]:
        limits = httpx.Limits(
            max_connections=CONCURRENT,
            max_keepalive_connections=CONCURRENT,
        )
        async with httpx.AsyncClient(timeout=TIMEOUT, limits=limits) as client:
            await self.init_robots(client)
            await self._crawl_recursive(client, self.base_url, 0, job_id, college_id)
        logger.info(
            "Crawl finished for %s: fetched %s pages, %s errors",
            self.base_url,
            len(self.pages),
            len(self.errors),
        )
        return self.pages

    async def _crawl_recursive(
        self, client: httpx.AsyncClient, url: str, depth: int,
        job_id: str, college_id: Optional[str]
    ):
        if depth > self.max_depth or len(self.visited) >= self.max_pages:
            return
        if url in self.visited:
            return
        if not self.can_fetch(url):
            logger.debug(f"robots.txt disallows: {url}")
            return

        self.visited.add(url)
        page = await self.fetch_page(client, url)
        if not page:
            return

        page["college_id"] = college_id
        page["depth"] = depth
        self.pages.append(page)

        if self.progress_callback:
            await self.progress_callback(job_id, len(self.pages))

        # Recurse into links
        if page.get("html") and depth < self.max_depth:
            links = self.extract_links(page["html"], url)
            tasks = [
                self._crawl_recursive(client, link, depth + 1, job_id, college_id)
                for link in links[:20]  # Limit branching
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            for link, result in zip(links[:20], results):
                if isinstance(result, Exception):
                    self.errors.append(f"{link}: crawl failed ({result})")
                    logger.warning("Failed to crawl %s: %s", link, result)


async def crawl_site(
    job_id: str, url: str,
    college_id: Optional[str] = None,
    max_depth: int = 3,
    max_pages: int = 100,
):
    """Main crawl entry point — crawl site and ingest results."""
    store = CrawlerJobStore()
    marked_running = False
    spider: Optional[ArambhSpider] = None
    pages: List[Dict] = []
    indexed = 0
    errors: List[str] = []
    try:
        await store.mark_running(job_id)
        marked_running = True
        spider = ArambhSpider(
            url,
            max_depth=max_depth,
            max_pages=max_pages,
            progress_callback=store.update_progress,
        )
        pages = await spider.crawl(job_id=job_id, college_id=college_id)
        errors.extend(spider.errors)
        if not pages:
            errors.append("The crawl fetched no indexable pages.")

        index_concurrency = max(1, int(os.getenv("CRAWLER_INDEX_CONCURRENCY", "3")))
        index_semaphore = asyncio.Semaphore(index_concurrency)
        limits = httpx.Limits(
            max_connections=index_concurrency,
            max_keepalive_connections=index_concurrency,
        )
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(connect=15.0, read=180.0, write=30.0, pool=15.0),
            limits=limits,
        ) as client:
            results = await asyncio.gather(
                *(
                    _index_page(client, index_semaphore, page, college_id)
                    for page in pages
                ),
                return_exceptions=True,
            )
        for page, result in zip(pages, results):
            if isinstance(result, Exception):
                errors.append(f"{page['url']}: unexpected indexing error ({result})")
                continue
            was_indexed, error = result
            if was_indexed:
                indexed += 1
            elif error:
                errors.append(f"{page['url']}: {error}")

        status = (
            "failed" if indexed == 0
            else "completed_with_errors" if errors
            else "completed"
        )
        await store.finish(
            job_id=job_id,
            status=status,
            pages_crawled=len(pages),
            pages_indexed=indexed,
            error_message="\n".join(errors[:40])[:8000] if errors else None,
        )
        return {
            "status": status,
            "pages_crawled": len(pages),
            "pages_indexed": indexed,
            "error_count": len(errors),
            "errors": errors[:40],
        }
    except Exception as exc:
        if marked_running:
            await store.finish(
                job_id=job_id,
                status="failed",
                pages_crawled=len(pages),
                pages_indexed=indexed,
                error_message=str(exc)[:8000],
            )
        raise
    finally:
        store.close()


async def _index_page(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    page: Dict[str, Any],
    college_id: Optional[str],
) -> tuple[bool, Optional[str]]:
    page_text = page.get("text")
    if page.get("type") != "pdf" and (not isinstance(page_text, str) or not page_text.strip()):
        return False, "No extractable text found"

    url = f"{os.getenv('AI_SERVICE_URL', 'http://ai-services:8001')}/ai/ingest/url"
    payload = {
        "url": page["url"],
        "college_id": college_id,
        "text": page_text if page.get("type") != "pdf" else None,
    }
    headers = {"X-Internal-Token": os.getenv("JWT_SECRET_KEY", "")}
    retries = max(0, int(os.getenv("CRAWLER_INDEX_RETRIES", "2")))

    async with semaphore:
        for attempt in range(retries + 1):
            try:
                response = await client.post(url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
                if result.get("status") == "indexed" and result.get("chunk_count", 0) > 0:
                    return True, None
                return False, result.get("error", "No chunks were indexed")
            except httpx.HTTPStatusError as exc:
                retryable = exc.response.status_code == 429 or exc.response.status_code >= 500
                if retryable and attempt < retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                return False, f"AI indexing returned HTTP {exc.response.status_code}"
            except (httpx.RequestError, ValueError) as exc:
                if attempt < retries:
                    await asyncio.sleep(2 ** attempt)
                    continue
                return False, f"AI indexing failed after {retries + 1} attempts: {exc}"
    return False, "AI indexing retries were exhausted"
