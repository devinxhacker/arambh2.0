"""Query Understanding Agent — intent detection, entity extraction.

Stage 1 enhancement: now extracts admission_cycle, is_ambiguous, and missing_info
to support temporal-aware retrieval and abstention logic.

Translation: non-English queries are normalized to English before the LLM
analysis, ensuring better entity extraction and retrieval for Hindi/Marathi users.
"""
import json, logging, re
from typing import Dict, Any
from app.agents.llm_provider import generate_response
from app.prompts.templates import QUERY_UNDERSTANDING_PROMPT

logger = logging.getLogger(__name__)

DEFAULT_ANALYSIS = {
    "intent": "general",
    "entities": {
        "college_name": None,
        "branch": None,
        "year": None,
        "admission_cycle": None,
        "category": None,
        "location": None,
    },
    "requires_comparison": False,
    "language": "en",
    "cleaned_query": "",
    "is_ambiguous": False,
    "missing_info": "",
}


async def analyze_query(query: str) -> Dict[str, Any]:
    """Detect intent and extract entities from user query.

    Stage 1: Also extracts admission_cycle (e.g. "2027") and flags ambiguous
    queries where college name or cycle are missing for intent-specific queries.

    Translation: non-English queries are normalized to English for more
    reliable entity extraction (college names, branch codes, etc.).
    """
    detected_lang = detect_language(query)

    # Normalize non-English queries to English before LLM analysis
    analysis_query = query
    if detected_lang != "en":
        try:
            from app.agents.translation_agent import normalize_to_english
            analysis_query = await normalize_to_english(query, detected_lang)
            logger.info(f"Query normalized from {detected_lang} to English: '{analysis_query}'")
        except Exception as e:
            logger.warning(f"Query normalization failed: {e}")

    prompt = QUERY_UNDERSTANDING_PROMPT.format(query=analysis_query)
    try:
        response = await generate_response(prompt)
        # Extract JSON from response
        json_match = re.search(r'\{.*\}', response, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            result["cleaned_query"] = result.get("cleaned_query") or analysis_query
            # Preserve the originally detected language (user's language for response)
            result["language"] = detected_lang
            # Ensure entities dict has all expected keys
            entities = result.setdefault("entities", {})
            entities.setdefault("admission_cycle", None)
            entities.setdefault("college_name", None)
            entities.setdefault("branch", None)
            entities.setdefault("year", None)
            entities.setdefault("category", None)
            entities.setdefault("location", None)
            return result
    except Exception as e:
        logger.warning(f"Query analysis failed: {e}")

    result = DEFAULT_ANALYSIS.copy()
    result["entities"] = DEFAULT_ANALYSIS["entities"].copy()
    result["cleaned_query"] = analysis_query
    result["language"] = detected_lang
    return result


def detect_language(text: str) -> str:
    """Simple language detection based on Unicode ranges."""
    devanagari = sum(1 for c in text if '\u0900' <= c <= '\u097F')
    if devanagari > len(text) * 0.2:
        # Could be Hindi or Marathi — check for Marathi-specific words
        marathi_words = ["आहे", "मला", "कुठे", "महाराष्ट्र", "कसे"]
        if any(w in text for w in marathi_words):
            return "mr"
        return "hi"
    return "en"
