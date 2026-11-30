"""Integration contract tests for the crawler-to-AI ingestion handoff."""
import asyncio
import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def _load_ingestion_with_mocks(monkeypatch, chunk_text, upsert_chunks):
    import app

    rag = ModuleType("app.rag")
    rag.__path__ = []
    chunker = ModuleType("app.rag.chunker")
    chunker.chunk_text = chunk_text
    vector_store = ModuleType("app.rag.vector_store")

    async def replace_source_chunks(chunks, source_url=None, source_file=None):
        received["source_url"] = source_url
        received["source_file"] = source_file
        return await upsert_chunks(chunks)

    vector_store.replace_source_chunks = replace_source_chunks

    monkeypatch.setattr(app, "rag", rag, raising=False)
    monkeypatch.setitem(sys.modules, "app.rag", rag)
    monkeypatch.setitem(sys.modules, "app.rag.chunker", chunker)
    monkeypatch.setitem(sys.modules, "app.rag.vector_store", vector_store)

    source = Path(__file__).parents[2] / "ai-services/app/rag/ingestion.py"
    spec = importlib.util.spec_from_file_location("ai_ingestion_under_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_ai_ingestion_indexes_text_extracted_by_crawler(monkeypatch):
    received = {}

    def chunk_text(text, metadata):
        received["text"] = text
        received["metadata"] = metadata
        return [{"text": text, "chunk_index": 0, **metadata}]

    async def upsert_chunks(chunks):
        received["chunks"] = chunks
        return 1

    ingestion = _load_ingestion_with_mocks(monkeypatch, chunk_text, upsert_chunks)
    result = asyncio.run(
        ingestion.ingest_url(
            url="https://coep.org.in/admissions",
            college_id="college-1",
            text="Admissions content extracted by the crawler.",
        )
    )

    assert result == {
        "status": "indexed",
        "chunk_count": 1,
        "url": "https://coep.org.in/admissions",
    }
    assert received["text"] == "Admissions content extracted by the crawler."
    assert received["metadata"]["college_id"] == "college-1"
    assert received["metadata"]["source_url"] == "https://coep.org.in/admissions"
    assert received["source_url"] == "https://coep.org.in/admissions"
    assert len(received["chunks"]) == 1


def test_ai_ingestion_does_not_upsert_when_text_has_no_indexable_chunks(monkeypatch):
    async def unexpected_upsert(chunks):
        raise AssertionError("empty chunks must not be sent to the vector store")

    ingestion = _load_ingestion_with_mocks(
        monkeypatch, lambda text, metadata: [], unexpected_upsert
    )
    result = asyncio.run(
        ingestion.ingest_url(url="https://coep.org.in/admissions", text="Some content")
    )

    assert result["status"] == "failed"
    assert result["chunk_count"] == 0


def test_ai_ingestion_extracts_and_indexes_pdf_urls(monkeypatch):
    received_text = []

    def chunk_text(text, metadata):
        received_text.append(text)
        return [{"text": text, "chunk_index": 0, **metadata}]

    async def upsert_chunks(chunks):
        return len(chunks)

    class PdfPage:
        def extract_text(self):
            return "Text extracted from a college admission guide PDF."

    class PdfReader:
        def __init__(self, content):
            assert content.read() == b"%PDF"
            self.pages = [PdfPage()]

    class Response:
        headers = {"content-type": "application/pdf"}
        content = b"%PDF"

        def raise_for_status(self):
            pass

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def get(self, *args, **kwargs):
            return Response()

    import httpx

    monkeypatch.setattr(httpx, "AsyncClient", Client)
    pypdf = ModuleType("pypdf")
    pypdf.PdfReader = PdfReader
    monkeypatch.setitem(sys.modules, "pypdf", pypdf)
    ingestion = _load_ingestion_with_mocks(monkeypatch, chunk_text, upsert_chunks)

    result = asyncio.run(
        ingestion.ingest_url(url="https://coep.org.in/admission-guide.pdf")
    )

    assert result["status"] == "indexed"
    assert result["chunk_count"] == 1
    assert received_text == ["Text extracted from a college admission guide PDF."]
