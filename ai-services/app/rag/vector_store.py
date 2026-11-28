"""
Qdrant vector store — dense search + temporal metadata.
Compatible with qdrant-client >= 1.9 (SearchRequest and Must removed in 1.12+).
"""
from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance, VectorParams, PointStruct,
    Filter, FieldCondition, MatchValue,
    FilterSelector, SparseVectorParams, SparseIndexParams,
)
from typing import List, Dict, Any, Optional
import logging, os, uuid

logger = logging.getLogger(__name__)

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION_NAME", "arambh_docs")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIMENSION", "384"))

_client: AsyncQdrantClient = None


async def init_vector_store():
    global _client
    logger.info(f"Connecting to Qdrant: {QDRANT_URL}")
    _client = AsyncQdrantClient(url=QDRANT_URL)
    collections = await _client.get_collections()
    names = [c.name for c in collections.collections]
    if COLLECTION_NAME not in names:
        await _client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )
        for field in ("college_id", "doc_type", "source_url",
                      "admission_cycle", "source_type", "verification_status"):
            await _client.create_payload_index(COLLECTION_NAME, field, "keyword")
        logger.info(f"✅ Qdrant collection '{COLLECTION_NAME}' created")
    else:
        # Ensure temporal indexes exist (idempotent)
        for field in ("admission_cycle", "source_type", "verification_status"):
            try:
                await _client.create_payload_index(COLLECTION_NAME, field, "keyword")
            except Exception:
                pass
        logger.info(f"✅ Qdrant collection '{COLLECTION_NAME}' ready")


def get_qdrant() -> AsyncQdrantClient:
    if _client is None:
        raise RuntimeError("Qdrant not initialized. Call init_vector_store() first.")
    return _client


async def upsert_chunks(chunks: List[Dict[str, Any]]) -> int:
    """Embed and upsert chunks. Stage 1: persists temporal metadata per chunk."""
    from app.embeddings.embedding_service import embed_texts
    client = get_qdrant()
    texts = [c["text"] for c in chunks]
    embeddings = embed_texts(texts)
    points = []
    for chunk, embedding in zip(chunks, embeddings):
        point_id = chunk.get("id") or str(uuid.uuid4())
        points.append(PointStruct(
            id=point_id,
            vector=embedding,
            payload={
                "text": chunk["text"],
                "college_id": chunk.get("college_id"),
                "college_name": chunk.get("college_name"),
                "doc_type": chunk.get("doc_type", "general"),
                "source_url": chunk.get("source_url"),
                "source_file": chunk.get("source_file"),
                "chunk_index": chunk.get("chunk_index", 0),
                "metadata": chunk.get("metadata", {}),
                # Stage 1 temporal metadata
                "admission_cycle":    chunk.get("admission_cycle"),
                "effective_date":     chunk.get("effective_date"),
                "expiry_date":        chunk.get("expiry_date"),
                "published_date":     chunk.get("published_date"),
                "source_type":        chunk.get("source_type", "general"),
                "verification_status": chunk.get("verification_status", "unverified"),
            }
        ))
    await client.upsert(collection_name=COLLECTION_NAME, points=points)
    return len(points)


def _build_filter(
    college_id: Optional[str] = None,
    doc_type: Optional[str] = None,
    admission_cycle: Optional[str] = None,
) -> Optional[Filter]:
    """Build a Qdrant Filter from optional keyword conditions.
    Compatible with qdrant-client >=1.9 where Must class was removed —
    conditions are passed directly as the `must` keyword argument to Filter.
    """
    conditions = []
    if college_id:
        conditions.append(FieldCondition(key="college_id", match=MatchValue(value=college_id)))
    if doc_type:
        conditions.append(FieldCondition(key="doc_type",   match=MatchValue(value=doc_type)))
    if admission_cycle:
        conditions.append(FieldCondition(key="admission_cycle", match=MatchValue(value=admission_cycle)))
    return Filter(must=conditions) if conditions else None


async def semantic_search(
    query_embedding: List[float],
    top_k: int = 5,
    college_id: Optional[str] = None,
    doc_type: Optional[str] = None,
    score_threshold: float = 0.3,
    admission_cycle: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Dense cosine-similarity search with optional keyword filters.
    Uses query_points() — the API in qdrant-client >= 1.12 (replaces search()).
    """
    client = get_qdrant()
    response = await client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_embedding,
        query_filter=_build_filter(college_id, doc_type, admission_cycle),
        limit=top_k,
        score_threshold=score_threshold,
        with_payload=True,
    )
    results = response.points  # List[ScoredPoint]
    return [
        {
            "text":               r.payload.get("text", ""),
            "score":              r.score,
            "college_id":         r.payload.get("college_id"),
            "college_name":       r.payload.get("college_name"),
            "doc_type":           r.payload.get("doc_type"),
            "source_url":         r.payload.get("source_url"),
            "source_file":        r.payload.get("source_file"),
            "metadata":           r.payload.get("metadata", {}),
            # Stage 1 temporal fields
            "admission_cycle":    r.payload.get("admission_cycle"),
            "effective_date":     r.payload.get("effective_date"),
            "expiry_date":        r.payload.get("expiry_date"),
            "published_date":     r.payload.get("published_date"),
            "source_type":        r.payload.get("source_type", "general"),
            "verification_status": r.payload.get("verification_status", "unverified"),
        }
        for r in results
    ]


async def delete_by_college(college_id: str) -> int:
    client = get_qdrant()
    result = await client.delete(
        collection_name=COLLECTION_NAME,
        points_selector=FilterSelector(
            filter=Filter(must=[
                FieldCondition(key="college_id", match=MatchValue(value=college_id))
            ])
        )
    )
    return result.operation_id
