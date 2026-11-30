"""Tests for crawler spider."""
import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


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

    class UnavailableRobots:
        async def get(self, *args, **kwargs):
            raise OSError("robots.txt unavailable")

    spider = ArambhSpider("https://coep.org.in")
    asyncio.run(spider.init_robots(UnavailableRobots()))

    assert spider.can_fetch("https://coep.org.in/admissions")


def test_crawl_site_sends_extracted_text_and_reports_indexing_failure(monkeypatch):
    import app.spider as spider_module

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
        spider_module.crawl_site("invalid-object-id", "https://coep.org.in", "college-1")
    )

    assert result["status"] == "failed"
    assert result["pages_indexed"] == 0
    assert result["errors"] == [
        "https://coep.org.in/admissions: No indexable text extracted",
        "https://coep.org.in/admission-guide.pdf: No indexable text extracted",
    ]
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
        spider_module.crawl_site("invalid-object-id", "https://coep.org.in")
    )

    assert result == {
        "status": "completed",
        "pages_crawled": 1,
        "pages_indexed": 1,
        "errors": [],
    }
