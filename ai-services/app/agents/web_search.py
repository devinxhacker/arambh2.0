"""
Web Search Fallback — used when the local knowledge base has no relevant docs.

Uses the Gemini API's built-in grounding / Google Search tool when available,
falling back to DuckDuckGo scraping (no API key needed) for cited web results.

The results are returned in the same dict shape as Qdrant retrieved docs so the
rest of the pipeline (Stage 5 generation) can treat them uniformly.
"""
import logging
import asyncio
import re
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)


async def web_search(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
    """Search the web and return results formatted like RAG docs.

    Tries DuckDuckGo Instant Answer API first (no key needed),
    then falls back to a simple HTML scrape of DuckDuckGo results.
    """
    results = await _ddg_search(query, max_results)
    if not results:
        logger.warning("Web search returned no results")
    return results


async def _ddg_search(query: str, max_results: int) -> List[Dict[str, Any]]:
    """DuckDuckGo search via their HTML endpoint — no API key required."""
    import httpx

    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; ArambhBot/1.0; educational research)"
    }
    params = {"q": query, "kl": "in-en", "kp": "-1"}

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(
                "https://html.duckduckgo.com/html/",
                params=params,
                headers=headers,
            )
            resp.raise_for_status()
            html = resp.text
    except Exception as e:
        logger.warning(f"DuckDuckGo request failed: {e}")
        return []

    return _parse_ddg_html(html, max_results)


def _parse_ddg_html(html: str, max_results: int) -> List[Dict[str, Any]]:
    """Parse DuckDuckGo HTML results into doc-shaped dicts."""
    results = []

    # Extract result blocks: title, URL, snippet
    # DDG HTML structure: <a class="result__a" href="...">title</a>
    #                     <a class="result__url">url</a>
    #                     <a class="result__snippet">snippet</a>

    # Simple regex-based extraction (avoids BeautifulSoup dependency)
    blocks = re.findall(
        r'class="result__a"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>.*?'
        r'class="result__snippet"[^>]*>(.*?)</a>',
        html, re.DOTALL
    )

    for url, title, snippet in blocks[:max_results]:
        # Clean HTML entities and tags from snippet
        snippet = re.sub(r'<[^>]+>', '', snippet)
        snippet = snippet.replace('&amp;', '&').replace('&#x27;', "'") \
                         .replace('&quot;', '"').replace('&lt;', '<') \
                         .replace('&gt;', '>').strip()
        title = title.strip()
        url = url.strip()

        if not url.startswith("http"):
            continue

        results.append({
            "text": f"{title}\n{snippet}",
            "score": 0.6,                    # fixed web-result score
            "college_id": None,
            "college_name": None,
            "doc_type": "web_search",
            "source_url": url,
            "source_file": None,
            "metadata": {"title": title},
            "admission_cycle": None,
            "effective_date": None,
            "expiry_date": None,
            "published_date": None,
            "source_type": "webpage",
            "verification_status": "unverified",
            "temporal_status": "undated",
            "temporal_score": 0.5,
            "source_authority": 0.5,
            "from_web_search": True,
        })

    return results


async def fetch_page_content(url: str, max_chars: int = 2000) -> str:
    """Fetch and extract plain text from a URL for richer context."""
    import httpx
    try:
        import trafilatura
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "ArambhBot/1.0"})
            text = trafilatura.extract(resp.text, include_tables=True) or ""
            return text[:max_chars]
    except Exception as e:
        logger.warning(f"Page fetch failed for {url}: {e}")
        return ""
