"""
Stage 4: Neural Evidence Verification

After the LLM generates a preliminary answer, this module:
  1. Decomposes the answer into individual factual claims.
  2. For each claim, checks it against the retrieved (conflict-filtered) documents
     using the same NLI model used in Stage 3.
  3. Labels each claim as:
       - "supported"       — at least one document clearly entails the claim
       - "contradicted"    — at least one document contradicts the claim
       - "unsupported"     — no document sufficiently entails or contradicts
  4. Returns a per-claim verification report and a corrected answer (if possible)
     that replaces or removes unsupported/contradicted claims.
  5. Passes unsupported/contradicted claims to Stage 7 for abstention logic.
"""
import re
import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

# Re-use the same NLI model loaded by conflict_detector (singleton in memory)
ENTAILMENT_THRESHOLD = 0.55
CONTRADICTION_THRESHOLD = 0.55


def _get_nli_model():
    """Import from conflict_detector to reuse the already-loaded singleton."""
    from app.agents.conflict_detector import get_nli_model
    return get_nli_model()


def decompose_into_claims(answer: str) -> List[str]:
    """Split an LLM-generated answer into individual verifiable claims.

    Strategy:
      - Split on sentence boundaries.
      - Keep sentences that contain factual indicators:
        numbers, named entities, modal verbs (requires, must), or
        admission keywords (deadline, fee, cutoff, eligibility, etc.).
      - Discard meta-sentences like "I found the following information."
    """
    # Split on sentence boundaries; handle Devanagari full stop (।) too
    raw = re.split(r"(?<=[.!?।])\s+", answer.strip())

    FACTUAL_INDICATORS = [
        r"\d",                          # any digit
        r"\b(must|require[sd]?|need[sd]?|eligible|criteria)\b",
        r"\b(deadline|last date|by|before|on)\b",
        r"\b(fee|fees|tuition|amount|₹|rs\.?|lakh|thousand)\b",
        r"\b(cutoff|merit|rank|percentile|percentage|%)\b",
        r"\b(seat[s]?|intake|capacity)\b",
        r"\b(hostel|accommodation|room)\b",
        r"\b(placement|package|salary|lpa)\b",
        r"\b(scholarship|waiver|concession)\b",
    ]
    pattern = re.compile("|".join(FACTUAL_INDICATORS), re.IGNORECASE)

    claims = []
    for sent in raw:
        sent = sent.strip()
        if len(sent) < 15:
            continue
        if pattern.search(sent):
            claims.append(sent)

    # If no factual claims extracted, fall back to all sentences (don't leave empty)
    if not claims:
        claims = [s.strip() for s in raw if len(s.strip()) > 15]

    return claims


def _build_evidence_pool(docs: List[Dict]) -> List[Dict]:
    """Return non-flagged docs first, then flagged ones as fallback."""
    good = [d for d in docs if not d.get("conflict_flag", False)]
    flagged = [d for d in docs if d.get("conflict_flag", False)]
    return good if good else flagged


async def verify_claims(
    claims: List[str],
    docs: List[Dict],
    max_evidence_per_claim: int = 3,
) -> List[Dict[str, Any]]:
    """Stage 4: verify each claim against the evidence pool.

    Returns a list of per-claim result dicts:
    {
      "claim": str,
      "status": "supported" | "contradicted" | "unsupported",
      "best_evidence": str,          # the doc snippet that drove the verdict
      "evidence_source": dict,       # college_name, source_url, source_type, etc.
      "entailment_score": float,
      "contradiction_score": float,
    }
    """
    model = _get_nli_model()
    if model is None or not docs:
        # NLI unavailable — mark all claims as unsupported
        return [
            {
                "claim": c,
                "status": "unsupported",
                "best_evidence": "",
                "evidence_source": {},
                "entailment_score": 0.0,
                "contradiction_score": 0.0,
            }
            for c in claims
        ]

    evidence_pool = _build_evidence_pool(docs)
    results: List[Dict] = []

    # Flatten claim × doc pairs for batch NLI inference
    all_pairs: List[Tuple[int, str, int, str]] = []  # (claim_idx, claim, doc_idx, doc_text)
    for ci, claim in enumerate(claims):
        for di, doc in enumerate(evidence_pool[:max_evidence_per_claim]):
            doc_text = doc.get("text", "")[:600]  # truncate for NLI input
            all_pairs.append((ci, claim, di, doc_text))

    if not all_pairs:
        return [
            {
                "claim": c,
                "status": "unsupported",
                "best_evidence": "",
                "evidence_source": {},
                "entailment_score": 0.0,
                "contradiction_score": 0.0,
            }
            for c in claims
        ]

    # Batch NLI inference in a thread
    def _run_nli(pairs):
        sentence_pairs = [(p[1], p[3]) for p in pairs]
        return model.predict(sentence_pairs, apply_softmax=True)

    try:
        scores = await asyncio.to_thread(_run_nli, all_pairs)
    except Exception as e:
        logger.warning(f"NLI claim verification failed: {e}")
        return [
            {
                "claim": c,
                "status": "unsupported",
                "best_evidence": "",
                "evidence_source": {},
                "entailment_score": 0.0,
                "contradiction_score": 0.0,
            }
            for c in claims
        ]

    # Aggregate per-claim: track best entailment and contradiction across all evidence docs
    claim_best: Dict[int, Dict] = {}
    for idx, (ci, claim, di, doc_text) in enumerate(all_pairs):
        probs = scores[idx]
        if len(probs) < 3:
            continue
        contradiction_p = float(probs[0])
        entailment_p = float(probs[1])

        if ci not in claim_best:
            claim_best[ci] = {
                "claim": claim,
                "best_entailment": 0.0,
                "best_contradiction": 0.0,
                "best_entailment_doc": None,
                "best_contradiction_doc": None,
            }

        if entailment_p > claim_best[ci]["best_entailment"]:
            claim_best[ci]["best_entailment"] = entailment_p
            claim_best[ci]["best_entailment_doc"] = evidence_pool[di]

        if contradiction_p > claim_best[ci]["best_contradiction"]:
            claim_best[ci]["best_contradiction"] = contradiction_p
            claim_best[ci]["best_contradiction_doc"] = evidence_pool[di]

    for ci, claim in enumerate(claims):
        best = claim_best.get(ci)
        if best is None:
            results.append({
                "claim": claim,
                "status": "unsupported",
                "best_evidence": "",
                "evidence_source": {},
                "entailment_score": 0.0,
                "contradiction_score": 0.0,
            })
            continue

        ent_p = best["best_entailment"]
        con_p = best["best_contradiction"]

        if con_p >= CONTRADICTION_THRESHOLD and con_p > ent_p:
            status = "contradicted"
            best_doc = best["best_contradiction_doc"] or {}
            best_text = best_doc.get("text", "")[:200]
        elif ent_p >= ENTAILMENT_THRESHOLD:
            status = "supported"
            best_doc = best["best_entailment_doc"] or {}
            best_text = best_doc.get("text", "")[:200]
        else:
            status = "unsupported"
            best_doc = {}
            best_text = ""

        results.append({
            "claim": claim,
            "status": status,
            "best_evidence": best_text,
            "evidence_source": {
                "college_name": best_doc.get("college_name"),
                "source_url": best_doc.get("source_url"),
                "source_type": best_doc.get("source_type"),
                "admission_cycle": best_doc.get("admission_cycle"),
                "verification_status": best_doc.get("verification_status"),
            },
            "entailment_score": round(ent_p, 3),
            "contradiction_score": round(con_p, 3),
        })

    logger.info(
        f"Claim verification: {len(claims)} claims — "
        f"{sum(1 for r in results if r['status']=='supported')} supported, "
        f"{sum(1 for r in results if r['status']=='contradicted')} contradicted, "
        f"{sum(1 for r in results if r['status']=='unsupported')} unsupported"
    )
    return results


def compute_verification_summary(verification_results: List[Dict]) -> Dict[str, Any]:
    """Aggregate per-claim results into a pipeline-level summary used by Stage 5/7."""
    if not verification_results:
        return {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unsupported": 0,
            "support_ratio": 0.0,
            "has_contradicted_claims": False,
            "has_unsupported_claims": False,
            "should_abstain": True,
        }

    supported = sum(1 for r in verification_results if r["status"] == "supported")
    contradicted = sum(1 for r in verification_results if r["status"] == "contradicted")
    unsupported = sum(1 for r in verification_results if r["status"] == "unsupported")
    total = len(verification_results)
    support_ratio = supported / total if total > 0 else 0.0

    # Abstain if no claims are supported, or if majority are contradicted/unsupported
    should_abstain = support_ratio < 0.3 or contradicted > supported

    return {
        "total_claims": total,
        "supported": supported,
        "contradicted": contradicted,
        "unsupported": unsupported,
        "support_ratio": round(support_ratio, 3),
        "has_contradicted_claims": contradicted > 0,
        "has_unsupported_claims": unsupported > 0,
        "should_abstain": should_abstain,
    }
