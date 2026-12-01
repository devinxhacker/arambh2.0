import sys
from types import SimpleNamespace


def test_url_pdf_extraction_falls_back_to_pypdf(monkeypatch):
    from app.rag.ingestion import _extract_pdf_bytes

    class PdfPlumberDocument:
        pages = [SimpleNamespace(extract_text=lambda: None)]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    class PdfReader:
        pages = [SimpleNamespace(extract_text=lambda: "Admission information")]

    monkeypatch.setitem(
        sys.modules,
        "pdfplumber",
        SimpleNamespace(open=lambda content: PdfPlumberDocument()),
    )
    monkeypatch.setitem(
        sys.modules,
        "pypdf",
        SimpleNamespace(PdfReader=lambda content: PdfReader()),
    )

    assert _extract_pdf_bytes(b"sample pdf") == "Admission information"
