"""
Stage 6: Citation Validation

Ensures that every citation in the generated answer genuinely supports the
claim it accompanies. A valid citation must:
  1. Be present in the retrieved evidence pool.
  2. Contain text that entails the associated claim (not just co-occurs with it).
  3. Apply to the requested admission cycle.

This stage uses a lightweight LLM-based check (fast JSON call) rather than
a full NLI pass — the NLI was already used in Stages 3 and 4.
"""
import re
import json
import logging
import asyncio
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)


def _parse_inline_citations(answer: str) -> List[Tuple[str, int]]:
    """Extract (claim_sentence, source_number) pairs from the generated answer.

    Matches patterns like:  "... fee is ₹1.2 lakh [Source 2]."
                            "... deadline is 15 August 2027 [Source 1]."
    Returns list of (sentence, source_number) tuples.
    """
    # Pattern: any sentence fragment followed by [Source N]
    pattern = re.compile(r"([^.!?\n]{10,}?)\s*\[Source\s+(\d+)\]", re.IGNORECASE)
    matches = pattern.findall(answer)
    return [(match[0].strip(), int(match[1])) for match in matches]


async def validate_citations(
    answer: str,
    docs: List[Dict],
    requested_cycle: Optional[str] = None,
    use_llm: bool = True,
) -> Dict[str, Any]:
    """Stage 6: validate all inline citations in the answer.

    Args:
        answer: The generated (evidence-grounded) answer text.
        docs: Retrieved document list (1-indexed Source N).
        requested_cycle: The admission cycle from the query.
        use_llm: If False, falls back to keyword-overlap heuristic only.

    Returns:
        {
          "valid_citations": [...],
          "invalid_citations": [...],
          "uncited_claims": [...],   # factual claims with no [Source N] tag
          "cycle_mismatches": [...], # citations where cycle doesn't match request
          "all_valid": bool,
          "corrected_answer": str,   # answer with invalid citations flagged
        }
    """
    pairs = _parse_inline_citations(answer)
    valid_citations = []
    invalid_citations = []
    cycle_mismatches = []

    for claim, source_num in pairs:
        doc_idx = source_num - 1  # 1-indexed → 0-indexed
        if doc_idx < 0 or doc_idx >= len(docs):
            invalid_citations.append({
                "claim": claim,
                "source_number": source_num,
                "reason": f"Source {source_num} does not exist in retrieved docs (only {len(docs)} docs available)",
            })
            continue

        doc = docs[doc_idx]

        # Check cycle applicability
        doc_cycle = doc.get("admission_cycle")
        cycle_ok = True
        if requested_cycle and doc_cycle and doc_cycle != requested_cycle:
            cycle_ok = False
            cycle_mismatches.append({
                "claim": claim,
                "source_number": source_num,
                "doc_cycle": doc_cycle,
                "requested_cycle": requested_cycle,
            })

        # Validate that the document text actually supports the claim
        doc_text = doc.get("text", "")
        supported = False

        if use_llm:
            supported = await _llm_citation_check(claim, doc_text, doc, requested_cycle)
        else:
            supported = _keyword_overlap_check(claim, doc_text)

        citation_entry = {
            "claim": claim,
            "source_number": source_num,
            "college_name": doc.get("college_name"),
            "source_url": doc.get("source_url"),
            "source_type": doc.get("source_type"),
            "admission_cycle": doc_cycle,
            "verification_status": doc.get("verification_status"),
            "cycle_applicable": cycle_ok,
            "supported": supported,
        }

        if supported:
            valid_citations.append(citation_entry)
        else:
            invalid_citations.append({
                **citation_entry,
                "reason": "Document does not support this claim",
            })

    # Detect factual claims with no citation at all (Stage 4 claims not cited)
    from app.agents.evidence_verifier import decompose_into_claims
    all_claims = decompose_into_claims(answer)
    cited_claims_text = {pair[0].lower() for pair in pairs}
    uncited_claims = [
        c for c in all_claims
        if not any(c.lower() in cited.lower() or cited.lower() in c.lower()
                   for cited in cited_claims_text)
    ]

    # Build corrected answer — mark invalid citations with ⚠️
    corrected = answer
    for entry in invalid_citations:
        marker = f"[Source {entry['source_number']}]"
        corrected = corrected.replace(
            marker,
            f"{marker}⚠️[unverified citation]"
        )
    for mismatch in cycle_mismatches:
        marker = f"[Source {mismatch['source_number']}]"
        if f"{marker}⚠️" not in corrected:  # don't double-tag
            corrected = corrected.replace(
                marker,
                f"{marker}⚠️[from {mismatch['doc_cycle']} cycle, not {mismatch['requested_cycle']}]"
            )

    all_valid = len(invalid_citations) == 0 and len(cycle_mismatches) == 0

    logger.info(
        f"Citation validation: {len(valid_citations)} valid, "
        f"{len(invalid_citations)} invalid, "
        f"{len(cycle_mismatches)} cycle mismatches, "
        f"{len(uncited_claims)} uncited claims"
    )

    return {
        "valid_citations": valid_citations,
        "invalid_citations": invalid_citations,
        "uncited_claims": uncited_claims,
        "cycle_mismatches": cycle_mismatches,
        "all_valid": all_valid,
        "corrected_answer": corrected,
    }


async def _llm_citation_check(
    claim: str,
    doc_text: str,
    doc_meta: Dict,
    requested_cycle: Optional[str],
) -> bool:
    """Use the LLM to check if doc_text supports the claim (fast JSON call)."""
    from app.agents.llm_provider import generate_response
    from app.prompts.templates import CITATION_CHECK_PROMPT

    prompt = CITATION_CHECK_PROMPT.format(
        claim=claim,
        document_excerpt=doc_text[:500],
        college_name=doc_meta.get("college_name", "Unknown"),
        source_type=doc_meta.get("source_type", "general"),
        admission_cycle=doc_meta.get("admission_cycle", "not specified"),
        verification_status=doc_meta.get("verification_status", "unverified"),
    )
    try:
        response = await generate_response(prompt)
        json_match = re.search(r"\{.*\}", response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return bool(result.get("supports_claim", False))
    except Exception as e:
        logger.warning(f"LLM citation check failed: {e}; falling back to keyword check")

    return _keyword_overlap_check(claim, doc_text)


def _keyword_overlap_check(claim: str, doc_text: str, threshold: float = 0.25) -> bool:
    """Fallback: check if key terms from the claim appear in the document text."""
    # Tokenize simply
    claim_tokens = set(re.findall(r"\w+", claim.lower()))
    doc_tokens = set(re.findall(r"\w+", doc_text.lower()))

    # Remove stopwords
    stopwords = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been",
        "and", "or", "but", "in", "on", "at", "to", "for", "of",
        "with", "by", "from", "up", "about", "into", "through",
        "i", "you", "he", "she", "it", "we", "they", "this", "that",
        "what", "which", "who", "how", "when", "where", "why",
    }
    meaningful_claim = claim_tokens - stopwords
    if not meaningful_claim:
        return False

    overlap = meaningful_claim & doc_tokens
    return len(overlap) / len(meaningful_claim) >= threshold
