"""
Stage 3: Source-Aware Conflict Detection

Detects contradictions between retrieved admission documents using a
sentence-pair NLI (Natural Language Inference) model. Pairs are formed
for documents that refer to the same college, branch, and admission attribute.

The NLI model classifies each pair as:
  - ENTAILMENT   (0): statements are consistent
  - NEUTRAL      (1): statements neither confirm nor contradict
  - CONTRADICTION(2): statements disagree

After detection, each conflict is scored using:
  - Source authority (official_notice > brochure > webpage > general)
  - Temporal applicability (is the doc for the requested cycle?)
  - Verification status (verified > unverified)

A conflict is "resolved" when one side clearly dominates on all three axes.
An "unresolved" conflict is passed to Stage 7 (abstention).
"""
import logging
import asyncio
import re
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

# Lazy-loaded NLI model
_nli_model = None
NLI_MODEL_NAME = "cross-encoder/nli-MiniLM2-L6-H768"

# Source authority ranking
SOURCE_AUTHORITY_RANK: Dict[str, int] = {
    "official_notice": 4,
    "brochure": 3,
    "webpage": 2,
    "general": 1,
}

# Admission attributes likely to conflict — used for targeted pairing
CONFLICT_ATTRIBUTES = [
    "deadline", "last date", "application date",
    "fee", "fees", "tuition",
    "eligibility", "percentage", "marks", "criteria",
    "cutoff", "merit",
    "seats", "intake",
    "hostel", "accommodation",
    "placement", "salary", "package",
    "scholarship",
    "affiliation", "approved",
]


def get_nli_model():
    """Lazy-load the NLI cross-encoder model."""
    global _nli_model
    if _nli_model is None:
        try:
            from sentence_transformers import CrossEncoder
            _nli_model = CrossEncoder(NLI_MODEL_NAME)
            logger.info(f"✅ NLI model loaded: {NLI_MODEL_NAME}")
        except Exception as e:
            logger.warning(f"NLI model unavailable: {e}. Conflict detection disabled.")
    return _nli_model


def _extract_claims_from_doc(doc: Dict) -> List[str]:
    """Extract individual sentences that are likely factual admission claims."""
    text = doc.get("text", "")
    # Split on sentence boundaries (handles Hindi/Marathi full stops too)
    sentences = re.split(r"(?<=[.!?।])\s+", text)
    claims = []
    for sent in sentences:
        sent = sent.strip()
        if len(sent) < 20:
            continue
        # Keep sentences that mention an admission-related attribute
        lower = sent.lower()
        if any(attr in lower for attr in CONFLICT_ATTRIBUTES):
            claims.append(sent)
        # Also keep sentences with numbers (fees, percentages, dates, seats)
        elif re.search(r"\d+", sent):
            claims.append(sent)
    return claims[:10]  # cap per doc to avoid O(n²) explosion


def _should_compare(doc_a: Dict, doc_b: Dict, requested_cycle: Optional[str]) -> bool:
    """Only pair documents that could plausibly contradict each other:
    same college (or both unknown) AND same/overlapping admission cycle.
    """
    ca = doc_a.get("college_id") or doc_a.get("college_name")
    cb = doc_b.get("college_id") or doc_b.get("college_name")
    # If both have college identifiers, they must match
    if ca and cb and ca.lower() != cb.lower():
        return False

    # If both have explicit cycles, compare
    cycle_a = doc_a.get("admission_cycle")
    cycle_b = doc_b.get("admission_cycle")
    if cycle_a and cycle_b and cycle_a != cycle_b:
        # Only flag if one matches requested cycle
        if requested_cycle and (cycle_a == requested_cycle or cycle_b == requested_cycle):
            return True
        return False

    return True


def _resolve_conflict(
    doc_a: Dict, claim_a: str,
    doc_b: Dict, claim_b: str,
    requested_cycle: Optional[str],
) -> Dict[str, Any]:
    """Determine which claim wins based on authority + temporality + verification."""
    score_a = SOURCE_AUTHORITY_RANK.get(doc_a.get("source_type", "general"), 1)
    score_b = SOURCE_AUTHORITY_RANK.get(doc_b.get("source_type", "general"), 1)

    # Temporal bonus: +2 if doc matches the requested cycle exactly
    if requested_cycle:
        if doc_a.get("admission_cycle") == requested_cycle:
            score_a += 2
        if doc_b.get("admission_cycle") == requested_cycle:
            score_b += 2

    # Verification bonus
    if doc_a.get("verification_status") == "verified":
        score_a += 1
    if doc_b.get("verification_status") == "verified":
        score_b += 1

    if score_a > score_b:
        winner, winner_claim, loser_claim = "a", claim_a, claim_b
        resolution = "resolved"
    elif score_b > score_a:
        winner, winner_claim, loser_claim = "b", claim_b, claim_a
        resolution = "resolved"
    else:
        winner, winner_claim, loser_claim = "tie", claim_a, claim_b
        resolution = "unresolved"

    return {
        "winner": winner,
        "preferred_claim": winner_claim,
        "discarded_claim": loser_claim,
        "resolution": resolution,
        "score_a": score_a,
        "score_b": score_b,
    }


async def detect_conflicts(
    docs: List[Dict],
    requested_cycle: Optional[str] = None,
    max_pairs: int = 20,
) -> Dict[str, Any]:
    """Stage 3 main entry point.

    Args:
        docs: Retrieved document chunks (each with temporal metadata).
        requested_cycle: Admission cycle extracted from the query (e.g. "2027").
        max_pairs: Max sentence pairs to evaluate (keeps latency bounded).

    Returns:
        {
          "has_conflicts": bool,
          "conflicts": [list of ConflictResult dicts],
          "unresolved_conflicts": [subset that could not be resolved],
          "clean_docs": [docs to use — with conflicted-but-lower-ranked chunks flagged],
        }
    """
    model = get_nli_model()
    if model is None:
        # NLI unavailable — skip gracefully
        return {
            "has_conflicts": False,
            "conflicts": [],
            "unresolved_conflicts": [],
            "clean_docs": docs,
            "nli_available": False,
        }

    # Build claim pairs
    pairs: List[Tuple[int, str, int, str]] = []  # (i, claim_i, j, claim_j)
    for i in range(len(docs)):
        for j in range(i + 1, len(docs)):
            if not _should_compare(docs[i], docs[j], requested_cycle):
                continue
            claims_i = _extract_claims_from_doc(docs[i])
            claims_j = _extract_claims_from_doc(docs[j])
            for ci in claims_i:
                for cj in claims_j:
                    pairs.append((i, ci, j, cj))
                    if len(pairs) >= max_pairs:
                        break
                if len(pairs) >= max_pairs:
                    break
            if len(pairs) >= max_pairs:
                break

    if not pairs:
        return {
            "has_conflicts": False,
            "conflicts": [],
            "unresolved_conflicts": [],
            "clean_docs": docs,
            "nli_available": True,
        }

    # Run NLI inference in a thread (CPU-bound)
    def _run_nli(pair_list):
        sentence_pairs = [(p[1], p[3]) for p in pair_list]
        # Returns array of shape (N, 3): columns = [contradiction, entailment, neutral]
        # for cross-encoder/nli-MiniLM2-L6-H768 the label order is:
        # 0=contradiction, 1=entailment, 2=neutral
        raw = model.predict(sentence_pairs, apply_softmax=True)
        return raw

    try:
        scores = await asyncio.to_thread(_run_nli, pairs)
    except Exception as e:
        logger.warning(f"NLI inference failed: {e}")
        return {
            "has_conflicts": False,
            "conflicts": [],
            "unresolved_conflicts": [],
            "clean_docs": docs,
            "nli_available": False,
        }

    CONTRADICTION_THRESHOLD = 0.6  # only flag high-confidence contradictions
    conflicts = []
    flagged_doc_indices = set()

    for idx, (i, ci, j, cj) in enumerate(pairs):
        probs = scores[idx]
        # probs[0]=contradiction, probs[1]=entailment, probs[2]=neutral
        if len(probs) < 3:
            continue
        contradiction_prob = float(probs[0])
        if contradiction_prob >= CONTRADICTION_THRESHOLD:
            resolution_info = _resolve_conflict(
                docs[i], ci, docs[j], cj, requested_cycle
            )
            conflict_entry = {
                "doc_index_a": i,
                "doc_index_b": j,
                "claim_a": ci,
                "claim_b": cj,
                "contradiction_score": round(contradiction_prob, 3),
                "source_a": {
                    "college_name": docs[i].get("college_name"),
                    "source_type": docs[i].get("source_type"),
                    "admission_cycle": docs[i].get("admission_cycle"),
                    "verification_status": docs[i].get("verification_status"),
                    "source_url": docs[i].get("source_url"),
                },
                "source_b": {
                    "college_name": docs[j].get("college_name"),
                    "source_type": docs[j].get("source_type"),
                    "admission_cycle": docs[j].get("admission_cycle"),
                    "verification_status": docs[j].get("verification_status"),
                    "source_url": docs[j].get("source_url"),
                },
                **resolution_info,
            }
            conflicts.append(conflict_entry)

            # Flag the lower-ranked doc so Stage 4/5 can de-prioritize it
            if resolution_info["winner"] == "a":
                flagged_doc_indices.add(j)
            elif resolution_info["winner"] == "b":
                flagged_doc_indices.add(i)
            # If tie/unresolved, flag both
            else:
                flagged_doc_indices.add(i)
                flagged_doc_indices.add(j)

    unresolved = [c for c in conflicts if c["resolution"] == "unresolved"]

    # Annotate docs with conflict flags
    clean_docs = []
    for idx, doc in enumerate(docs):
        doc_copy = {**doc}
        if idx in flagged_doc_indices:
            # Find the relevant conflict entries
            relevant = [
                c for c in conflicts
                if (c["doc_index_a"] == idx or c["doc_index_b"] == idx)
            ]
            doc_copy["conflict_flag"] = True
            doc_copy["conflict_details"] = relevant
        else:
            doc_copy["conflict_flag"] = False
        clean_docs.append(doc_copy)

    logger.info(
        f"Conflict detection: {len(pairs)} pairs checked, "
        f"{len(conflicts)} contradictions found, "
        f"{len(unresolved)} unresolved"
    )

    return {
        "has_conflicts": len(conflicts) > 0,
        "conflicts": conflicts,
        "unresolved_conflicts": unresolved,
        "clean_docs": clean_docs,
        "nli_available": True,
    }
