"""Document ingestion pipeline — PDF, DOCX, TXT extraction → chunk → embed → index.

Stage 1 enhancement: ingestion now accepts temporal metadata (admission_cycle,
effective_date, expiry_date, published_date, source_type, verification_status)
and propagates it to every chunk stored in Qdrant, enabling Stage 2
temporal-aware retrieval.
"""
import os, logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)
MAX_URL_DOWNLOAD_BYTES = max(
    1,
    int(os.getenv("CRAWLER_MAX_DOWNLOAD_BYTES", str(30 * 1024 * 1024))),
)


async def extract_text_from_file(file_path: str) -> str:
    """Extract text from PDF, DOCX, or TXT files."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        return await _extract_pdf(file_path)
    elif ext == ".docx":
        return await _extract_docx(file_path)
    elif ext in [".txt", ".md", ".csv"]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported file type: {ext}")


async def _extract_pdf(file_path: str) -> str:
    import asyncio
    def _sync():
        try:
            import pdfplumber
            with pdfplumber.open(file_path) as pdf:
                pages = []
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        pages.append(text)
                return "\n\n".join(pages)
        except Exception:
            import pypdf
            reader = pypdf.PdfReader(file_path)
            return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    return await asyncio.to_thread(_sync)


def _extract_pdf_bytes(content: bytes) -> str:
    from io import BytesIO

    try:
        import pdfplumber
        with pdfplumber.open(BytesIO(content)) as pdf:
            text = "\n\n".join(
                page_text
                for page in pdf.pages
                if (page_text := page.extract_text())
            )
        if text.strip():
            return text
    except Exception as exc:
        logger.warning("pdfplumber URL extraction failed, trying pypdf: %s", exc)

    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(content))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except Exception as exc:
        logger.warning("pypdf URL extraction failed: %s", exc)
        raise ValueError("Could not extract text from PDF URL") from exc


async def _extract_docx(file_path: str) -> str:
    import asyncio
    def _sync():
        from docx import Document
        doc = Document(file_path)
        return "\n".join(para.text for para in doc.paragraphs if para.text.strip())
    return await asyncio.to_thread(_sync)


async def ingest_file(
    document_id: str,
    file_path: str,
    college_id: Optional[str] = None,
    document_type: str = "general",
    college_name: Optional[str] = None,
    # Stage 1: Temporal metadata fields
    admission_cycle: Optional[str] = None,
    effective_date: Optional[str] = None,
    expiry_date: Optional[str] = None,
    published_date: Optional[str] = None,
    source_type: str = "general",          # "official_notice"|"webpage"|"brochure"|"general"
    verification_status: str = "unverified",
) -> Dict[str, Any]:
    """Full ingestion pipeline for a local file.

    Stage 1: All temporal metadata fields are attached to every chunk so
    Qdrant can later filter by admission_cycle for temporally-aware retrieval.
    """
    from app.rag.chunker import chunk_text
    from app.rag.vector_store import replace_source_chunks
    from app.rag.ingestion import extract_text_from_file

    logger.info(f"Ingesting file: {file_path} (cycle={admission_cycle}, source_type={source_type})")

    # Extract text
    text = await extract_text_from_file(file_path)
    if not text.strip():
        return {"status": "failed", "error": "No text extracted", "chunk_count": 0}

    # Chunk
    chunks = chunk_text(text, metadata={
        "college_id": college_id,
        "college_name": college_name,
        "doc_type": document_type,
        "source_file": os.path.basename(file_path),
        "document_id": document_id,
        # Stage 1 temporal metadata
        "admission_cycle": admission_cycle,
        "effective_date": effective_date,
        "expiry_date": expiry_date,
        "published_date": published_date or datetime.utcnow().strftime("%Y-%m-%d"),
        "source_type": source_type,
        "verification_status": verification_status,
    })
    if not chunks:
        return {"status": "failed", "error": "No indexable text extracted", "chunk_count": 0}

    # Upsert to vector store
    count = await replace_source_chunks(
        chunks,
        source_file=os.path.basename(file_path),
    )

    # Update document status in MongoDB
    try:
        import motor.motor_asyncio
        mongo_url = os.getenv("MONGODB_URL", "mongodb://localhost:27017/arambh")
        client = motor.motor_asyncio.AsyncIOMotorClient(mongo_url)
        db = client[os.getenv("MONGODB_DB_NAME", "arambh")]
        from bson import ObjectId
        await db.documents.update_one(
            {"_id": ObjectId(document_id)},
            {"$set": {
                "status": "indexed",
                "chunk_count": count,
                "indexed_at": datetime.utcnow(),
                "temporal_metadata": {
                    "admission_cycle": admission_cycle,
                    "effective_date": effective_date,
                    "expiry_date": expiry_date,
                    "published_date": published_date,
                    "source_type": source_type,
                    "verification_status": verification_status,
                }
            }}
        )
        client.close()
    except Exception as e:
        logger.warning(f"Could not update document status: {e}")

    logger.info(f"✅ Ingested {count} chunks from {file_path}")
    return {"status": "indexed", "chunk_count": count, "document_id": document_id}


async def ingest_url(
    url: str,
    college_id: Optional[str] = None,
    college_name: Optional[str] = None,
    text: Optional[str] = None,
    # Stage 1: Temporal metadata fields
    admission_cycle: Optional[str] = None,
    source_type: str = "webpage",
    verification_status: str = "unverified",
) -> Dict:
    """Ingest content from a URL.

    Stage 1: Propagates temporal metadata to chunked content.
    """
    from app.rag.chunker import chunk_text
    from app.rag.vector_store import replace_source_chunks

    if text is None:
        from urllib.parse import urlparse
        import httpx
        import trafilatura

        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            async with client.stream(
                "GET",
                url,
                headers={"User-Agent": "ArambhBot/1.0"},
            ) as response:
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").lower()
                encoding = response.encoding or "utf-8"
                content = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(content) + len(chunk) > MAX_URL_DOWNLOAD_BYTES:
                        return {
                            "status": "failed",
                            "error": f"URL response exceeds the {MAX_URL_DOWNLOAD_BYTES}-byte limit",
                            "chunk_count": 0,
                        }
                    content.extend(chunk)
            is_pdf = "application/pdf" in content_type or urlparse(url).path.lower().endswith(".pdf")
            if is_pdf:
                text = _extract_pdf_bytes(bytes(content))
            else:
                html = bytes(content).decode(encoding, errors="replace")
                text = trafilatura.extract(
                    html, include_tables=True, include_links=False
                ) or ""
    if not text.strip():
        return {"status": "failed", "error": "No text extracted from URL"}

    chunks = chunk_text(text, metadata={
        "college_id": college_id,
        "college_name": college_name,
        "doc_type": "web",
        "source_url": url,
        # Stage 1 temporal metadata
        "admission_cycle": admission_cycle,
        "published_date": datetime.utcnow().strftime("%Y-%m-%d"),
        "source_type": source_type,
        "verification_status": verification_status,
    })
    if not chunks:
        return {"status": "failed", "error": "No indexable text extracted from URL", "chunk_count": 0}

    count = await replace_source_chunks(chunks, source_url=url)
    return {"status": "indexed", "chunk_count": count, "url": url}
