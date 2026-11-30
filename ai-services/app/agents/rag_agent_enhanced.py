"""
Enhanced RAG Agent with all new features integrated.

Includes:
- Hybrid RAG + Web Search with tool selection
- Response formatting
- Semantic memory
- Real-time agent status updates
- College comparisons
- Consensus validation
"""
from typing import TypedDict, List, Dict, Any, Optional, AsyncGenerator, Callable
from langgraph.graph import StateGraph, END
import logging
import os

from app.agents.query_agent import analyze_query, detect_language
from app.agents.query_router import classify_query, should_search_web
from app.agents.translation_agent import language_name
from app.rag.retriever import retrieve
from app.agents.tavily_search import tavily_search_configured, tavily_web_search
from app.agents.response_formatter import format_response_for_ui, inject_sources_as_footnotes
from app.agents.semantic_memory import build_enhanced_conversation_history
from app.agents.comparison_agent import generate_college_comparison
from app.agents.consensus_validator import compute_data_consensus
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

# Feature flags
ENABLE_RAG_SEARCH = os.getenv("ENABLE_RAG_SEARCH", "true").lower() == "true"
ENABLE_WEB_SEARCH = os.getenv("ENABLE_WEB_SEARCH", "true").lower() == "true"
ENABLE_MARKDOWN_FORMATTING = os.getenv("ENABLE_MARKDOWN_FORMATTING", "true").lower() == "true"
ENABLE_CONFLICT_DETECTION = os.getenv("ENABLE_CONFLICT_DETECTION", "true").lower() == "true"
ENABLE_EVIDENCE_VERIFICATION = os.getenv("ENABLE_EVIDENCE_VERIFICATION", "true").lower() == "true"
ENABLE_CITATION_VALIDATION = os.getenv("ENABLE_CITATION_VALIDATION", "true").lower() == "true"

MIN_CONFIDENCE = float(os.getenv("MIN_CONFIDENCE_SCORE", "0.5"))


class RAGState(TypedDict):
    # Input
    query: str
    session_id: str
    user_id: str
    language: str
    college_filter: Optional[str]
    conversation_history: List[Dict]
    enable_rag: bool
    enable_web_search: bool
    status_callback: Optional[Callable]  # For streaming agent status

    # Stage 1: Query Understanding
    query_analysis: Dict[str, Any]
    request_route: str
    admission_cycle: Optional[str]
    is_comparison_query: bool
    comparison_colleges: List[str]
    comparison_criteria: List[str]

    # Stage 2: Hybrid Retrieval
    retrieved_docs_rag: List[Dict[str, Any]]
    retrieved_docs_web: List[Dict[str, Any]]
    retrieved_docs: List[Dict[str, Any]]  # Merged
    context: str
    confidence: float
    source_mix: Dict[str, int]
    web_search_status: str

    # Stage 3: Conflict Detection
    conflict_result: Dict[str, Any]
    filtered_docs: List[Dict[str, Any]]

    # Stage 4: Evidence Verification
    preliminary_answer: str
    verification_results: List[Dict[str, Any]]
    verification_summary: Dict[str, Any]

    # Stage 5: College Comparison (optional)
    comparison_table: Optional[str]

    # Stage 6: Evidence-Grounded Generation
    response: str

    # Stage 7: Response Formatting
    formatted_response: Dict[str, Any]

    # Stage 8: Citation Validation
    citation_result: Dict[str, Any]

    # Stage 9: Abstention
    abstention_decision: Dict[str, Any]
    abstained: bool

    # Output metadata
    sources: List[Dict]
    agent_status: Optional[Dict]
    error: Optional[str]


# ─────────────────────────────────────────────────────────────────────────────
# Stage 1: Query Understanding with Comparison Detection
# ─────────────────────────────────────────────────────────────────────────────

async def query_understanding_node(state: RAGState) -> RAGState:
    """Enhanced Stage 1: Detect query type including comparisons."""
    
    if state.get("status_callback"):
        state["status_callback"]({
            "type": "agent_status",
            "stage": "understanding",
            "action": "Understanding your question...",
            "progress": 5
        })
    
    route = classify_query(state["query"], state.get("conversation_history", []))
    state["request_route"] = route
    if route != "admissions":
        requested_language = state.get("language", "auto")
        detected_language = detect_language(state["query"])
        state["language"] = (
            requested_language
            if requested_language in {"en", "hi", "mr"}
            else detected_language
        )
        state["query_analysis"] = {"intent": route, "language": state["language"]}
        state["admission_cycle"] = None
        state["is_comparison_query"] = False
        state["comparison_colleges"] = []
        state["comparison_criteria"] = []
        return state

    analysis = await analyze_query(state["query"])
    state["query_analysis"] = analysis
    requested_language = state.get("language", "auto")
    state["language"] = (
        requested_language
        if requested_language in {"en", "hi", "mr"}
        else analysis.get("language", "en")
    )
    
    # Extract cycle
    entities = analysis.get("entities", {})
    cycle = entities.get("admission_cycle") or entities.get("year")
    state["admission_cycle"] = str(cycle) if cycle else None
    
    # Detect comparison queries
    is_comparison = any(word in state["query"].lower() for word in ["compare", "vs", "versus", "difference between"])
    state["is_comparison_query"] = is_comparison
    
    if is_comparison:
        # Extract college names from query
        colleges = extract_college_names_from_query(state["query"])
        criteria = extract_comparison_criteria_from_query(state["query"])
        state["comparison_colleges"] = colleges
        state["comparison_criteria"] = criteria
        logger.info(f"Comparison query detected: {colleges} on {criteria}")
    
    logger.info(f"Query understood: intent={analysis.get('intent')}, comparison={is_comparison}")
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 2: Hybrid Retrieval (RAG + Web Search)
# ─────────────────────────────────────────────────────────────────────────────

async def hybrid_retrieval_node(state: RAGState) -> RAGState:
    """
    Enhanced Stage 2: Merge RAG and Web Search results.
    
    Respects user tool preferences:
    - enable_rag: Use local knowledge base
    - enable_web_search: Use web search
    - At least one must be True (enforced upstream)
    """
    
    if state.get("status_callback"):
        state["status_callback"]({
            "type": "agent_status",
            "stage": "retrieval",
            "action": "Searching for relevant information...",
            "progress": 15
        })
    
    analysis = state.get("query_analysis", {})
    college_id = state.get("college_filter") or analysis.get("entities", {}).get("college_id")
    search_query = analysis.get("cleaned_query") or state["query"]
    admission_cycle = state.get("admission_cycle")
    
    # Search the local knowledge base first; use the web selectively below.
    rag_docs = []
    web_docs = []
    
    if state.get("enable_rag", ENABLE_RAG_SEARCH):
        try:
            if state.get("status_callback"):
                state["status_callback"]({
                    "stage": "retrieval",
                    "action": "Searching college database...",
                    "progress": 20
                })
            
            rag_docs = await retrieve(
                query=search_query,
                top_k=5,
                college_id=college_id,
                admission_cycle=admission_cycle,
            )
        except Exception as e:
            logger.warning(f"RAG retrieval failed: {e}")
    
    user_web_search_enabled = state.get("enable_web_search", True)
    web_search_enabled = user_web_search_enabled and ENABLE_WEB_SEARCH
    should_use_web = (
        web_search_enabled
        and (
            not state.get("enable_rag", ENABLE_RAG_SEARCH)
            or should_search_web(state["query"])
            or not rag_docs
            or (
                admission_cycle
                and rag_docs
                and all(doc.get("temporal_status") == "cycle_mismatch" for doc in rag_docs)
            )
        )
    )
    if not user_web_search_enabled:
        web_search_status = "disabled"
    elif not ENABLE_WEB_SEARCH:
        web_search_status = "feature_disabled"
    elif not should_use_web:
        web_search_status = "not_needed"
    elif not tavily_search_configured():
        logger.warning("Web search was requested but TAVILY_API_KEY is not configured")
        web_search_status = "unavailable"
    else:
        web_search_status = "failed"
        try:
            if state.get("status_callback"):
                state["status_callback"]({
                    "stage": "retrieval",
                    "action": "Searching the web...",
                    "progress": 30
                })
            
            web_docs = await tavily_web_search(
                query=search_query,
                max_results=3,
                enable_web_search=True,
            )
            web_search_status = "used" if web_docs else "no_results"
        except Exception as e:
            logger.warning(f"Web search failed: {e}")
    state["web_search_status"] = web_search_status
    
    # Merge results
    state["retrieved_docs_rag"] = rag_docs
    state["retrieved_docs_web"] = web_docs
    
    # Combine and deduplicate
    merged = merge_documents(rag_docs, web_docs)
    state["retrieved_docs"] = merged
    
    # Build context
    if merged:
        context_parts = []
        for i, doc in enumerate(merged, 1):
            source = doc.get("college_name") or doc.get("source_url") or "Source"
            source_type = doc.get("source_type", "unknown")
            cred = doc.get("credibility_score", 0)
            context_parts.append(
                f"[Source {i}: {source} ({source_type}, credibility {cred:.0%})]\n{doc['text']}"
            )
        state["context"] = "\n\n".join(context_parts)
        state["confidence"] = merged[0].get("rerank_score", merged[0].get("score", 0.5))
    else:
        state["context"] = ""
        state["confidence"] = 0.0
    
    state["source_mix"] = {
        "rag": len(rag_docs),
        "web": len(web_docs),
    }
    
    logger.info(f"Retrieved {len(rag_docs)} RAG docs + {len(web_docs)} web docs = {len(merged)} merged")
    return state


async def direct_response_node(state: RAGState) -> RAGState:
    """Respond to greetings and out-of-scope prompts without invoking tools."""
    route = state.get("request_route")
    requested_language = state.get("language", "auto")
    detected_language = detect_language(state["query"])
    language = (
        requested_language
        if requested_language in {"en", "hi", "mr"}
        else detected_language
    )
    state["language"] = language
    query = state["query"].strip().lower()
    if route == "identity":
        responses = {
            "en": "I'm Arambh, an AI assistant focused on Indian engineering and polytechnic college admissions. I can help with fees, cutoffs, placements, scholarships, branches, and admission requirements.",
            "hi": "मैं Arambh हूँ, भारतीय इंजीनियरिंग और पॉलिटेक्निक कॉलेजों के प्रवेश पर केंद्रित एक AI सहायक। मैं फीस, कटऑफ, प्लेसमेंट, छात्रवृत्ति, शाखाओं और प्रवेश की आवश्यकताओं में मदद कर सकता हूँ।",
            "mr": "मी Arambh आहे, भारतीय अभियांत्रिकी आणि पॉलिटेक्निक महाविद्यालयांच्या प्रवेशासाठीचा AI सहाय्यक. शुल्क, कटऑफ, प्लेसमेंट, शिष्यवृत्ती, शाखा आणि प्रवेशाच्या अटींबद्दल मी मदत करू शकतो.",
        }
    elif route == "small_talk":
        responses = {
            "en": "Hi! I can help with Indian engineering and polytechnic college admissions, including fees, cutoffs, placements, and branches. What would you like to know?",
            "hi": "नमस्ते! मैं भारतीय इंजीनियरिंग और पॉलिटेक्निक कॉलेजों के प्रवेश, फीस, कटऑफ, प्लेसमेंट और शाखाओं के बारे में मदद कर सकता हूँ। आप क्या जानना चाहेंगे?",
            "mr": "नमस्कार! मी भारतीय अभियांत्रिकी आणि पॉलिटेक्निक महाविद्यालयांचे प्रवेश, शुल्क, कटऑफ, प्लेसमेंट आणि शाखांबद्दल मदत करू शकतो. तुम्हाला काय जाणून घ्यायचे आहे?",
        }
        if query.startswith(("thank", "thx")):
            responses = {
                "en": "You're welcome! Let me know if you have a college admissions question.",
                "hi": "आपका स्वागत है! कॉलेज प्रवेश से जुड़ा कोई सवाल हो तो बताइए।",
                "mr": "आपले स्वागत आहे! महाविद्यालयीन प्रवेशाबद्दल काही प्रश्न असल्यास विचारा.",
            }
        elif query.startswith(("bye", "goodbye", "see you")):
            responses = {
                "en": "Goodbye! I'm here whenever you have a college admissions question.",
                "hi": "अलविदा! कॉलेज प्रवेश से जुड़ा सवाल हो तो मैं मदद के लिए यहाँ हूँ।",
                "mr": "निरोप! महाविद्यालयीन प्रवेशाबद्दल प्रश्न असल्यास मी मदतीसाठी उपलब्ध आहे.",
            }
        elif query.startswith("how are you"):
            responses = {
                "en": "I'm ready to help with Indian engineering and polytechnic college admissions. What would you like to know?",
                "hi": "मैं भारतीय इंजीनियरिंग और पॉलिटेक्निक कॉलेजों के प्रवेश में मदद के लिए तैयार हूँ। आप क्या जानना चाहेंगे?",
                "mr": "मी भारतीय अभियांत्रिकी आणि पॉलिटेक्निक महाविद्यालयांच्या प्रवेशाबद्दल मदत करण्यास तयार आहे. तुम्हाला काय जाणून घ्यायचे आहे?",
            }
    else:
        responses = {
            "en": "I’m Arambh, focused on Indian engineering and polytechnic college admissions. I can help with fees, cutoffs, placements, scholarships, branches, and admission requirements.",
            "hi": "मैं Arambh हूँ और भारतीय इंजीनियरिंग तथा पॉलिटेक्निक कॉलेजों के प्रवेश पर केंद्रित हूँ। मैं फीस, कटऑफ, प्लेसमेंट, छात्रवृत्ति, शाखाओं और प्रवेश की आवश्यकताओं में मदद कर सकता हूँ।",
            "mr": "मी Arambh आहे आणि भारतीय अभियांत्रिकी व पॉलिटेक्निक महाविद्यालयांच्या प्रवेशाबद्दल मदत करतो. शुल्क, कटऑफ, प्लेसमेंट, शिष्यवृत्ती, शाखा आणि प्रवेशाच्या अटींबद्दल विचारा.",
        }
    state["response"] = responses.get(language, responses["en"])
    state["sources"] = []
    state["confidence"] = 1.0
    state["source_mix"] = {"rag": 0, "web": 0}
    state["abstained"] = False
    state["formatted_response"] = {}
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 3: Conflict Detection
# ─────────────────────────────────────────────────────────────────────────────

async def conflict_detection_node(state: RAGState) -> RAGState:
    """Stage 3: Detect and resolve conflicts."""
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "verification",
            "action": "Checking for conflicting information...",
            "progress": 40
        })
    
    if not ENABLE_CONFLICT_DETECTION or not state.get("retrieved_docs"):
        state["conflict_result"] = {
            "has_conflicts": False,
            "conflicts": [],
            "unresolved_conflicts": [],
            "clean_docs": state.get("retrieved_docs", []),
        }
        state["filtered_docs"] = state.get("retrieved_docs", [])
        return state
    
    from app.agents.conflict_detector import detect_conflicts
    
    try:
        conflict_result = await detect_conflicts(
            docs=state["retrieved_docs"],
            requested_cycle=state.get("admission_cycle"),
        )
        state["conflict_result"] = conflict_result
        state["filtered_docs"] = conflict_result.get("clean_docs", state["retrieved_docs"])
    except Exception as e:
        logger.warning(f"Conflict detection failed: {e}")
        state["conflict_result"] = {
            "has_conflicts": False,
            "conflicts": [],
            "clean_docs": state.get("retrieved_docs", []),
        }
        state["filtered_docs"] = state.get("retrieved_docs", [])
    
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 4: Evidence Verification
# ─────────────────────────────────────────────────────────────────────────────

async def evidence_verification_node(state: RAGState) -> RAGState:
    """Stage 4: Verify evidence quality."""
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "verification",
            "action": "Verifying information accuracy...",
            "progress": 50
        })
    
    if not state.get("context"):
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
    
    # Generate preliminary answer
    if ENABLE_EVIDENCE_VERIFICATION:
        prelim_prompt = PRELIMINARY_ANSWER_PROMPT.format(
            context=state["context"],
            query=state["query"],
        )
        prelim_answer = await generate_response(prelim_prompt)
        state["preliminary_answer"] = prelim_answer
        
        try:
            from app.agents.evidence_verifier import (
                decompose_into_claims,
                verify_claims,
                compute_verification_summary,
            )
            
            claims = decompose_into_claims(prelim_answer)
            if claims:
                verification_results = await verify_claims(
                    claims=claims,
                    docs=state.get("filtered_docs", state.get("retrieved_docs", [])),
                )
                summary = compute_verification_summary(verification_results)
                state["verification_results"] = verification_results
                state["verification_summary"] = summary
            else:
                state["verification_summary"] = {
                    "total_claims": 0,
                    "supported": 0,
                    "contradicted": 0,
                    "unsupported": 0,
                    "support_ratio": 1.0,
                    "should_abstain": False,
                }
        except Exception as e:
            logger.warning(f"Verification failed: {e}")
            state["verification_summary"] = {
                "total_claims": 0,
                "supported": 0,
                "contradicted": 0,
                "unsupported": 0,
                "support_ratio": 1.0,
                "should_abstain": False,
            }
    else:
        state["verification_summary"] = {
            "total_claims": 0,
            "supported": 0,
            "contradicted": 0,
            "unsupported": 0,
            "support_ratio": 1.0,
            "should_abstain": False,
        }
    
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 5: College Comparison (Optional)
# ─────────────────────────────────────────────────────────────────────────────

async def comparison_node(state: RAGState) -> RAGState:
    """Generate comparison table if query requires it."""
    
    if not state.get("is_comparison_query"):
        state["comparison_table"] = None
        return state
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "analysis",
            "action": f"Comparing {', '.join(state['comparison_colleges'])}...",
            "progress": 55
        })
    
    try:
        comparison_result = await generate_college_comparison(
            colleges=state.get("comparison_colleges", []),
            criteria=state.get("comparison_criteria", []),
            admission_cycle=state.get("admission_cycle"),
            enable_rag=state.get("enable_rag", ENABLE_RAG_SEARCH),
            enable_web_search=(
                state.get("enable_web_search", True)
                and ENABLE_WEB_SEARCH
                and (
                    not state.get("enable_rag", ENABLE_RAG_SEARCH)
                    or should_search_web(state["query"])
                    or not state.get("retrieved_docs_rag")
                )
            ),
        )
        
        state["comparison_table"] = comparison_result.get("table_markdown")
        # TODO: Store insights for later injection
        
    except Exception as e:
        logger.warning(f"Comparison generation failed: {e}")
        state["comparison_table"] = None
    
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 6: Abstention Check
# ─────────────────────────────────────────────────────────────────────────────

async def abstention_check_node(state: RAGState) -> RAGState:
    """Pre-generation abstention check."""
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "generation",
            "action": "Deciding how to respond...",
            "progress": 60
        })
    
    from app.agents.abstention_handler import should_abstain, generate_abstention_response
    
    decision = should_abstain(
        retrieved_docs=state.get("retrieved_docs", []),
        verification_summary=state.get("verification_summary"),
        conflict_result=state.get("conflict_result"),
        citation_result=None,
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
# Stage 7: Evidence-Grounded Generation
# ─────────────────────────────────────────────────────────────────────────────

async def evidence_grounded_generation_node(state: RAGState) -> RAGState:
    """Generate final answer with citations."""
    
    if state.get("abstained"):
        return state
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "generation",
            "action": "Generating answer...",
            "progress": 70
        })
    
    if not state.get("context"):
        state["response"] = (
            "I don't have specific information about this in my knowledge base. "
            "Please check the official college website."
        )
        state["sources"] = []
        return state
    
    # Build enhanced conversation history
    enhanced_history = await build_enhanced_conversation_history(
        conversation_messages=state.get("conversation_history", []),
        current_query=state["query"],
        session_id=state.get("session_id"),
        max_turns=5,
    )
    
    # Build conflict summary
    conflict_result = state.get("conflict_result", {})
    if conflict_result.get("unresolved_conflicts"):
        conflict_summary = f"⚠️ {len(conflict_result['unresolved_conflicts'])} conflict(s) detected"
    else:
        conflict_summary = "No conflicts detected."
    
    # Generate response
    system = EVIDENCE_GROUNDED_SYSTEM_PROMPT.format(
        language=language_name(state.get("language", "en"))
    )
    prompt = EVIDENCE_GROUNDED_PROMPT.format(
        context=state["context"],
        admission_cycle=state.get("admission_cycle") or "not specified",
        conflict_summary=conflict_summary,
        history=enhanced_history,
        query=state["query"],
    )
    
    response = await generate_response(prompt, system=system)
    state["response"] = response
    
    # Collect sources
    seen = set()
    sources = []
    for doc in state.get("filtered_docs", []):
        key = doc.get("source_url") or doc.get("college_name") or ""
        if key and key not in seen:
            seen.add(key)
            sources.append({
                "college_name": doc.get("college_name"),
                "source_url": doc.get("source_url"),
                "doc_type": doc.get("doc_type"),
                "source_type": doc.get("source_type"),
                "admission_cycle": doc.get("admission_cycle"),
                "credibility_score": doc.get("credibility_score", 0.5),
                "temporal_status": doc.get("temporal_status"),
                "relevance": round(doc.get("rerank_score", doc.get("score", 0)), 3),
            })
    state["sources"] = sources[:5]
    
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Stage 8: Response Formatting
# ─────────────────────────────────────────────────────────────────────────────

async def response_formatting_node(state: RAGState) -> RAGState:
    """Format response with proper markdown."""
    
    if state.get("status_callback"):
        state["status_callback"]({
            "stage": "formatting",
            "action": "Formatting response...",
            "progress": 80
        })
    
    if not ENABLE_MARKDOWN_FORMATTING:
        state["formatted_response"] = {
            "markdown": state.get("response", ""),
            "html": "",
            "plain_text": state.get("response", ""),
            "has_tables": False,
            "has_code_blocks": False,
            "has_lists": False,
        }
        return state
    
    # Format response
    formatted = format_response_for_ui(state.get("response", ""))
    
    # Inject sources as footnotes
    if state.get("sources"):
        formatted["markdown"] = inject_sources_as_footnotes(
            formatted["markdown"],
            state["sources"]
        )
    
    # Prepend comparison table if applicable
    if state.get("comparison_table"):
        formatted["markdown"] = state["comparison_table"] + "\n\n---\n\n" + formatted["markdown"]
    
    state["formatted_response"] = formatted
    
    return state


# ─────────────────────────────────────────────────────────────────────────────
# Helper Functions
# ─────────────────────────────────────────────────────────────────────────────

def merge_documents(rag_docs: List[Dict], web_docs: List[Dict]) -> List[Dict]:
    """Merge and deduplicate RAG and web docs, preferring RAG."""
    merged = rag_docs.copy()
    seen_texts = {doc.get("text", "")[:100] for doc in rag_docs}
    
    for doc in web_docs:
        key = doc.get("text", "")[:100]
        if key not in seen_texts:
            merged.append(doc)
            seen_texts.add(key)
    
    # Sort by relevance/credibility
    merged.sort(
        key=lambda d: (
            d.get("rerank_score", d.get("score", 0.5)) * 
            d.get("credibility_score", 0.5)
        ),
        reverse=True
    )
    
    return merged[:10]


def extract_college_names_from_query(query: str) -> List[str]:
    """Extract college names from query."""
    colleges = []
    college_keywords = [
        "coep", "vjti", "rait", "daiict", "niit", "iit", "nit", "mit",
        "bits", "manipal", "srm", "vit", "christ", "nmit", "bvb",
    ]
    
    query_lower = query.lower()
    for keyword in college_keywords:
        if keyword in query_lower:
            colleges.append(keyword.upper())
    
    return list(set(colleges))  # Deduplicate


def extract_comparison_criteria_from_query(query: str) -> List[str]:
    """Extract comparison criteria from query."""
    criteria = []
    criteria_keywords = {
        "fee": "Fees",
        "placement": "Placements",
        "cutoff": "Cutoff",
        "hostel": "Hostel",
        "branch": "Branch",
        "ranking": "Ranking",
        "admission": "Admission",
    }
    
    query_lower = query.lower()
    for keyword, label in criteria_keywords.items():
        if keyword in query_lower:
            criteria.append(label)
    
    return list(set(criteria))  # Deduplicate


# ─────────────────────────────────────────────────────────────────────────────
# Graph Construction
# ─────────────────────────────────────────────────────────────────────────────

def build_enhanced_rag_graph() -> StateGraph:
    """Build the enhanced RAG pipeline with all new features."""
    graph = StateGraph(RAGState)
    
    # Register nodes
    graph.add_node("query_understanding", query_understanding_node)
    graph.add_node("direct_response", direct_response_node)
    graph.add_node("hybrid_retrieval", hybrid_retrieval_node)
    graph.add_node("conflict_detection", conflict_detection_node)
    graph.add_node("evidence_verification", evidence_verification_node)
    graph.add_node("comparison", comparison_node)
    graph.add_node("abstention_check", abstention_check_node)
    graph.add_node("evidence_grounded_generation", evidence_grounded_generation_node)
    graph.add_node("response_formatting", response_formatting_node)
    
    # Define edges
    graph.set_entry_point("query_understanding")
    graph.add_conditional_edges(
        "query_understanding",
        lambda state: "direct" if state.get("request_route") != "admissions" else "retrieve",
        {"direct": "direct_response", "retrieve": "hybrid_retrieval"},
    )
    graph.add_edge("direct_response", "response_formatting")
    graph.add_edge("hybrid_retrieval", "conflict_detection")
    graph.add_edge("conflict_detection", "evidence_verification")
    graph.add_edge("evidence_verification", "comparison")
    graph.add_edge("comparison", "abstention_check")
    graph.add_edge("abstention_check", "evidence_grounded_generation")
    graph.add_edge("evidence_grounded_generation", "response_formatting")
    graph.add_edge("response_formatting", END)
    
    return graph.compile()


# Singleton
_enhanced_rag_graph = None


def get_enhanced_rag_graph():
    global _enhanced_rag_graph
    if _enhanced_rag_graph is None:
        _enhanced_rag_graph = build_enhanced_rag_graph()
    return _enhanced_rag_graph


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

async def run_enhanced_rag_pipeline(
    query: str,
    session_id: str,
    user_id: str,
    language: str = "en",
    college_filter: Optional[str] = None,
    conversation_history: List[Dict] = [],
    enable_rag: bool = True,
    enable_web_search: bool = True,
    status_callback: Optional[Callable] = None,
) -> Dict[str, Any]:
    """
    Run enhanced RAG pipeline with all features.
    
    Parameters:
    - enable_rag: Use local knowledge base
    - enable_web_search: Use web search
    - At least one must be True
    - status_callback: Function to receive agent status updates
    """
    
    # Validation
    if not enable_rag and not enable_web_search:
        raise ValueError("At least one of enable_rag or enable_web_search must be True")
    
    graph = get_enhanced_rag_graph()
    
    initial_state: RAGState = {
        "query": query,
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "college_filter": college_filter,
        "conversation_history": conversation_history,
        "enable_rag": enable_rag,
        "enable_web_search": enable_web_search,
        "status_callback": status_callback,
        "query_analysis": {},
        "request_route": "",
        "admission_cycle": None,
        "is_comparison_query": False,
        "comparison_colleges": [],
        "comparison_criteria": [],
        "retrieved_docs_rag": [],
        "retrieved_docs_web": [],
        "retrieved_docs": [],
        "context": "",
        "confidence": 0.0,
        "source_mix": {},
        "web_search_status": "not_needed",
        "conflict_result": {},
        "filtered_docs": [],
        "preliminary_answer": "",
        "verification_results": [],
        "verification_summary": {},
        "comparison_table": None,
        "response": "",
        "formatted_response": {},
        "citation_result": {},
        "abstention_decision": {},
        "abstained": False,
        "sources": [],
        "agent_status": None,
        "error": None,
    }
    
    result = await graph.ainvoke(initial_state)
    
    # Format output
    formatted_resp = result.get("formatted_response", {})
    
    return {
        "response": formatted_resp.get("markdown", result.get("response", "")),
        "response_html": formatted_resp.get("html", ""),
        "plain_text": formatted_resp.get("plain_text", ""),
        "sources": result.get("sources", []),
        "confidence": result.get("confidence", 0.0),
        "intent": result.get("query_analysis", {}).get("intent", "general"),
        "route": result.get("request_route", "admissions"),
        "language": result.get("language", "en"),
        "admission_cycle": result.get("admission_cycle"),
        "abstained": result.get("abstained", False),
        "abstention_reason": result.get("abstention_decision", {}).get("reason"),
        "verification_summary": result.get("verification_summary", {}),
        "conflict_summary": {
            "has_conflicts": result.get("conflict_result", {}).get("has_conflicts", False),
            "total_conflicts": len(result.get("conflict_result", {}).get("conflicts", [])),
        },
        "source_mix": result.get("source_mix", {}),
        "used_web_search": result.get("source_mix", {}).get("web", 0) > 0,
        "web_search_status": result.get("web_search_status", "not_needed"),
        "is_comparison": result.get("is_comparison_query", False),
        "has_tables": formatted_resp.get("has_tables", False),
        "has_code_blocks": formatted_resp.get("has_code_blocks", False),
    }
