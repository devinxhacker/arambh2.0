"""
Stage 7: Abstention and Uncertainty Handling

Decides whether ACE should provide an answer or abstain, and generates
appropriate responses for each case.

Abstention is triggered when:
  1. No relevant documents were retrieved (empty evidence).
  2. All retrieved documents are temporally mismatched (wrong cycle, no cycle data).
  3. An unresolved conflict exists between equally authoritative sources.
  4. Evidence verification shows support_ratio < 0.3 or majority contradicted.
  5. Citation validation fails on all key claims.
  6. The query is ambiguous (missing college name or cycle for a specific query).

When abstaining, the system generates an honest, helpful response that:
  - Explains why a definitive answer cannot be given.
  - Suggests official channels for verification.
  - Asks for clarification if the question is ambiguous.
"""
import logging
from typing import List, Dict, Any, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class AbstentionReason(str, Enum):
    NO_EVIDENCE = "no_evidence"
    TEMPORAL_MISMATCH = "temporal_mismatch"
    UNRESOLVED_CONFLICT = "unresolved_conflict"
    INSUFFICIENT_SUPPORT = "insufficient_support"
    CITATION_FAILURE = "citation_failure"
    AMBIGUOUS_QUERY = "ambiguous_query"
    CYCLE_NOT_VERIFIABLE = "cycle_not_verifiable"


def should_abstain(
    retrieved_docs: List[Dict],
    verification_summary: Optional[Dict],
    conflict_result: Optional[Dict],
    citation_result: Optional[Dict],
    query_analysis: Optional[Dict],
    requested_cycle: Optional[str],
) -> Dict[str, Any]:
    """Evaluate all pipeline outputs and decide whether to abstain.

    Returns:
    {
      "should_abstain": bool,
      "reason": AbstentionReason | None,
      "reason_detail": str,
      "is_ambiguous": bool,
      "missing_info": str,
      "unresolved_conflicts": list,
    }
    """
    # ── Check 1: No evidence retrieved ──────────────────────────────────────
    if not retrieved_docs:
        return {
            "should_abstain": True,
            "reason": AbstentionReason.NO_EVIDENCE,
            "reason_detail": "No relevant documents were found in the knowledge base for this query.",
            "is_ambiguous": False,
            "missing_info": "",
            "unresolved_conflicts": [],
        }

    # ── Check 2: All docs are from wrong admission cycle ────────────────────
    if requested_cycle:
        matching_docs = [
            d for d in retrieved_docs
            if d.get("admission_cycle") == requested_cycle
        ]
        all_undated = all(not d.get("admission_cycle") for d in retrieved_docs)
        if not matching_docs and not all_undated:
            return {
                "should_abstain": True,
                "reason": AbstentionReason.TEMPORAL_MISMATCH,
                "reason_detail": (
                    f"The available documents do not contain information specifically for "
                    f"the {requested_cycle} admission cycle. The knowledge base has data for "
                    f"other cycles, but applying it to {requested_cycle} may be inaccurate."
                ),
                "is_ambiguous": False,
                "missing_info": f"No documents for {requested_cycle} cycle",
                "unresolved_conflicts": [],
            }

    # ── Check 3: Unresolved conflicts ───────────────────────────────────────
    unresolved = []
    if conflict_result and conflict_result.get("unresolved_conflicts"):
        unresolved = conflict_result["unresolved_conflicts"]
        # Only abstain if the conflict concerns the core requested attribute
        if len(unresolved) > 0:
            return {
                "should_abstain": True,
                "reason": AbstentionReason.UNRESOLVED_CONFLICT,
                "reason_detail": (
                    f"Found {len(unresolved)} unresolved contradiction(s) between equally "
                    "authoritative sources. Providing a single answer would be misleading."
                ),
                "is_ambiguous": False,
                "missing_info": "",
                "unresolved_conflicts": unresolved,
            }

    # ── Check 4: Evidence verification — insufficient support ───────────────
    if verification_summary:
        if verification_summary.get("should_abstain", False):
            support_ratio = verification_summary.get("support_ratio", 0.0)
            contradicted = verification_summary.get("contradicted", 0)
            total = verification_summary.get("total_claims", 0)
            return {
                "should_abstain": True,
                "reason": AbstentionReason.INSUFFICIENT_SUPPORT,
                "reason_detail": (
                    f"Neural evidence verification found that only {support_ratio:.0%} of "
                    f"generated claims ({total - contradicted - verification_summary.get('unsupported', 0)}/{total}) "
                    "are supported by the retrieved documents."
                ),
                "is_ambiguous": False,
                "missing_info": "",
                "unresolved_conflicts": unresolved,
            }

    # ── Check 5: Citation validation failure ────────────────────────────────
    if citation_result and not citation_result.get("all_valid", True):
        invalid = citation_result.get("invalid_citations", [])
        if len(invalid) > 0:
            # Only abstain if more than half the citations are invalid
            total_cited = len(citation_result.get("valid_citations", [])) + len(invalid)
            if total_cited > 0 and len(invalid) / total_cited > 0.5:
                return {
                    "should_abstain": True,
                    "reason": AbstentionReason.CITATION_FAILURE,
                    "reason_detail": (
                        f"{len(invalid)} out of {total_cited} citations could not be validated "
                        "against the source documents."
                    ),
                    "is_ambiguous": False,
                    "missing_info": "",
                    "unresolved_conflicts": unresolved,
                }

    # ── Check 6: Ambiguous query ─────────────────────────────────────────────
    if query_analysis:
        if query_analysis.get("is_ambiguous"):
            missing = query_analysis.get("missing_info", "")
            intent = query_analysis.get("intent", "general")
            # Only ask for clarification on specific intents that need exact context
            specific_intents = {"fees", "cutoff", "deadline", "eligibility", "seats", "placement"}
            if intent in specific_intents and missing:
                return {
                    "should_abstain": True,
                    "reason": AbstentionReason.AMBIGUOUS_QUERY,
                    "reason_detail": f"Query is ambiguous. Missing: {missing}",
                    "is_ambiguous": True,
                    "missing_info": missing,
                    "unresolved_conflicts": [],
                }

    # ── All checks passed — safe to answer ─────────────────────────────────
    return {
        "should_abstain": False,
        "reason": None,
        "reason_detail": "",
        "is_ambiguous": False,
        "missing_info": "",
        "unresolved_conflicts": unresolved,
    }


async def generate_abstention_response(
    query: str,
    reason: AbstentionReason,
    reason_detail: str,
    language: str = "en",
    is_ambiguous: bool = False,
    missing_info: str = "",
    unresolved_conflicts: Optional[List[Dict]] = None,
    requested_cycle: Optional[str] = None,
) -> str:
    """Generate a helpful abstention or clarification message using the LLM."""
    from app.agents.llm_provider import generate_response
    from app.prompts.templates import ABSTENTION_PROMPT, CLARIFICATION_PROMPT

    if is_ambiguous and missing_info:
        prompt = CLARIFICATION_PROMPT.format(
            query=query,
            missing_info=missing_info,
            language=language,
        )
    else:
        # Format conflict summaries for the prompt
        conflict_text = ""
        if unresolved_conflicts:
            conflict_lines = []
            for c in unresolved_conflicts[:3]:  # cap for prompt length
                conflict_lines.append(
                    f"  • \"{c.get('claim_a', '')}\" (Source: {c.get('source_a', {}).get('source_type', 'unknown')})"
                    f" vs \"{c.get('claim_b', '')}\" (Source: {c.get('source_b', {}).get('source_type', 'unknown')})"
                )
            conflict_text = "\n".join(conflict_lines)

        prompt = ABSTENTION_PROMPT.format(
            query=query,
            reason=reason_detail,
            conflicts=conflict_text or "None",
            language=language,
        )

    try:
        response = await generate_response(prompt)
        return response.strip()
    except Exception as e:
        logger.warning(f"Abstention LLM response failed: {e}")
        # Fallback static messages
        return _static_abstention_message(reason, language, requested_cycle)


def _static_abstention_message(
    reason: AbstentionReason,
    language: str,
    requested_cycle: Optional[str],
) -> str:
    """Hard-coded fallback messages when LLM is unavailable."""
    cycle_note = f" for the {requested_cycle} admission cycle" if requested_cycle else ""

    messages = {
        AbstentionReason.NO_EVIDENCE: (
            f"I could not find any relevant information{cycle_note} in the available documents. "
            "Please check the official college website or contact the admissions office directly."
        ),
        AbstentionReason.TEMPORAL_MISMATCH: (
            f"The documents in my knowledge base do not contain verified information{cycle_note}. "
            "The available information may be from a different admission cycle. "
            "Please consult the college's official admission portal for current details."
        ),
        AbstentionReason.UNRESOLVED_CONFLICT: (
            f"I found conflicting information{cycle_note} from multiple sources that I cannot resolve. "
            "Providing a single answer might be misleading. "
            "Please verify directly with the college's admissions office."
        ),
        AbstentionReason.INSUFFICIENT_SUPPORT: (
            "The available documents do not provide sufficient evidence to answer this question confidently. "
            "Please check the official college website or contact the admissions office."
        ),
        AbstentionReason.CITATION_FAILURE: (
            "I was unable to verify the citations for this answer against the source documents. "
            "Please check the college's official website for accurate information."
        ),
        AbstentionReason.AMBIGUOUS_QUERY: (
            "Your question needs more detail for me to give you an accurate answer. "
            "Could you please specify the college name and admission year you are asking about?"
        ),
        AbstentionReason.CYCLE_NOT_VERIFIABLE: (
            f"I cannot verify the admission cycle for this information. "
            "Please confirm the details with the official college portal."
        ),
    }
    return messages.get(reason, (
        "I don't have sufficient verified information to answer this question. "
        "Please refer to the official college website."
    ))
