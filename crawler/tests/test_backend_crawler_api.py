"""Backend crawler enqueue failure tests."""
import asyncio
import importlib.util
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import httpx
import pytest
from fastapi import HTTPException


def test_failed_enqueue_marks_job_failed_and_returns_gateway_error(monkeypatch):
    import app

    core = ModuleType("app.core")
    core.__path__ = []
    security = ModuleType("app.core.security")
    security.get_current_admin = lambda: None
    config = ModuleType("app.core.config")
    config.settings = SimpleNamespace(CRAWLER_SERVICE_URL="http://crawler:8000")

    class Collection:
        job = None
        updates = []

        async def insert_one(self, job):
            self.job = job
            return SimpleNamespace(inserted_id="job-id-123")

        async def update_one(self, query, update):
            self.updates.append((query, update))

    collection = Collection()
    database = ModuleType("app.core.database")
    database.get_collection = lambda name: collection

    monkeypatch.setattr(app, "core", core, raising=False)
    monkeypatch.setitem(sys.modules, "app.core", core)
    monkeypatch.setitem(sys.modules, "app.core.security", security)
    monkeypatch.setitem(sys.modules, "app.core.config", config)
    monkeypatch.setitem(sys.modules, "app.core.database", database)

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def post(self, url, json, headers=None):
            request = httpx.Request("POST", url)
            response = httpx.Response(503, request=request)
            response.raise_for_status()

    monkeypatch.setattr(httpx, "AsyncClient", Client)

    source = Path(__file__).parents[2] / "backend/app/api/routes/crawler.py"
    spec = importlib.util.spec_from_file_location("backend_crawler_route_under_test", source)
    routes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(routes)

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            routes.start_crawl(
                routes.CrawlRequest(url="https://coep.org.in"),
                current_user={"_id": "admin-1"},
            )
        )

    assert exc.value.status_code == 502
    assert collection.job["status"] == "pending"
    assert collection.updates[0][0] == {"_id": "job-id-123"}
    assert collection.updates[0][1]["$set"]["status"] == "failed"
    assert "error_message" in collection.updates[0][1]["$set"]
