"""Tests for crawler spider."""
import asyncio


def test_normalize_url():
    from app.spider import ArambhSpider
    spider = ArambhSpider("https://coep.org.in", max_depth=2, max_pages=10)

    # Should normalize relative URLs
    result = spider.normalize_url("/admissions", "https://coep.org.in/page")
    assert result == "https://coep.org.in/admissions"

    # Should reject external URLs
    result = spider.normalize_url("https://google.com/page", "https://coep.org.in/")
    assert result is None

    # Should reject image files
    result = spider.normalize_url("/logo.png", "https://coep.org.in/")
    assert result is None


def test_url_hash():
    from app.spider import ArambhSpider
    spider = ArambhSpider("https://coep.org.in", max_depth=2, max_pages=10)
    h1 = spider.url_hash("https://coep.org.in/fees")
    h2 = spider.url_hash("https://coep.org.in/fees")
    assert h1 == h2
    h3 = spider.url_hash("https://coep.org.in/placements")
    assert h1 != h3


def test_html_extractor_tables():
    from app.extractors.html_extractor import extract_tables_as_text
    html = """
    <table>
        <tr><th>Branch</th><th>Fees</th></tr>
        <tr><td>CSE</td><td>95000</td></tr>
        <tr><td>ME</td><td>92000</td></tr>
    </table>
    """
    tables = extract_tables_as_text(html)
    assert len(tables) == 1
    assert "CSE" in tables[0]
    assert "95000" in tables[0]


def test_missing_robots_txt_allows_crawling():
    from app.spider import ArambhSpider
    import httpx

    class UnavailableRobots:
        async def get(self, *args, **kwargs):
            request = httpx.Request("GET", "https://coep.org.in/robots.txt")
            raise httpx.ConnectError("robots.txt unavailable", request=request)

    spider = ArambhSpider("https://coep.org.in")
    asyncio.run(spider.init_robots(UnavailableRobots()))

    assert spider.can_fetch("https://coep.org.in/admissions")


def test_crawl_enforces_page_cap_and_reports_progress():
    from app.spider import ArambhSpider

    spider = ArambhSpider("https://coep.org.in", max_depth=2, max_pages=3)
    spider.can_fetch = lambda url: True
    progress = []

    async def report_progress(job_id, pages_crawled):
        progress.append((job_id, pages_crawled))

    async def fetch_page(client, url):
        html = (
            '<a href="/page-1">1</a><a href="/page-2">2</a>'
            '<a href="/page-3">3</a><a href="/page-4">4</a>'
            if url.endswith("/")
            else "<html></html>"
        )
        return {"url": url, "type": "html", "html": html, "text": "Page content"}

    spider.progress_callback = report_progress
    spider.fetch_page = fetch_page
    asyncio.run(
        spider._crawl_recursive(
            client=None,
            url="https://coep.org.in/",
            depth=0,
            job_id="job-1",
            college_id=None,
        )
    )

    assert len(spider.visited) == 3
    assert len(spider.pages) == 3
    assert progress == [("job-1", 1), ("job-1", 2), ("job-1", 3)]


def mock_job_store(monkeypatch, spider_module):
    class JobStore:
        def __init__(self):
            self.finished = []

        async def mark_running(self, job_id):
            self.job_id = job_id

        async def update_progress(self, job_id, pages_crawled):
            pass

        async def finish(self, **kwargs):
            self.finished.append(kwargs)

        def close(self):
            pass

    store = JobStore()
    monkeypatch.setattr(spider_module, "CrawlerJobStore", lambda: store)
    return store


def test_crawl_site_sends_extracted_text_and_reports_indexing_failure(monkeypatch):
    import app.spider as spider_module
    store = mock_job_store(monkeypatch, spider_module)

    page = {
        "url": "https://coep.org.in/admissions",
        "type": "html",
        "text": "Admissions information extracted by the crawler.",
    }
    pdf_page = {
        "url": "https://coep.org.in/admission-guide.pdf",
        "type": "pdf",
        "content": b"%PDF-1.0",
    }

    async def crawl(self, job_id, college_id=None):
        return [page, pdf_page]

    class IngestResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"status": "failed", "error": "No indexable text extracted"}

    class IngestClient:
        requests = []

        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            self.requests.append((url, kwargs))
            return IngestResponse()

    monkeypatch.setattr(spider_module.ArambhSpider, "crawl", crawl)
    monkeypatch.setattr(spider_module.httpx, "AsyncClient", IngestClient)

    result = asyncio.run(
        spider_module.crawl_site("valid-job-id", "https://coep.org.in", "college-1")
    )

    assert result["status"] == "failed"
    assert result["pages_indexed"] == 0
    assert result["error_count"] == 2
    assert result["errors"] == [
        "https://coep.org.in/admissions: No indexable text extracted",
        "https://coep.org.in/admission-guide.pdf: No indexable text extracted",
    ]
    assert store.finished[0]["status"] == "failed"
    assert IngestClient.requests[0][1]["json"] == {
        "url": page["url"],
        "college_id": "college-1",
        "text": page["text"],
    }
    assert IngestClient.requests[1][1]["json"] == {
        "url": pdf_page["url"],
        "college_id": "college-1",
        "text": None,
    }


def test_crawl_site_reports_successful_indexing(monkeypatch):
    import app.spider as spider_module
    store = mock_job_store(monkeypatch, spider_module)

    async def crawl(self, job_id, college_id=None):
        return [{
            "url": "https://coep.org.in/admissions",
            "type": "html",
            "text": "Admissions information extracted by the crawler.",
        }]

    class IngestResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"status": "indexed", "chunk_count": 2}

    class IngestClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            return IngestResponse()

    monkeypatch.setattr(spider_module.ArambhSpider, "crawl", crawl)
    monkeypatch.setattr(spider_module.httpx, "AsyncClient", IngestClient)

    result = asyncio.run(
        spider_module.crawl_site("valid-job-id", "https://coep.org.in")
    )

    assert result == {
        "status": "completed",
        "pages_crawled": 1,
        "pages_indexed": 1,
        "error_count": 0,
        "errors": [],
    }
    assert store.finished[0]["status"] == "completed"


def test_crawl_site_marks_partial_indexing(monkeypatch):
    import app.spider as spider_module
    mock_job_store(monkeypatch, spider_module)
    pages = [
        {
            "url": "https://coep.org.in/admissions",
            "type": "html",
            "text": "Admissions information extracted by the crawler.",
        },
        {
            "url": "https://coep.org.in/fees",
            "type": "html",
            "text": "Fee information extracted by the crawler.",
        },
    ]

    async def crawl(self, job_id, college_id=None):
        return pages

    class IngestResponse:
        def __init__(self, result):
            self.result = result

        def raise_for_status(self):
            pass

        def json(self):
            return self.result

    class IngestClient:
        def __init__(self, *args, **kwargs):
            self.requests = 0

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, **kwargs):
            self.requests += 1
            return IngestResponse(
                {"status": "indexed", "chunk_count": 1}
                if self.requests == 1
                else {"status": "failed", "error": "Source was empty"}
            )

    monkeypatch.setattr(spider_module.ArambhSpider, "crawl", crawl)
    monkeypatch.setattr(spider_module.httpx, "AsyncClient", IngestClient)

    result = asyncio.run(spider_module.crawl_site("valid-job-id", "https://coep.org.in"))

    assert result["status"] == "completed_with_errors"
    assert result["pages_crawled"] == 2
    assert result["pages_indexed"] == 1
    assert result["error_count"] == 1


def test_index_page_retries_transient_ai_failure(monkeypatch):
    import httpx
    import app.spider as spider_module

    monkeypatch.setenv("CRAWLER_INDEX_RETRIES", "1")

    async def no_wait(seconds):
        pass

    monkeypatch.setattr(spider_module.asyncio, "sleep", no_wait)

    class Response:
        def __init__(self, status_code):
            self.status_code = status_code

        def raise_for_status(self):
            if self.status_code >= 400:
                request = httpx.Request("POST", "http://ai-services/ai/ingest/url")
                response = httpx.Response(self.status_code, request=request)
                raise httpx.HTTPStatusError(
                    "temporary indexing error",
                    request=request,
                    response=response,
                )

        def json(self):
            return {"status": "indexed", "chunk_count": 1}

    class Client:
        calls = 0

        async def post(self, url, **kwargs):
            self.calls += 1
            return Response(503 if self.calls == 1 else 200)

    result = asyncio.run(
        spider_module._index_page(
            Client(),
            asyncio.Semaphore(1),
            {
                "url": "https://coep.org.in/admissions",
                "type": "html",
                "text": "Admissions information extracted by the crawler.",
            },
            None,
        )
    )

    assert result == (True, None)
