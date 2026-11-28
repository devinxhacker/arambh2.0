"""
Enhanced RAG Agent — Temporal and Conflict-Aware Evidence Verification Pipeline.

Implements the 7-stage research framework described in:
  "Temporal and Conflict-Aware Evidence Verification for Reliable
   RAG-Based University Admission Assistance"

Pipeline stages (LangGraph nodes):
  Stage 1: query_understanding      — intent + entity extraction + cycle detection
  Stage 2: temporal_retrieval       — cycle-aware hybrid retrieval + temporal scoring
  Stage 3: conflict_detection       — NLI-based contradiction detection across docs
  Stage 4: evidence_verification    — claim-level NLI verification of preliminary answer
  Stage 5: evidence_grounded_generation — generate answer from verified evidence
  Stage 6: citation_validation      — validate that citations support their claims
  Stage 7: abstention_check         — abstain or clarify when evidence is insufficient
"""
from typing import TypedDict, List, Dict, Any, Optional, AsyncGenerator
from langgraph.graph import StateGraph, END
import logging
import os

from app.agents.query_agent import analyze_query
from app.rag.retriever import retrieve
from app.agents.llm_provider import generate_response, stream_response
from app.prompts.templates import (
    SYSTEM_PROMPT,
    RAG_PROMPT_TEMPLATE,
    EVIDENCE_GROUNDED_SYSTEM_PROMPT,
    EVIDENCE_GROUNDED_PROMPT,
    PRELIMINARY_ANSWER_PROMPT,
)
from app.memory.conversation_memory import format_history

logger = logging.getLogger(__name__)

MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE_SCORE", "0.5"))
ENABLE_CONFLICT_DETECTION = os.getenv("ENABLE_CONFLICT_DETECTION", "true").lower() == "true"
ENABLE_EVIDENCE_VERIFICATION = os.getenv("ENABLE_EVIDENCE_VERIFICATION", "true").lower() == "true"
ENABLE_CITATION_VALIDATION = os.getenv("ENABLE_CITATION_VALIDATION", "true").lower() == "true"


class RAGState(TypedDict):
    # Input
    query: str
    session_id: str
    user_id: str
    language: str
    college_filter: Optional[str]
    conversation_history: List[Dict]

    # Stage 1: Query Understanding
    query_analysis: Dict[str, Any]
    admission_cycle: Optional[str]          # extracted from query

    # Stage 2: Temporal Retrieval
    retrieved_docs: List[Dict[str, Any]]
    context: str
    confidence: float

    # Stage 3: Conflict Detection
    conflict_result: Dict[str, Any]
    filtered_docs: List[Dict[str, Any]]     # docs after conflict filtering

    # Stage 4: Evidence Verification
    preliminary_answer: str
    verification_results: List[Dict[str, Any]]
    verification_summary: Dict[str, Any]

    # Stage 5: Evidence-Grounded Generation
    response: str

    # Stage 6: Citation Validation
    citation_result: Dict[str, Any]

    # Stage 7: Abstention
    abstention_decision: Dict[str, Any]
    abstained: bool

    # Output metadata
    sources: List[Dict]
    error: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: Query Understanding
# ─────────────────────────────────────────────────────────────────────────────

async def query_understanding_node(state: RAGState) -> RAGState:
    """Stage 1: Analyze query for intent, entities, admission cycle, and ambiguity."""
    analysis = await analyze_query(state["query"])
    state["query_analysis"] = analysis
    state["language"] = analysis.get("language", state.get("language", "en"))

    # Extract admission cycle from entities
    entities = analysis.get("entities", {})
    cycle = entities.get("admission_cycle") or entities.get("year")
    state["admission_cycle"] = str(cycle) if cycle else None

    logger.info(
        f"Query understood: intent={analysis.get('intent')}, "
        f"cycle={state['admission_cycle']}, "
        f"ambiguous={analysis.get('is_ambiguous', False)}"
    )
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Temporal and Context-Aware Retrieval
# ─────────────────────────────────────────────────────────────────────────────

async def temporal_retrieval_node(state: RAGState) -> RAGState:
    """Stage 2: Retrieve docs with temporal cycle awareness + applicability scoring.
    Falls back to web search when the local knowledge base has no relevant docs.
    """
    analysis = state.get("query_analysis", {})
    college_id = state.get("college_filter") or analysis.get("entities", {}).get("college_id")
    search_query = analysis.get("cleaned_query") or state["query"]
    admission_cycle = state.get("admission_cycle")

    docs = await retrieve(
        query=search_query,
        top_k=5,
        college_id=college_id,
        admission_cycle=admission_cycle,
    )

    # Web search fallback when local KB is empty
    used_web_search = False
    if not docs:
        logger.info(f"No local docs — falling back to web search for: {search_query}")
        from app.agents.web_search import web_search
        web_query = f"{search_query} admission fees cutoff India college"
        docs = await web_search(web_query, max_results=5)
        used_web_search = bool(docs)

    state["retrieved_docs"] = docs

    # Build context string with source numbering (used in Stage 5/6 citations)
    if docs:
        context_parts = []
        for i, doc in enumerate(docs, 1):
            source = doc.get("college_name") or doc.get("source_url") or "Unknown Source"
            cycle_tag = f" [{doc.get('admission_cycle', '')} cycle]" if doc.get("admission_cycle") else ""
            status_tag = f" ({doc.get('temporal_status', 'undated')})" if doc.get("temporal_status") != "undated" else ""
            context_parts.append(
                f"[Source {i}: {source}{cycle_tag}{status_tag}]\n{doc['text']}"
            )
        state["context"] = "\n\n".join(context_parts)
        state["confidence"] = docs[0].get("rerank_score", docs[0].get("score", 0.5))
    else:
        state["context"] = ""
        state["confidence"] = 0.0

    logger.info(
        f"Retrieved {len(docs)} docs. "
        f"Temporal: {[d.get('temporal_status') for d in docs]}"
    )
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 3: Source-Aware Conflict Detection
# ─────────────────────────────────────────────────────────────────────────────

async def conflict_detection_node(state: RAGState) -> RAGState:
    """Stage 3: Detect contradictions between retrieved documents using NLI."""
    if not ENABLE_CONFLICT_DETECTION or not state["retrieved_docs"]:
        state["conflict_result"] = {
            "has_conflicts": False,
            "conflicts": [],
            "unresolved_conflicts": [],
            "clean_docs": state["retrieved_docs"],
        }
        state["filtered_docs"] = state["retrieved_docs"]
        return state

    from app.agents.conflict_detector import detect_conflicts
    conflict_result = await detect_conflicts(
        docs=state["retrieved_docs"],
        requested_cycle=state.get("admission_cycle"),
    )
    state["conflict_result"] = conflict_result

    # Use conflict-annotated docs going forward; conflict_flag field tells
    # later stages which docs to de-prioritize
    state["filtered_docs"] = conflict_result.get("clean_docs", state["retrieved_docs"])

    if conflict_result["has_conflicts"]:
        logger.warning(
            f"Conflicts detected: {len(conflict_result['conflicts'])} total, "
            f"{len(conflict_result['unresolved_conflicts'])} unresolved"
        )
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 4: Neural Evidence Verification
# ─────────────────────────────────────────────────────────────────────────────

async def evidence_verification_node(state: RAGState) -> RAGState:
    """Stage 4: Generate preliminary answer, then verify each claim via NLI."""
    if not state["context"]:
        state["preliminary_answer"] = ""
        state["verification_results"] = []
        state["verification_summary"] = {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unsupported": 0,
            "support_ratio": 0.0,
            "should_abstain": True,
        }
        return state

    # Generate preliminary answer (not shown to user — only for verification)
    prelim_prompt = PRELIMINARY_ANSWER_PROMPT.format(
        context=state["context"],
        query=state["query"],
    )
    prelim_answer = await generate_response(prelim_prompt)
    state["preliminary_answer"] = prelim_answer

    if not ENABLE_EVIDENCE_VERIFICATION:
        state["verification_results"] = []
        state["verification_summary"] = {
            "total_claims": 0,
            "supported": 1,
            "contradicted": 0,
            "unsupported": 0,
            "support_ratio": 1.0,
            "should_abstain": False,
        }
        return state

    from app.agents.evidence_verifier import (
        decompose_into_claims,
        verify_claims,
        compute_verification_summary,
    )

    claims = decompose_into_claims(prelim_answer)
    if not claims:
        state["verification_results"] = []
        state["verification_summary"] = {
            "total_claims": 0, "supported": 0, "contradicted": 0,
            "unsupported": 0, "support_ratio": 0.0, "should_abstain": False,
        }
        return state

    verification_results = await verify_claims(
        claims=claims,
        docs=state["filtered_docs"],
    )
    summary = compute_verification_summary(verification_results)

    state["verification_results"] = verification_results
    state["verification_summary"] = summary

    logger.info(
        f"Verification: support_ratio={summary['support_ratio']:.2%}, "
        f"should_abstain={summary['should_abstain']}"
    )
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 7 (check before generation): Abstention Decision
# ─────────────────────────────────────────────────────────────────────────────

async def abstention_check_node(state: RAGState) -> RAGState:
    """Stage 7 (pre-generation check): Decide whether to abstain before generating final answer."""
    from app.agents.abstention_handler import should_abstain, generate_abstention_response

    decision = should_abstain(
        retrieved_docs=state["retrieved_docs"],
        verification_summary=state.get("verification_summary"),
        conflict_result=state.get("conflict_result"),
        citation_result=None,  # citation not yet run
        query_analysis=state.get("query_analysis"),
        requested_cycle=state.get("admission_cycle"),
    )
    state["abstention_decision"] = decision

    if decision["should_abstain"]:
        state["abstained"] = True
        abstention_response = await generate_abstention_response(
            query=state["query"],
            reason=decision["reason"],
            reason_detail=decision["reason_detail"],
            language=state.get("language", "en"),
            is_ambiguous=decision.get("is_ambiguous", False),
            missing_info=decision.get("missing_info", ""),
            unresolved_conflicts=decision.get("unresolved_conflicts", []),
            requested_cycle=state.get("admission_cycle"),
        )
        state["response"] = abstention_response
        state["sources"] = []
    else:
        state["abstained"] = False

    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 5: Evidence-Grounded Answer Generation
# ─────────────────────────────────────────────────────────────────────────────

async def evidence_grounded_generation_node(state: RAGState) -> RAGState:
    """Stage 5: Generate final answer using only verified evidence with inline citations."""
    # Skip if already abstained
    if state.get("abstained"):
        return state

    if not state["context"]:
        state["response"] = (
            "I don't have specific information about this in my knowledge base. "
            "Please check the official college website or contact the admissions office directly."
        )
        state["sources"] = []
        return state

    # Build conflict summary string for the prompt
    conflict_result = state.get("conflict_result", {})
    conflicts = conflict_result.get("conflicts", [])
    unresolved = conflict_result.get("unresolved_conflicts", [])

    if unresolved:
        conflict_summary = f"⚠️ {len(unresolved)} unresolved conflict(s) detected:\n"
        for c in unresolved[:2]:
            conflict_summary += (
                f"  • \"{c.get('claim_a', '')}\" ({c.get('source_a', {}).get('source_type', '')}) "
                f"vs \"{c.get('claim_b', '')}\" ({c.get('source_b', {}).get('source_type', '')})\n"
            )
    elif conflicts:
        conflict_summary = (
            f"Note: {len(conflicts)} conflict(s) were found and resolved — "
            "lower-authority sources were de-prioritized."
        )
    else:
        conflict_summary = "No conflicts detected."

    # Use the evidence-grounded prompt with inline citation instructions
    history_str = format_history(state.get("conversation_history", []))
    system = EVIDENCE_GROUNDED_SYSTEM_PROMPT.format(language=state.get("language", "en"))
    prompt = EVIDENCE_GROUNDED_PROMPT.format(
        context=state["context"],
        admission_cycle=state.get("admission_cycle") or "not specified",
        conflict_summary=conflict_summary,
        history=history_str,
        query=state["query"],
    )

    response = await generate_response(prompt, system=system)
    state["response"] = response

    # Build sources list
    seen = set()
    sources = []
    for doc in state["filtered_docs"]:
        key = doc.get("source_url") or doc.get("college_name") or ""
        if key and key not in seen:
            seen.add(key)
            sources.append({
                "college_name": doc.get("college_name"),
                "source_url": doc.get("source_url"),
                "doc_type": doc.get("doc_type"),
                "source_type": doc.get("source_type"),
                "admission_cycle": doc.get("admission_cycle"),
                "verification_status": doc.get("verification_status"),
                "temporal_status": doc.get("temporal_status"),
                "relevance": round(doc.get("rerank_score", doc.get("score", 0)), 3),
            })
    state["sources"] = sources[:3]

    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 6: Citation Validation
# ─────────────────────────────────────────────────────────────────────────────

async def citation_validation_node(state: RAGState) -> RAGState:
    """Stage 6: Validate that inline citations in the response support their claims."""
    if state.get("abstained") or not ENABLE_CITATION_VALIDATION:
        state["citation_result"] = {"all_valid": True}
        return state

    from app.agents.citation_validator import validate_citations

    citation_result = await validate_citations(
        answer=state["response"],
        docs=state["filtered_docs"],
        requested_cycle=state.get("admission_cycle"),
        use_llm=True,
    )
    state["citation_result"] = citation_result

    # Use corrected answer (invalid citations are flagged with ⚠️)
    if not citation_result.get("all_valid"):
        state["response"] = citation_result.get("corrected_answer", state["response"])

        # Re-run abstention check post-citation validation
        from app.agents.abstention_handler import should_abstain, generate_abstention_response
        post_citation_decision = should_abstain(
            retrieved_docs=state["retrieved_docs"],
            verification_summary=state.get("verification_summary"),
            conflict_result=state.get("conflict_result"),
            citation_result=citation_result,
            query_analysis=state.get("query_analysis"),
            requested_cycle=state.get("admission_cycle"),
        )
        if post_citation_decision["should_abstain"] and not state.get("abstained"):
            state["abstained"] = True
            state["abstention_decision"] = post_citation_decision
            state["response"] = await generate_abstention_response(
                query=state["query"],
                reason=post_citation_decision["reason"],
                reason_detail=post_citation_decision["reason_detail"],
                language=state.get("language", "en"),
                unresolved_conflicts=post_citation_decision.get("unresolved_conflicts", []),
                requested_cycle=state.get("admission_cycle"),
            )

    return state


# ─────────────────────────────────────────────────────────────────────────────
# Graph Construction
# ─────────────────────────────────────────────────────────────────────────────

def build_rag_graph() -> StateGraph:
    """Build the 7-stage enhanced LangGraph RAG pipeline."""
    graph = StateGraph(RAGState)

    # Register nodes
    graph.add_node("query_understanding", query_understanding_node)      # Stage 1
    graph.add_node("temporal_retrieval", temporal_retrieval_node)        # Stage 2
    graph.add_node("conflict_detection", conflict_detection_node)        # Stage 3
    graph.add_node("evidence_verification", evidence_verification_node)  # Stage 4
    graph.add_node("abstention_check", abstention_check_node)            # Stage 7 (pre)
    graph.add_node("evidence_grounded_generation",                       # Stage 5
                   evidence_grounded_generation_node)
    graph.add_node("citation_validation", citation_validation_node)      # Stage 6

    # Define edges
    graph.set_entry_point("query_understanding")
    graph.add_edge("query_understanding", "temporal_retrieval")
    graph.add_edge("temporal_retrieval", "conflict_detection")
    graph.add_edge("conflict_detection", "evidence_verification")
    graph.add_edge("evidence_verification", "abstention_check")
    graph.add_edge("abstention_check", "evidence_grounded_generation")
    graph.add_edge("evidence_grounded_generation", "citation_validation")
    graph.add_edge("citation_validation", END)

    return graph.compile()


# Singleton compiled graph
_rag_graph = None


def get_rag_graph():
    global _rag_graph
    if _rag_graph is None:
        _rag_graph = build_rag_graph()
    return _rag_graph


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

async def run_rag_pipeline(
    query: str,
    session_id: str,
    user_id: str,
    language: str = "en",
    college_filter: Optional[str] = None,
    conversation_history: List[Dict] = [],
) -> Dict[str, Any]:
    """Run the full 7-stage enhanced RAG pipeline and return the result."""
    graph = get_rag_graph()
    initial_state: RAGState = {
        "query": query,
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "college_filter": college_filter,
        "conversation_history": conversation_history,
        "query_analysis": {},
        "admission_cycle": None,
        "retrieved_docs": [],
        "context": "",
        "confidence": 0.0,
        "conflict_result": {},
        "filtered_docs": [],
        "preliminary_answer": "",
        "verification_results": [],
        "verification_summary": {},
        "response": "",
        "citation_result": {},
        "abstention_decision": {},
        "abstained": False,
        "sources": [],
        "error": None,
    }

    result = await graph.ainvoke(initial_state)

    return {
        "response": result["response"],
        "sources": result["sources"],
        "confidence": result["confidence"],
        "intent": result.get("query_analysis", {}).get("intent", "general"),
        "language": result["language"],
        "admission_cycle": result.get("admission_cycle"),
        "abstained": result.get("abstained", False),
        "abstention_reason": result.get("abstention_decision", {}).get("reason"),
        # Research framework metadata (useful for evaluation / Stage 8 metrics)
        "verification_summary": result.get("verification_summary", {}),
        "conflict_summary": {
            "has_conflicts": result.get("conflict_result", {}).get("has_conflicts", False),
            "total_conflicts": len(result.get("conflict_result", {}).get("conflicts", [])),
            "unresolved_conflicts": len(result.get("conflict_result", {}).get("unresolved_conflicts", [])),
        },
        "citation_valid": result.get("citation_result", {}).get("all_valid", True),
    }


async def stream_rag_pipeline(
    query: str,
    session_id: str,
    user_id: str,
    language: str = "en",
    college_filter: Optional[str] = None,
    conversation_history: List[Dict] = [],
) -> AsyncGenerator[Dict, None]:
    """Stream the enhanced RAG response.

    Stages 1–6 run synchronously first (retrieval, verification, conflict detection),
    then the final answer is streamed token by token. This matches the original
    streaming contract while adding the research verification pipeline.
    """
    # ── Stages 1–4: run non-streaming pipeline first ──────────────────────
    from app.agents.query_agent import analyze_query
    from app.rag.retriever import retrieve
    from app.agents.conflict_detector import detect_conflicts
    from app.agents.evidence_verifier import (
        decompose_into_claims, verify_claims, compute_verification_summary
    )
    from app.agents.abstention_handler import should_abstain, generate_abstention_response
    from app.prompts.templates import (
        EVIDENCE_GROUNDED_SYSTEM_PROMPT, EVIDENCE_GROUNDED_PROMPT, PRELIMINARY_ANSWER_PROMPT
    )
    from app.memory.conversation_memory import format_history

    # Stage 1
    analysis = await analyze_query(query)
    entities = analysis.get("entities", {})
    cycle = entities.get("admission_cycle") or entities.get("year")
    admission_cycle = str(cycle) if cycle else None
    lang = analysis.get("language", language)
    college_id = college_filter or entities.get("college_id")
    search_query = analysis.get("cleaned_query") or query

    # Stage 2
    docs = await retrieve(
        query=search_query, top_k=5,
        college_id=college_id, admission_cycle=admission_cycle
    )

    # ── Web search fallback ────────────────────────────────────────────────
    # If the local knowledge base has nothing, search the web and use those
    # results as evidence. This ensures the chatbot always gives a useful
    # answer even when no documents have been ingested for a college.
    used_web_search = False
    if not docs:
        logger.info(f"No local docs for '{search_query}' — falling back to web search")
        from app.agents.web_search import web_search
        web_query = f"{search_query} admission fees cutoff India college"
        docs = await web_search(web_query, max_results=5)
        used_web_search = bool(docs)

    # Build numbered context
    sources = []
    context_parts = []
    seen = set()
    for i, doc in enumerate(docs, 1):
        source_name = doc.get("college_name") or doc.get("source_url") or "Unknown"
        cycle_tag = f" [{doc.get('admission_cycle', '')} cycle]" if doc.get("admission_cycle") else ""
        context_parts.append(f"[Source {i}: {source_name}{cycle_tag}]\n{doc['text']}")
        key = doc.get("source_url") or doc.get("college_name") or ""
        if key and key not in seen:
            seen.add(key)
            sources.append({
                "college_name": doc.get("college_name"),
                "source_url": doc.get("source_url"),
                "doc_type": doc.get("doc_type"),
                "source_type": doc.get("source_type"),
                "admission_cycle": doc.get("admission_cycle"),
                "temporal_status": doc.get("temporal_status"),
            })
    context = "\n\n".join(context_parts)

    # Yield sources early (matches original streaming contract)
    yield {"type": "sources", "sources": sources[:3]}

    if not docs:
        yield {
            "type": "token",
            "content": (
                "I don't have specific information about this. "
                "Please check the official college website."
            )
        }
        return

    # Stage 3: Conflict detection
    conflict_result = {"has_conflicts": False, "conflicts": [], "unresolved_conflicts": [], "clean_docs": docs}
    if ENABLE_CONFLICT_DETECTION:
        conflict_result = await detect_conflicts(docs=docs, requested_cycle=admission_cycle)
    filtered_docs = conflict_result.get("clean_docs", docs)

    # Stage 4: Evidence verification via preliminary answer
    verification_summary = {"should_abstain": False, "support_ratio": 1.0}
    if ENABLE_EVIDENCE_VERIFICATION and context:
        prelim_prompt = PRELIMINARY_ANSWER_PROMPT.format(context=context, query=query)
        prelim_answer = await generate_response(prelim_prompt)
        claims = decompose_into_claims(prelim_answer)
        if claims:
            ver_results = await verify_claims(claims=claims, docs=filtered_docs)
            verification_summary = compute_verification_summary(ver_results)

    # Stage 7: Abstention check
    decision = should_abstain(
        retrieved_docs=docs,
        verification_summary=verification_summary,
        conflict_result=conflict_result,
        citation_result=None,
        query_analysis=analysis,
        requested_cycle=admission_cycle,
    )

    if decision["should_abstain"]:
        abstention_response = await generate_abstention_response(
            query=query,
            reason=decision["reason"],
            reason_detail=decision["reason_detail"],
            language=lang,
            is_ambiguous=decision.get("is_ambiguous", False),
            missing_info=decision.get("missing_info", ""),
            unresolved_conflicts=decision.get("unresolved_conflicts", []),
            requested_cycle=admission_cycle,
        )
        yield {"type": "token", "content": abstention_response}
        yield {
            "type": "metadata",
            "confidence": 0.0,
            "intent": analysis.get("intent"),
            "abstained": True,
            "abstention_reason": str(decision["reason"]),
        }
        return

    # Stage 5: Evidence-grounded streaming generation
    unresolved = conflict_result.get("unresolved_conflicts", [])
    if unresolved:
        conflict_summary = (
            f"⚠️ {len(unresolved)} unresolved conflict(s) found. "
            "Presenting both sides where applicable."
        )
    elif conflict_result.get("has_conflicts"):
        conflict_summary = "Conflicts found and resolved — using highest-authority sources."
    else:
        conflict_summary = "No conflicts detected."

    history_str = format_history(conversation_history)
    system = EVIDENCE_GROUNDED_SYSTEM_PROMPT.format(language=lang)
    prompt = EVIDENCE_GROUNDED_PROMPT.format(
        context=context,
        admission_cycle=admission_cycle or "not specified",
        conflict_summary=conflict_summary,
        history=history_str,
        query=query,
    )

    async for token in stream_response(prompt, system=system):
        yield {"type": "token", "content": token}

    confidence = docs[0].get("rerank_score", docs[0].get("score", 0.5)) if docs else 0.0
    yield {
        "type": "metadata",
        "confidence": round(confidence, 3),
        "intent": analysis.get("intent"),
        "admission_cycle": admission_cycle,
        "abstained": False,
        "used_web_search": used_web_search,
        "conflict_summary": {
            "has_conflicts": conflict_result.get("has_conflicts"),
            "unresolved": len(unresolved),
        },
        "verification_summary": verification_summary,
    }
