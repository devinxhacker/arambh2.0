"""
College Comparison Agent.

Generates dynamic comparison tables and analysis for multiple colleges.
Handles data aggregation, normalization, and visualization.
"""
import logging
import asyncio
from typing import List, Dict, Any, Optional
from app.rag.retriever import retrieve
from app.agents.tavily_search import tavily_web_search
from app.agents.consensus_validator import (
    extract_value_for_claim,
    normalize_value,
    compute_data_consensus,
)

logger = logging.getLogger(__name__)


async def generate_college_comparison(
    colleges: List[str],
    criteria: List[str],
    admission_cycle: Optional[str] = None,
    enable_rag: bool = True,
    enable_web_search: bool = True,
) -> Dict[str, Any]:
    """
    Generate comparison table for multiple colleges.
    
    colleges: ["COEP", "VJTI", "RAIT"]
    criteria: ["fees", "placements", "cutoff"]
    
    Returns:
    {
        "table_markdown": "| College | Fees | ... |",
        "table_data": {
            "headers": [...],
            "rows": [...]
        },
        "metadata": {
            "data_confidence": 0.85,
            "sources_per_college": {...}
        },
        "insights": ["...", "..."]  # Key findings
    }
    """
    
    if not colleges or not criteria:
        return {
            "table_markdown": "",
            "table_data": {"headers": [], "rows": []},
            "metadata": {"data_confidence": 0.0},
            "insights": []
        }
    
    logger.info(f"Generating comparison for {colleges} on {criteria}")
    
    # Fetch data for each college
    college_data = {}
    tasks = []
    
    for college in colleges:
        for criterion in criteria:
            query = f"{college} {criterion}"
            task = fetch_college_data(
                college=college,
                criterion=criterion,
                query=query,
                admission_cycle=admission_cycle,
                enable_rag=enable_rag,
                enable_web_search=enable_web_search,
            )
            tasks.append((college, criterion, task))
    
    # Run all fetches in parallel
    for college, criterion, task in tasks:
        try:
            value, sources = await task
            if college not in college_data:
                college_data[college] = {}
            college_data[college][criterion] = {
                "value": value or "-",
                "sources": sources
            }
        except Exception as e:
            logger.warning(f"Failed to fetch {college} {criterion}: {e}")
            if college not in college_data:
                college_data[college] = {}
            college_data[college][criterion] = {
                "value": "-",
                "sources": []
            }
    
    # Build table
    headers = ["College"] + criteria
    rows = []
    all_sources = []
    
    for college in colleges:
        row = {"College": college}
        for criterion in criteria:
            data = college_data.get(college, {}).get(criterion, {"value": "-", "sources": []})
            row[criterion] = data["value"]
            all_sources.extend(data["sources"])
        rows.append(row)
    
    # Generate markdown table
    table_markdown = format_comparison_table(headers, rows)
    
    # Compute data confidence
    if all_sources:
        avg_credibility = sum(s.get("credibility_score", 0.5) for s in all_sources) / len(all_sources)
        data_confidence = avg_credibility
    else:
        data_confidence = 0.0
    
    # Generate insights
    insights = generate_comparison_insights(college_data, criteria)
    
    return {
        "table_markdown": table_markdown,
        "table_data": {
            "headers": headers,
            "rows": rows
        },
        "metadata": {
            "data_confidence": round(data_confidence, 3),
            "total_sources": len(set(str(s.get("source_url")) for s in all_sources)),
            "colleges_compared": len(colleges),
            "criteria_count": len(criteria),
        },
        "insights": insights,
        "sources": all_sources[:5]  # Top 5 sources
    }


async def fetch_college_data(
    college: str,
    criterion: str,
    query: str,
    admission_cycle: Optional[str] = None,
    enable_rag: bool = True,
    enable_web_search: bool = True,
) -> tuple:
    """
    Fetch data for a specific college and criterion.
    
    Returns: (value, sources)
    """
    
    all_docs = []
    sources = []
    
    # Stage 1: Try RAG search
    if enable_rag:
        try:
            rag_docs = await retrieve(
                query=query,
                top_k=3,
                college_id=None,  # Will search all
                admission_cycle=admission_cycle,
            )
            all_docs.extend(rag_docs)
        except Exception as e:
            logger.debug(f"RAG search failed for {query}: {e}")
    
    # Stage 2: Try web search
    if enable_web_search:
        try:
            web_docs = await tavily_web_search(
                query=query,
                max_results=3,
                enable_web_search=True,
            )
            all_docs.extend(web_docs)
        except Exception as e:
            logger.debug(f"Web search failed for {query}: {e}")
    
    if not all_docs:
        return "-", []
    
    # Extract value using consensus
    consensus = await compute_data_consensus(all_docs, criterion)
    value = consensus.get("majority_value") or "-"
    
    # Collect sources
    for doc in all_docs[:2]:  # Top 2 sources
        sources.append({
            "college_name": doc.get("college_name") or college,
            "source_url": doc.get("source_url"),
            "doc_type": doc.get("doc_type"),
            "credibility_score": doc.get("credibility_score", 0.5),
            "source_type": doc.get("source_type"),
        })
    
    return str(value), sources


def format_comparison_table(headers: List[str], rows: List[Dict]) -> str:
    """Format table data as markdown."""
    
    if not headers or not rows:
        return ""
    
    # Build header row
    md_lines = ["| " + " | ".join(headers) + " |"]
    md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    
    # Build data rows
    for row in rows:
        values = [str(row.get(h, "-")).strip() for h in headers]
        md_lines.append("| " + " | ".join(values) + " |")
    
    return "\n".join(md_lines)


def generate_comparison_insights(
    college_data: Dict[str, Dict[str, Any]],
    criteria: List[str]
) -> List[str]:
    """
    Generate insights from comparison data.
    
    Examples:
    - "COEP has the highest placement rate (95%)"
    - "VJTI offers the most affordable fees (₹1.1L)"
    """
    
    insights = []
    
    if not college_data or not criteria:
        return insights
    
    # Compare each criterion
    for criterion in criteria:
        values = {}
        
        for college, data in college_data.items():
            value = data.get(criterion, {}).get("value", "-")
            if value and value != "-":
                values[college] = value
        
        if not values:
            continue
        
        # Try to compare numerically
        try:
            # Extract numbers
            numeric_values = {}
            for college, value in values.items():
                # Try to extract number from "₹1.2 lakh", "95%", etc.
                import re
                numbers = re.findall(r'\d+\.?\d*', str(value))
                if numbers:
                    numeric_values[college] = float(numbers[0])
            
            if numeric_values:
                if criterion.lower() in ["placement", "rating", "satisfaction"]:
                    # Higher is better
                    best_college = max(numeric_values, key=numeric_values.get)
                    best_value = numeric_values[best_college]
                    insights.append(f"📊 {best_college} leads in {criterion} ({best_value})")
                
                elif criterion.lower() in ["fee", "cost", "tuition"]:
                    # Lower is better
                    best_college = min(numeric_values, key=numeric_values.get)
                    best_value = numeric_values[best_college]
                    insights.append(f"💰 {best_college} offers the most affordable {criterion} ({best_value})")
        
        except Exception as e:
            logger.debug(f"Failed to generate insight for {criterion}: {e}")
    
    return insights
