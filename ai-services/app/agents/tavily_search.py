"""
Tavily AI-powered web search.
Fast, reliable alternative to DuckDuckGo scraping.
"""
import logging
import os
from typing import List, Dict, Any
import httpx
from datetime import datetime

logger = logging.getLogger(__name__)

TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")
TAVILY_API_URL = "https://api.tavily.com/search"


def tavily_search_configured() -> bool:
    return bool(TAVILY_API_KEY)


# Domain authority for credibility scoring
DOMAIN_AUTHORITY = {
    "aicte-india.org": 1.0,
    "mhrd.gov.in": 1.0,
    "nta.ac.in": 1.0,
    "careers360.com": 0.85,
    "collegedekho.com": 0.85,
    "shiksha.com": 0.80,
    ".edu": 0.90,
    ".gov": 1.0,
}


async def tavily_web_search(
    query: str,
    max_results: int = 5,
    enable_web_search: bool = True,
) -> List[Dict[str, Any]]:
    """
    Tavily-powered web search with credibility scoring.
    
    Args:
        query: Search query
        max_results: Maximum results to return
        enable_web_search: Enable/disable web search
    
    Returns:
        List of search results with metadata and credibility scores
    """
    if not enable_web_search:
        return []
    
    if not tavily_search_configured():
        return []
    
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                TAVILY_API_URL,
                json={
                    "api_key": TAVILY_API_KEY,
                    "query": query,
                    "search_depth": "basic",  # "basic" or "advanced"
                    "include_answer": False,
                    "include_domains": [],
                    "exclude_domains": [],
                    "max_results": max_results,
                },
            )
            response.raise_for_status()
            data = response.json()
            
            results = data.get("results", [])
            if not results:
                logger.warning(f"Tavily search returned no results for: {query}")
                return []
            
            # Transform to our format and score
            formatted_results = []
            for result in results:
                url = result.get("url", "")
                title = result.get("title", "")
                content = result.get("content", "")
                score = result.get("score", 0.5)  # Tavily's relevance score
                published_date = result.get("published_date")
                
                # Extract domain
                from urllib.parse import urlparse
                domain = urlparse(url).netloc.lower()
                
                # Compute credibility score
                credibility_score = compute_credibility(domain, url, score)
                freshness_score = compute_freshness(published_date)
                
                formatted_results.append({
                    "text": f"{title}\n{content}",
                    "score": score,
                    "college_id": None,
                    "college_name": None,
                    "doc_type": "web_search",
                    "source_url": url,
                    "source_file": None,
                    "metadata": {
                        "title": title,
                        "snippet": content,
                    },
                    "admission_cycle": None,
                    "effective_date": None,
                    "expiry_date": None,
                    "published_date": published_date,
                    "source_type": "webpage",
                    "verification_status": "unverified",
                    "temporal_status": "undated" if not published_date else "current",
                    "temporal_score": freshness_score,
                    "source_authority": credibility_score,
                    "credibility_score": credibility_score,
                    "freshness_score": freshness_score,
                    "authority_level": get_authority_level(credibility_score),
                    "ssl_verified": url.startswith("https://"),
                    "from_web_search": True,
                    "domain": domain,
                })
            
            # Sort by credibility
            formatted_results.sort(key=lambda x: x["credibility_score"], reverse=True)
            
            logger.info(
                f"Tavily search found {len(formatted_results)} results. "
                f"Top scores: {[r['credibility_score'] for r in formatted_results[:3]]}"
            )
            return formatted_results
            
    except httpx.HTTPStatusError as e:
        logger.error("Tavily API returned HTTP %s", e.response.status_code)
        raise RuntimeError(f"Tavily search failed with HTTP {e.response.status_code}") from e
    except Exception as e:
        logger.error("Tavily search request failed: %s", e)
        raise RuntimeError("Tavily search request failed") from e


def compute_credibility(domain: str, url: str, relevance_score: float) -> float:
    """
    Compute credibility score (0-1) based on:
    - Domain authority
    - HTTPS verification
    - Tavily's relevance score
    """
    base_score = 0.5
    
    # Domain authority
    for pattern, authority in DOMAIN_AUTHORITY.items():
        if pattern in domain:
            base_score = authority * 0.7  # 70% weight
            break
    
    # HTTPS bonus
    if url.startswith("https://"):
        base_score += 0.1
    
    # Factor in Tavily's relevance score
    final_score = base_score * 0.8 + relevance_score * 0.2
    
    return min(1.0, round(final_score, 3))


def compute_freshness(published_date: str) -> float:
    """
    Compute freshness score (0-1) based on publication date.
    
    Returns:
        1.0 for today
        0.9 for < 7 days
        0.7 for < 30 days
        0.4 for < 1 year
        0.1 for > 1 year
        0.5 for unknown
    """
    if not published_date:
        return 0.5
    
    try:
        # Try parsing ISO format: "2026-11-28" or "2026-11-28T10:30:00Z"
        if 'T' in published_date:
            date_obj = datetime.fromisoformat(published_date.replace('Z', '+00:00'))
        else:
            date_obj = datetime.strptime(published_date, '%Y-%m-%d')
        
        days_old = (datetime.now() - date_obj.replace(tzinfo=None)).days
        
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
        logger.debug(f"Failed to parse date '{published_date}': {e}")
        return 0.5


def get_authority_level(score: float) -> str:
    """Convert credibility score to authority level."""
    if score >= 0.95:
        return "official"
    elif score >= 0.7:
        return "secondary"
    else:
        return "tertiary"
