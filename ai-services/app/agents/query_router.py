"""Lightweight routing for greetings, admissions questions, and out-of-scope prompts."""
import re
from typing import Dict, List, Optional


_GREETING_PATTERN = re.compile(
    r"^(?:(?:hi|hello|hey|hiya|howdy|hi there|hello there|hey there|hi arambh|"
    r"hello arambh|good morning|good afternoon|good evening|how are you|"
    r"thanks|thank you|thx|bye|goodbye|see you|ok|okay|sure)[!.,\s]*)+$",
    re.IGNORECASE,
)
_IDENTITY_PATTERN = re.compile(
    r"^(?:who are you|what is your name|what can you do)[?!.\s]*$",
    re.IGNORECASE,
)
_ADMISSIONS_PATTERN = re.compile(
    r"\b(college|colleges|university|universities|admission|admissions|"
    r"engineering|polytechnic|course|courses|branch|branches|fees?|tuition|"
    r"placement|placements|cut[\s-]?off|scholarships?|hostel|ranking|rankings|"
    r"seat|seats|eligibility|entrance|exam|counselling|counseling|"
    r"mht[\s-]?cet|jee|neet|cap round|josaa|aicte|coep|vjti|rait|daiict|"
    r"iit|nit|bits|vit|srm|manipal)\b",
    re.IGNORECASE,
)
_ADMISSIONS_HINDI_PATTERN = re.compile(
    r"कॉलेज|महाविद्यालय|विश्वविद्यालय|प्रवेश|एडमिशन|फीस|शुल्क|कट.?ऑफ|"
    r"छात्रवृत्ति|हॉस्टल|शाखा|सीट|प्लेसमेंट|अभियांत्रिकी|पॉलिटेक्निक"
)
_FRESHNESS_PATTERN = re.compile(
    r"\b(latest|current|currently|today|updated|up[\s-]?to[\s-]?date|"
    r"this year|recent|now|online|on the web|search (?:the )?web|"
    r"look up online|find online|browse|google|नवीनतम|सध्या|आज|"
    r"वर्तमान|ताज़ा|ताजा|या वर्षी)\b",
    re.IGNORECASE,
)
_VOLATILE_ADMISSIONS_PATTERN = re.compile(
    r"\b(cut[\s-]?offs?|fees?|tuition|placements?|salary|salaries|"
    r"packages?|scholarships?|admission schedule|application deadline|"
    r"counselling schedule|counseling schedule|seat matrix|merit list|"
    r"vacancies|rankings?)\b|फीस|शुल्क|कट.?ऑफ|प्लेसमेंट|छात्रवृत्ति|"
    r"काउंसलिंग|गुणवत्ता यादी",
    re.IGNORECASE,
)
_COLLEGE_PROFILE_PATTERN = re.compile(
    r"\b(tell me about|information about|details about|overview(?: of)?|"
    r"known for|located|location|campus|address)\b",
    re.IGNORECASE,
)
_FOLLOW_UP_PATTERN = re.compile(
    r"^(?:and|also|what about|how about|tell me more|more about|"
    r"what else|which one|that|it|those|these)\b",
    re.IGNORECASE,
)


def classify_query(query: str, conversation_history: Optional[List[Dict]] = None) -> str:
    """Classify without an LLM so greetings and unrelated prompts avoid tools."""
    normalized = " ".join(query.strip().split())
    if not normalized or _GREETING_PATTERN.fullmatch(normalized):
        return "small_talk"
    if _IDENTITY_PATTERN.fullmatch(normalized):
        return "identity"

    if _ADMISSIONS_PATTERN.search(normalized) or _ADMISSIONS_HINDI_PATTERN.search(normalized):
        return "admissions"

    is_contextual_follow_up = _FOLLOW_UP_PATTERN.search(normalized) or normalized.lower().rstrip("?!.,") in {
        "why",
        "why is that",
        "how so",
        "and",
        "also",
    }
    if is_contextual_follow_up and _history_is_admissions_related(conversation_history or []):
        return "admissions"

    return "out_of_scope"


def should_search_web(query: str) -> bool:
    """Search for explicit web/freshness requests and time-sensitive admission facts."""
    return bool(
        _FRESHNESS_PATTERN.search(query)
        or _VOLATILE_ADMISSIONS_PATTERN.search(query)
        or _COLLEGE_PROFILE_PATTERN.search(query)
        or (
            _ADMISSIONS_PATTERN.search(query)
            and re.search(r"\b(?:19|20)\d{2}\b", query)
        )
    )


def _history_is_admissions_related(history: List[Dict]) -> bool:
    for message in reversed(history[-6:]):
        content = message.get("content", "")
        if isinstance(content, str) and (
            _ADMISSIONS_PATTERN.search(content) or _ADMISSIONS_HINDI_PATTERN.search(content)
        ):
            return True
    return False
