"""
Enhanced Web Search with Credibility Scoring.

Integrates multiple web sources with authority-based ranking.
Provides transparency on source quality and freshness.
"""
import logging
import asyncio
import re
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import httpx
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

# Domain authority heuristics (can be extended with real API calls)
DOMAIN_AUTHORITY_HEURISTICS = {
    # Official sources
    "aicte-india.org": 1.0,
    "mhrd.gov.in": 1.0,
    "nta.ac.in": 1.0,
    "careers360.com": 0.85,
    "collegedekho.com": 0.85,
    "shiksha.com": 0.80,
    "news18.com": 0.70,
    "theprint.in": 0.70,
    "reddit.com": 0.40,
    "quora.com": 0.35,
}

OFFICIAL_KEYWORDS = {
    "official": 1.0,
    "government": 0.95,
    "ministry": 0.95,
    "announcement": 0.90,
    "notice": 0.90,
    "admission": 0.85,
    "placement": 0.80,
}


async def enhanced_web_search(
    query: str,
    max_results: int = 5,
    enable_web_search: bool = True,
) -> List[Dict[str, Any]]:
    """
    Enhanced web search with credibility scoring.
    
    Returns docs with credibility_score, authority_level, freshness_score.
    """
    if not enable_web_search:
        return []
    
    results = await _ddg_search_enhanced(query, max_results)
    
    if not results:
        logger.warning(f"Web search returned no results for: {query}")
        return []
    
    # Score each result
    scored_results = [score_source_credibility(result) for result in results]
    
    # Sort by credibility
    scored_results.sort(key=lambda x: x.get("credibility_score", 0), reverse=True)
    
    logger.info(f"Web search found {len(scored_results)} results with scores: {[r.get('credibility_score') for r in scored_results[:3]]}")
    return scored_results


async def _ddg_search_enhanced(query: str, max_results: int) -> List[Dict[str, Any]]:
    """Enhanced DuckDuckGo search with result extraction."""
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; ArambhBot/1.0; educational research)"
    }
    params = {"q": query, "kl": "in-en", "kp": "-1"}

    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(
                "https://html.duckduckgo.com/html/",
                params=params,
                headers=headers,
            )
            resp.raise_for_status()
            html = resp.text
            return _parse_ddg_html_enhanced(html, max_results)
    except Exception as e:
        logger.warning(f"DuckDuckGo request failed: {e}")
        return []


def _parse_ddg_html_enhanced(html: str, max_results: int) -> List[Dict[str, Any]]:
    """Parse DuckDuckGo results with enhanced metadata."""
    results = []
    
    # Extract result blocks
    blocks = re.findall(
        r'class="result__a"[^>]*href="([^"]+)"[^>]*>([^<]+)</a>.*?'
        r'class="result__snippet"[^>]*>(.*?)</a>',
        html, re.DOTALL
    )
    
    for url, title, snippet in blocks[:max_results]:
        # Clean snippet
        snippet = re.sub(r'<[^>]+>', '', snippet)
        snippet = snippet.replace('&amp;', '&').replace('&#x27;', "'") \
                         .replace('&quot;', '"').replace('&lt;', '<') \
                         .replace('&gt;', '>').strip()
        title = title.strip()
        url = url.strip()
        
        if not url.startswith("http"):
            continue
        
        # Extract publish date if available (heuristic: look for dates in snippet)
        publish_date = extract_publish_date(snippet, title)
        freshness_score = compute_freshness_score(publish_date)
        
        results.append({
            "text": f"{title}\n{snippet}",
            "score": 0.6,
            "college_id": None,
            "college_name": None,
            "doc_type": "web_search",
            "source_url": url,
            "source_file": None,
            "metadata": {"title": title, "snippet": snippet},
            "admission_cycle": None,
            "effective_date": None,
            "expiry_date": None,
            "published_date": publish_date,
            "source_type": "webpage",
            "verification_status": "unverified",
            "temporal_status": "undated",
            "temporal_score": 0.5,
            "source_authority": 0.5,  # Will be updated by credibility scorer
            "from_web_search": True,
            "domain": urlparse(url).netloc,
        })
    
    return results


def score_source_credibility(source: Dict) -> Dict:
    """
    Score source credibility (0-1) based on:
    - Domain authority heuristics
    - SSL/HTTPS verification
    - Publish date freshness
    - Content keywords
    """
    credibility_score = 0.5  # Base score
    authority_level = "secondary"
    
    domain = source.get("domain", "").lower()
    url = source.get("source_url", "").lower()
    text = source.get("text", "").lower()
    title = source.get("metadata", {}).get("title", "").lower()
    
    # 1. Domain authority heuristics
    for domain_pattern, authority_score in DOMAIN_AUTHORITY_HEURISTICS.items():
        if domain_pattern in domain:
            credibility_score = authority_score * 0.6  # Weight 60%
            authority_level = "official" if authority_score >= 0.95 else "secondary"
            break
    
    # 2. HTTPS/SSL verification
    if url.startswith("https://"):
        credibility_score += 0.1  # +10% for HTTPS
    
    # 3. Content keywords
    keyword_boost = 0
    for keyword, keyword_score in OFFICIAL_KEYWORDS.items():
        if keyword in title or keyword in text[:500]:  # Check first 500 chars
            keyword_boost = max(keyword_boost, keyword_score * 0.2)
    credibility_score = min(1.0, credibility_score + keyword_boost)
    
    # 4. Freshness score
    freshness = source.get("freshness_score", 0.5)
    credibility_score = credibility_score * 0.9 + freshness * 0.1  # Weight: 90% quality, 10% freshness
    
    source["credibility_score"] = round(credibility_score, 3)
    source["authority_level"] = authority_level
    source["ssl_verified"] = url.startswith("https://")
    
    return source


def extract_publish_date(snippet: str, title: str) -> Optional[str]:
    """Extract publish date from snippet or title using regex."""
    text = f"{title} {snippet}"
    
    # Patterns: "2026-11-28", "Nov 28, 2026", "28 November 2026", etc.
    date_patterns = [
        r'\d{4}-\d{2}-\d{2}',  # YYYY-MM-DD
        r'\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}',  # DD Mon YYYY
        r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2},?\s+\d{4}',  # Mon DD, YYYY
    ]
    
    for pattern in date_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    
    return None


def compute_freshness_score(publish_date: Optional[str]) -> float:
    """
    Compute freshness score (0-1).
    
    Scores:
    - Published today: 1.0
    - Published < 7 days: 0.9
    - Published < 30 days: 0.7
    - Published < 1 year: 0.4
    - Published > 1 year: 0.1
    - Unknown date: 0.5
    """
    if not publish_date:
        return 0.5
    
    try:
        # Try to parse date (simple parsing)
        date_obj = None
        
        if re.match(r'\d{4}-\d{2}-\d{2}', publish_date):
            date_obj = datetime.strptime(publish_date, '%Y-%m-%d')
        elif re.match(r'\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)', publish_date, re.IGNORECASE):
            # Try parsing "DD Mon YYYY"
            try:
                date_obj = datetime.strptime(publish_date, '%d %B %Y')
            except:
                try:
                    date_obj = datetime.strptime(publish_date, '%d %b %Y')
                except:
                    return 0.5
        
        if date_obj:
            days_old = (datetime.now() - date_obj).days
            if days_old == 0:
                return 1.0
            elif days_old < 7:
                return 0.9
            elif days_old < 30:
                return 0.7
            elif days_old < 365:
                return 0.4
            else:
                return 0.1
    except Exception as e:
        logger.debug(f"Failed to parse date '{publish_date}': {e}")
    
    return 0.5


async def fetch_page_content_enhanced(url: str, max_chars: int = 2000) -> str:
    """Fetch and extract plain text from a URL with error handling."""
    try:
        import trafilatura
        async with httpx.AsyncClient(timeout=15.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "ArambhBot/1.0"})
            text = trafilatura.extract(resp.text, include_tables=True) or ""
            return text[:max_chars]
    except Exception as e:
        logger.warning(f"Page fetch failed for {url}: {e}")
        return ""
