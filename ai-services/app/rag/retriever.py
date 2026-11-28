"""
Hybrid retriever — semantic search + BM25 + cross-encoder reranking.

Stage 2 enhancement: temporal and context-aware retrieval.
  - Passes admission_cycle to semantic_search for hard filtering when cycle is known.
  - After fusion+rerank, computes a temporal_applicability_score for each doc.
  - Docs explicitly matching the requested cycle are boosted; docs from other
    cycles are flagged as potentially outdated (temporal_status field).
  - Falls back to full (non-cycle-filtered) search when cycle-filtered results
    are insufficient, preserving recall.
"""
from typing import List, Dict, Any, Optional
import logging, os
from datetime import datetime
from rank_bm25 import BM25Okapi
from app.rag.vector_store import semantic_search
from app.embeddings.embedding_service import embed_query

logger = logging.getLogger(__name__)

TOP_K = int(os.getenv("TOP_K_RETRIEVAL", "5"))
RERANK_K = int(os.getenv("RERANK_TOP_K", "3"))
ALPHA = float(os.getenv("HYBRID_SEARCH_ALPHA", "0.5"))  # 0=BM25 only, 1=dense only

# Authority weight for source types (Stage 2 / Stage 3)
SOURCE_AUTHORITY: Dict[str, float] = {
    "official_notice": 1.0,
    "brochure": 0.85,
    "webpage": 0.7,
    "general": 0.5,
}

# Lazy-loaded reranker
_reranker = None


def get_reranker():
    global _reranker
    if _reranker is None:
        try:
            from sentence_transformers import CrossEncoder
            _reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            logger.info("✅ Cross-encoder reranker loaded")
        except Exception as e:
            logger.warning(f"Reranker not available: {e}")
    return _reranker


def bm25_search(query: str, corpus: List[Dict], top_k: int = 10) -> List[Dict]:
    """BM25 keyword search over a corpus."""
    if not corpus:
        return []
    tokenized = [doc["text"].lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized)
    scores = bm25.get_scores(query.lower().split())
    ranked = sorted(zip(scores, corpus), key=lambda x: x[0], reverse=True)
    return [{"bm25_score": s, **doc} for s, doc in ranked[:top_k] if s > 0]


def reciprocal_rank_fusion(dense_results: List[Dict], bm25_results: List[Dict], k: int = 60) -> List[Dict]:
    """Combine dense and BM25 results using Reciprocal Rank Fusion."""
    scores: Dict[str, float] = {}
    docs: Dict[str, Dict] = {}

    for rank, doc in enumerate(dense_results):
        key = doc.get("text", "")[:100]
        scores[key] = scores.get(key, 0) + 1 / (k + rank + 1)
        docs[key] = doc

    for rank, doc in enumerate(bm25_results):
        key = doc.get("text", "")[:100]
        scores[key] = scores.get(key, 0) + 1 / (k + rank + 1)
        if key not in docs:
            docs[key] = doc

    ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [docs[key] for key, _ in ranked]


def rerank(query: str, docs: List[Dict], top_k: int = RERANK_K) -> List[Dict]:
    """Use cross-encoder to rerank retrieved docs."""
    reranker = get_reranker()
    if reranker is None or len(docs) <= 1:
        return docs[:top_k]
    pairs = [(query, doc["text"]) for doc in docs]
    scores = reranker.predict(pairs)
    ranked = sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)
    return [{"rerank_score": float(s), **doc} for s, doc in ranked[:top_k]]


def assess_temporal_applicability(doc: Dict, requested_cycle: Optional[str]) -> Dict:
    """Stage 2: assess how applicable a document is to the requested admission cycle.

    Sets two new fields on the doc dict:
      temporal_status: "current" | "historical" | "undated" | "cycle_mismatch"
      temporal_score:  0.0–1.0  (1.0 = fully applicable)
    """
    doc_cycle = doc.get("admission_cycle")
    source_type = doc.get("source_type", "general")
    authority = SOURCE_AUTHORITY.get(source_type, 0.5)

    if not requested_cycle:
        # No cycle specified — treat all docs equally; prefer verified/official ones
        temporal_status = "undated" if not doc_cycle else "cycle_present"
        temporal_score = authority
    elif doc_cycle and doc_cycle == requested_cycle:
        temporal_status = "current"
        temporal_score = 1.0 * authority
    elif doc_cycle and doc_cycle != requested_cycle:
        temporal_status = "cycle_mismatch"
        # Penalize docs from different cycles but don't zero them out —
        # they may still contain relevant context
        try:
            diff = abs(int(requested_cycle) - int(doc_cycle))
            temporal_score = max(0.1, 0.6 - diff * 0.15) * authority
        except (ValueError, TypeError):
            temporal_score = 0.3 * authority
    else:
        # doc has no admission_cycle tag — undated
        temporal_status = "undated"
        temporal_score = 0.7 * authority  # partial credit

    doc["temporal_status"] = temporal_status
    doc["temporal_score"] = round(temporal_score, 3)
    doc["source_authority"] = authority
    return doc


async def retrieve(
    query: str,
    top_k: int = TOP_K,
    college_id: Optional[str] = None,
    use_reranker: bool = True,
    admission_cycle: Optional[str] = None,   # Stage 2
) -> List[Dict[str, Any]]:
    """Full hybrid retrieval pipeline with Stage 2 temporal awareness.

    Strategy:
    1. If admission_cycle is provided, try cycle-filtered dense search first.
    2. Merge with full-corpus search to maintain recall (cycle-tagged docs are rare).
    3. Apply BM25 + RRF fusion over combined pool.
    4. Cross-encoder rerank.
    5. Annotate each result with temporal applicability scores.
    6. Sort: cycle-exact matches first, then by rerank/RRF score.
    """
    query_vec = embed_query(query)

    # Cycle-filtered dense retrieval (targeted)
    cycle_results = []
    if admission_cycle:
        cycle_results = await semantic_search(
            query_embedding=query_vec,
            top_k=top_k * 2,
            college_id=college_id,
            admission_cycle=admission_cycle,
        )

    # Full corpus dense retrieval (broad)
    broad_results = await semantic_search(
        query_embedding=query_vec,
        top_k=top_k * 2,
        college_id=college_id,
    )

    # Merge — cycle results first, then broad; deduplicate by text prefix
    seen_keys = set()
    merged = []
    for doc in cycle_results + broad_results:
        key = doc.get("text", "")[:80]
        if key not in seen_keys:
            seen_keys.add(key)
            merged.append(doc)

    # BM25 over merged pool
    bm25_results = bm25_search(query, merged, top_k=top_k * 2)

    # RRF fusion
    fused = reciprocal_rank_fusion(merged, bm25_results)[:top_k * 2]

    # Rerank
    if use_reranker and len(fused) > 1:
        fused = rerank(query, fused, top_k=top_k)
    else:
        fused = fused[:top_k]

    # Stage 2: annotate each doc with temporal applicability
    fused = [assess_temporal_applicability(doc, admission_cycle) for doc in fused]

    # Sort: exact-cycle matches first, then by temporal_score × rerank_score
    def sort_key(d: Dict) -> float:
        cycle_bonus = 1.5 if d.get("temporal_status") == "current" else 1.0
        rel_score = d.get("rerank_score", d.get("score", 0.5))
        return cycle_bonus * rel_score * d.get("temporal_score", 0.7)

    fused.sort(key=sort_key, reverse=True)
    return fused
