"""Tests for prompt routing and retrieval tool selection."""
import pytest
from unittest.mock import AsyncMock, patch
from fastapi import HTTPException

from app.agents.query_router import classify_query, should_search_web
from app.api import require_internal_admin


def test_greeting_is_routed_without_admissions_tools():
    assert classify_query("Hi") == "small_talk"
    assert classify_query("Hello Arambh!") == "small_talk"
    assert classify_query("Thanks!") == "small_talk"
    assert classify_query("What is your name?") == "identity"


def test_unrelated_prompt_is_out_of_scope():
    assert classify_query("Explain quantum mechanics") == "out_of_scope"


def test_admissions_follow_up_uses_conversation_context():
    history = [{"role": "user", "content": "What are COEP fees?"}]
    assert classify_query("What about placements?", history) == "admissions"


def test_web_search_is_selected_for_current_or_volatile_admission_facts():
    assert should_search_web("What are the latest COEP fees?")
    assert should_search_web("Search the web for current VJTI cutoffs")
    assert should_search_web("What are COEP fees?")
    assert should_search_web("What is the current MHT CET seat matrix?")
    assert should_search_web("Maharashtra engineering admissions 2027")
    assert should_search_web("Tell me about VIT college Pune")
    assert not should_search_web("Hi")
    assert not should_search_web("What is COEP known for?")


def test_internal_index_routes_reject_untrusted_services(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "internal-test-key")
    require_internal_admin("internal-test-key")
    with pytest.raises(HTTPException) as error:
        require_internal_admin("untrusted-key")
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_greeting_skips_query_analysis_and_retrieval():
    with patch(
        "app.agents.rag_agent_enhanced.analyze_query",
        new_callable=AsyncMock,
    ) as analyze, patch(
        "app.agents.rag_agent_enhanced.retrieve",
        new_callable=AsyncMock,
    ) as retrieve, patch(
        "app.agents.rag_agent_enhanced.tavily_web_search",
        new_callable=AsyncMock,
    ) as web_search:
        from app.agents.rag_agent_enhanced import run_enhanced_rag_pipeline

        result = await run_enhanced_rag_pipeline(
            query="Hi",
            session_id="test-session",
            user_id="test-user",
        )

    assert result["route"] == "small_talk"
    assert result["sources"] == []
    assert "Hi!" in result["response"]
    analyze.assert_not_awaited()
    retrieve.assert_not_awaited()
    web_search.assert_not_awaited()


@pytest.mark.asyncio
async def test_existing_local_results_skip_web_search_unless_requested():
    from app.agents.rag_agent_enhanced import hybrid_retrieval_node

    local_doc = {"text": "COEP annual tuition fee is ₹90,000.", "score": 0.8}
    state = {
        "query": "What is COEP known for?",
        "query_analysis": {"cleaned_query": "What is COEP known for?", "entities": {}},
        "admission_cycle": None,
        "college_filter": None,
        "enable_rag": True,
        "enable_web_search": True,
        "status_callback": None,
    }

    with patch(
        "app.agents.rag_agent_enhanced.retrieve",
        new_callable=AsyncMock,
        return_value=[local_doc],
    ), patch(
        "app.agents.rag_agent_enhanced.tavily_web_search",
        new_callable=AsyncMock,
    ) as web_search:
        await hybrid_retrieval_node(state)

    web_search.assert_not_awaited()
    assert state["source_mix"] == {"rag": 1, "web": 0}


@pytest.mark.asyncio
async def test_freshness_request_uses_web_with_local_results():
    from app.agents.rag_agent_enhanced import hybrid_retrieval_node

    state = {
        "query": "What are the latest COEP fees?",
        "query_analysis": {"cleaned_query": "What are the latest COEP fees?", "entities": {}},
        "admission_cycle": None,
        "college_filter": None,
        "enable_rag": True,
        "enable_web_search": True,
        "status_callback": None,
    }

    with patch(
        "app.agents.rag_agent_enhanced.tavily_search_configured",
        return_value=True,
    ), patch(
        "app.agents.rag_agent_enhanced.retrieve",
        new_callable=AsyncMock,
        return_value=[{"text": "Local fee data.", "score": 0.8}],
    ), patch(
        "app.agents.rag_agent_enhanced.tavily_web_search",
        new_callable=AsyncMock,
        return_value=[],
    ) as web_search:
        await hybrid_retrieval_node(state)

    web_search.assert_awaited_once()


@pytest.mark.asyncio
async def test_web_search_reports_missing_tavily_configuration():
    from app.agents.rag_agent_enhanced import hybrid_retrieval_node

    state = {
        "query": "What are the latest COEP fees?",
        "query_analysis": {"cleaned_query": "What are the latest COEP fees?", "entities": {}},
        "admission_cycle": None,
        "college_filter": None,
        "enable_rag": False,
        "enable_web_search": True,
        "status_callback": None,
    }

    with patch(
        "app.agents.rag_agent_enhanced.tavily_search_configured",
        return_value=False,
    ), patch(
        "app.agents.rag_agent_enhanced.tavily_web_search",
        new_callable=AsyncMock,
    ) as web_search:
        await hybrid_retrieval_node(state)

    assert state["web_search_status"] == "unavailable"
    web_search.assert_not_awaited()


@pytest.mark.asyncio
async def test_comparison_only_uses_web_when_routing_selected_it():
    from app.agents.rag_agent_enhanced import comparison_node

    state = {
        "query": "Compare COEP and VJTI history",
        "is_comparison_query": True,
        "comparison_colleges": ["COEP", "VJTI"],
        "comparison_criteria": ["Fees"],
        "admission_cycle": None,
        "enable_rag": True,
        "enable_web_search": True,
        "retrieved_docs_rag": [{"text": "Local college data"}],
        "status_callback": None,
    }

    with patch(
        "app.agents.rag_agent_enhanced.generate_college_comparison",
        new_callable=AsyncMock,
        return_value={"table_markdown": ""},
    ) as compare:
        await comparison_node(state)

    assert compare.await_args.kwargs["enable_web_search"] is False


@pytest.mark.asyncio
async def test_selected_reply_language_overrides_detected_input_language():
    from app.agents.rag_agent_enhanced import query_understanding_node

    state = {
        "query": "What are COEP fees?",
        "language": "hi",
        "conversation_history": [],
        "status_callback": None,
    }
    analysis = {
        "language": "en",
        "intent": "fees",
        "entities": {"college_name": "COEP"},
    }

    with patch(
        "app.agents.rag_agent_enhanced.analyze_query",
        new_callable=AsyncMock,
        return_value=analysis,
    ):
        await query_understanding_node(state)

    assert state["language"] == "hi"


@pytest.mark.asyncio
async def test_query_translation_to_english_is_not_skipped():
    from app.agents.translation_agent import translate_text

    with patch(
        "app.agents.translation_agent.generate_response",
        new_callable=AsyncMock,
        return_value="fees",
    ) as generate:
        result = await translate_text("फीस", "en", source_language="hi")

    assert result == "fees"
    generate.assert_awaited_once()
