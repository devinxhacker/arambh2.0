"""
Consensus Validator Agent.

Validates multi-source data consistency and agreement.
Provides transparency on data confidence across sources.
"""
import logging
from typing import List, Dict, Any, Optional
from collections import Counter
import re

logger = logging.getLogger(__name__)


async def compute_data_consensus(
    docs: List[Dict],
    claim: str,
) -> Dict[str, Any]:
    """
    Compute consensus for a factual claim across multiple documents.
    
    Returns:
    {
        "consensus_score": 0.0-1.0,  # Agreement rate
        "majority_value": str,       # Most common extracted value
        "total_sources": int,
        "agreeing_sources": int,
        "conflicting_sources": int,
        "confidence": "high|medium|low",
        "values": {
            "value1": {"count": 2, "sources": [...]},
            "value2": {"count": 1, "sources": [...]}
        }
    }
    """
    
    if not docs or not claim:
        return {
            "consensus_score": 0.0,
            "majority_value": None,
            "total_sources": 0,
            "agreeing_sources": 0,
            "conflicting_sources": 0,
            "confidence": "low",
            "values": {}
        }
    
    # Extract values from each doc
    extracted_values = []
    for doc in docs:
        value = extract_value_for_claim(doc.get("text", ""), claim)
        if value:
            extracted_values.append({
                "value": normalize_value(value),
                "source": doc.get("college_name") or doc.get("source_url", "Unknown"),
                "source_type": doc.get("source_type", "unknown"),
                "credibility": doc.get("credibility_score", 0.5),
            })
    
    if not extracted_values:
        return {
            "consensus_score": 0.0,
            "majority_value": None,
            "total_sources": len(docs),
            "agreeing_sources": 0,
            "conflicting_sources": 0,
            "confidence": "low",
            "values": {}
        }
    
    # Group by normalized value
    value_groups = {}
    for item in extracted_values:
        val = item["value"]
        if val not in value_groups:
            value_groups[val] = []
        value_groups[val].append(item)
    
    # Calculate consensus
    total = len(extracted_values)
    max_agreement = max(len(v) for v in value_groups.values())
    consensus_score = max_agreement / total if total > 0 else 0.0
    
    # Determine confidence level
    if consensus_score >= 0.8:
        confidence = "high"
    elif consensus_score >= 0.5:
        confidence = "medium"
    else:
        confidence = "low"
    
    # Format value breakdown
    values_dict = {}
    for val, items in value_groups.items():
        values_dict[val] = {
            "count": len(items),
            "sources": [item["source"] for item in items],
            "avg_credibility": sum(item["credibility"] for item in items) / len(items),
        }
    
    # Find majority value (highest agreement, highest avg credibility)
    majority_value = max(
        values_dict.items(),
        key=lambda x: (x[1]["count"], x[1]["avg_credibility"]),
        default=(None, {})
    )[0]
    
    return {
        "consensus_score": round(consensus_score, 3),
        "majority_value": majority_value,
        "total_sources": len(docs),
        "agreeing_sources": len(value_groups.get(majority_value, [])) if majority_value else 0,
        "conflicting_sources": total - len(value_groups.get(majority_value, [])) if majority_value else total,
        "confidence": confidence,
        "values": values_dict,
    }


def extract_value_for_claim(text: str, claim: str) -> Optional[str]:
    """
    Extract value for a claim from document text.
    
    Examples:
    - Claim: "COEP CSE fees"
    - Extracted value: "₹1.2 lakh", "₹120000", "1.2L"
    
    Strategy: NER-like extraction based on claim type keywords
    """
    
    if not text:
        return None
    
    claim_lower = claim.lower()
    
    # Determine claim type
    if any(w in claim_lower for w in ["fee", "cost", "tuition", "expense"]):
        return extract_fee(text)
    
    elif any(w in claim_lower for w in ["placement", "job", "salary"]):
        return extract_placement(text)
    
    elif any(w in claim_lower for w in ["cutoff", "rank", "score", "merit"]):
        return extract_cutoff(text)
    
    elif any(w in claim_lower for w in ["hostel", "accommodation", "facility"]):
        return extract_facility(text)
    
    elif any(w in claim_lower for w in ["branch", "program", "course"]):
        return extract_branch(text)
    
    # Fallback: return first sentence if claim not specific
    sentences = text.split('.')
    if sentences:
        return sentences[0][:100]
    
    return None


def extract_fee(text: str) -> Optional[str]:
    """Extract fee/cost information."""
    
    # Patterns: ₹1.2 lakh, Rs 1,20,000, $5000, 1.2L, 1.2 lakhs
    fee_patterns = [
        r'₹\s*[\d,\.]+\s*(?:lakh|lac|lakhs|k)?',
        r'Rs\.?\s*[\d,\.]+(?:\s*(?:lakh|lac|lakhs|k))?',
        r'\$?\d+(?:,\d{3})*(?:\.\d{2})?',
        r'\d+(?:\.\d+)?\s*(?:lakh|lac|lakhs)',
    ]
    
    for pattern in fee_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    
    return None


def extract_placement(text: str) -> Optional[str]:
    """Extract placement/salary statistics."""
    
    # Patterns: 95% placed, avg salary ₹5L, 100% placement
    placement_patterns = [
        r'\d+%\s*(?:placement|placed|placements)',
        r'(?:average|avg|median)\s+salary\s*[₹$]?\s*[\d,\.]+',
        r'salary\s*[₹$]?\s*[\d,\.]+(?:\s*(?:lakh|lac|lakhs|k))?',
    ]
    
    for pattern in placement_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    
    return None


def extract_cutoff(text: str) -> Optional[str]:
    """Extract cutoff/rank information."""
    
    # Patterns: Rank 500, Cutoff 95%, Score 95/100
    cutoff_patterns = [
        r'(?:cutoff|cut-off|score)\s*[:|=]?\s*[\d,\.]+(?:%)?',
        r'rank\s*(?:around|approximately|~)?\s*[\d,]+',
        r'marks\s*(?:around|approximately)?\s*[\d,\.]+',
    ]
    
    for pattern in cutoff_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)
    
    return None


def extract_facility(text: str) -> Optional[str]:
    """Extract facility/accommodation information."""
    
    # Patterns: Hostel facilities, 24/7 WiFi, single occupancy
    facility_patterns = [
        r'(?:hostel|accommodation|facility|room|occupancy)\s*(?:for|facility|type)?\s*[^.]*',
    ]
    
    for pattern in facility_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(0)[:100]
    
    return None


def extract_branch(text: str) -> Optional[str]:
    """Extract branch/program information."""
    
    # Patterns: CSE, B.Tech (Computer Science), ME, Civil, Mechanical
    branch_patterns = [
        r'(?:B\.Tech|BE|BTech|Bachelor)\s*(?:\(|in)?\s*([^)]+)',
        r'(?:CSE|CE|ME|EE|ECE|Civil|Mechanical|Electrical|Electronics)\b',
    ]
    
    for pattern in branch_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            if '(' in match.group(0):
                return match.group(1)
            return match.group(0)
    
    return None


def normalize_value(value: str) -> str:
    """
    Normalize extracted value for comparison.
    
    Examples:
    - "₹1.2 lakh" → "1.2 lakh"
    - "1,20,000" → "120000"
    - "95% " → "95%"
    """
    
    if not value:
        return ""
    
    # Remove extra whitespace
    value = ' '.join(value.split())
    
    # Normalize currency symbols
    value = value.replace('Rs.', '₹').replace('RS.', '₹')
    
    # Normalize lakh notation
    value = value.replace('lac', 'lakh').replace('L', 'lakh')
    
    # Normalize commas in numbers
    value = value.replace(',', '')
    
    # Convert to lowercase for comparison (but keep structure)
    return value.lower().strip()


def compute_consensus_badge(consensus_score: float) -> Dict[str, Any]:
    """
    Generate visual badge for consensus level.
    
    Returns: {"emoji": "✅", "label": "High consensus", "color": "green", "score": 0.95}
    """
    
    if consensus_score >= 0.9:
        return {
            "emoji": "✅",
            "label": "Very High Consensus",
            "color": "green",
            "score": consensus_score,
            "confidence": "high"
        }
    elif consensus_score >= 0.75:
        return {
            "emoji": "👍",
            "label": "High Consensus",
            "color": "green",
            "score": consensus_score,
            "confidence": "high"
        }
    elif consensus_score >= 0.5:
        return {
            "emoji": "⚠️",
            "label": "Moderate Consensus",
            "color": "yellow",
            "score": consensus_score,
            "confidence": "medium"
        }
    else:
        return {
            "emoji": "❌",
            "label": "Low Consensus - Conflicting Data",
            "color": "red",
            "score": consensus_score,
            "confidence": "low"
        }
