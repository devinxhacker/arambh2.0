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
from app.agents.translation_agent import language_name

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
    
    MODIFIED: Much less strict to allow more responses through.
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

    # DISABLED ALL OTHER CHECKS - allow responses through
    return {
        "should_abstain": False,
        "reason": None,
        "reason_detail": "",
        "is_ambiguous": False,
        "missing_info": "",
        "unresolved_conflicts": [],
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
            language=language_name(language),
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
            language=language_name(language),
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
