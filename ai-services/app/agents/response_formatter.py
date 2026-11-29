"""
Response Formatter Agent.

Converts raw LLM output to properly formatted markdown/HTML.
Handles markdown parsing, cleaning, and format conversion.
"""
import logging
import re
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

try:
    import markdown
    HAS_MARKDOWN = True
except ImportError:
    HAS_MARKDOWN = False
    logger.warning("markdown library not available; falling back to regex parsing")


def format_response_for_ui(raw_response: str) -> Dict[str, Any]:
    """
    Convert raw LLM response to properly formatted output.
    
    Returns:
    {
        "markdown": str,           # Properly formatted markdown
        "html": str,              # HTML rendering
        "plain_text": str,        # Stripped of formatting
        "has_tables": bool,
        "has_code_blocks": bool,
        "has_lists": bool,
    }
    """
    
    if not raw_response:
        return {
            "markdown": "",
            "html": "",
            "plain_text": "",
            "has_tables": False,
            "has_code_blocks": False,
            "has_lists": False,
        }
    
    # Clean and normalize the response
    cleaned = clean_response_text(raw_response)
    
    # Detect formatting features
    has_tables = "||" in cleaned or "|" in cleaned
    has_code_blocks = "```" in cleaned
    has_lists = re.search(r'^\s*[-*•]\s+', cleaned, re.MULTILINE) is not None
    
    # Convert to HTML if markdown library available
    html = ""
    if HAS_MARKDOWN:
        try:
            html = markdown.markdown(
                cleaned,
                extensions=['tables', 'fenced_code', 'nl2br', 'sane_lists']
            )
            html = sanitize_html(html)
        except Exception as e:
            logger.warning(f"Markdown conversion failed: {e}")
            html = f"<p>{escape_html(cleaned)}</p>"
    else:
        html = f"<p>{escape_html(cleaned)}</p>"
    
    return {
        "markdown": cleaned,
        "html": html,
        "plain_text": strip_markdown(cleaned),
        "has_tables": has_tables,
        "has_code_blocks": has_code_blocks,
        "has_lists": has_lists,
    }


def clean_response_text(text: str) -> str:
    """
    Clean and normalize response text.
    - Remove asterisk pollution
    - Fix common markdown issues
    - Normalize whitespace
    """
    
    # Remove trailing asterisks that aren't part of markdown
    # Pattern: word* → word (but keep ** for bold)
    text = re.sub(r'(?<![*])\*(?![*\w])', '', text)
    
    # Fix double asterisks used incorrectly
    # Pattern: *text* → **text** for emphasis
    text = re.sub(r'(?<!\*)\*([^*]+)\*(?!\*)', r'**\1**', text)
    
    # Clean up multiple asterisks
    text = re.sub(r'\*{3,}', '**', text)
    
    # Normalize markdown headers (# heading, ## subheading, etc.)
    text = re.sub(r'^([#]{1,6})\s*([^#])', r'\1 \2', text, flags=re.MULTILINE)
    
    # Fix lists: ensure proper formatting
    # Pattern: "- item" or "* item" at line start
    text = re.sub(r'^([*\-])\s+', r'- ', text, flags=re.MULTILINE)
    
    # Normalize line breaks around code blocks
    text = re.sub(r'\n{3,}```', '\n\n```', text)
    text = re.sub(r'```\n{3,}', '```\n\n', text)
    
    # Clean up excessive whitespace
    text = re.sub(r'\n\n\n+', '\n\n', text)
    text = re.sub(r' +', ' ', text)
    
    # Remove special characters that might break rendering
    # Keep: letters, numbers, punctuation, markdown, currency symbols
    # Remove: control characters, zero-width chars
    text = ''.join(c for c in text if c.isprintable() or c in '\n\t')
    
    return text.strip()


def strip_markdown(text: str) -> str:
    """Remove markdown formatting to get plain text."""
    
    # Remove markdown links [text](url) → text
    text = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', text)
    
    # Remove bold/italic **text** → text, _text_ → text
    text = re.sub(r'[*_]{1,2}([^*_]+)[*_]{1,2}', r'\1', text)
    
    # Remove code formatting `code` → code
    text = re.sub(r'`([^`]+)`', r'\1', text)
    
    # Remove headers # text → text
    text = re.sub(r'^#+\s+', '', text, flags=re.MULTILINE)
    
    # Remove list markers - item → item
    text = re.sub(r'^\s*[-*•]\s+', '', text, flags=re.MULTILINE)
    
    # Remove code blocks
    text = re.sub(r'```[\s\S]*?```', '', text)
    
    # Remove excessive whitespace
    text = re.sub(r'\n\n+', '\n', text)
    
    return text.strip()


def escape_html(text: str) -> str:
    """Escape HTML special characters."""
    return (
        text.replace('&', '&amp;')
        .replace('<', '&lt;')
        .replace('>', '&gt;')
        .replace('"', '&quot;')
        .replace("'", '&#39;')
    )


def sanitize_html(html: str) -> str:
    """
    Sanitize HTML to prevent XSS.
    Allows safe tags: p, strong, em, ul, ol, li, table, tr, td, th, code, pre, blockquote, h1-h6, a, br
    """
    
    # Remove script tags and event handlers
    html = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
    html = re.sub(r'on\w+\s*=\s*["\']?[^"\'>\s]*["\']?', '', html, flags=re.IGNORECASE)
    
    # Allow only specific tags
    allowed_tags = {
        'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'ul', 'ol', 'li', 'blockquote', 'code', 'pre',
        'table', 'tr', 'td', 'th', 'thead', 'tbody', 'tfoot',
        'a', 'div', 'span'
    }
    
    # Remove tags not in allowed list
    pattern = r'<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*>'
    
    def replace_tag(match):
        slash, tag_name = match.groups()
        if tag_name.lower() in allowed_tags:
            return match.group(0)
        return ''
    
    html = re.sub(pattern, replace_tag, html)
    
    return html


def format_table_from_dict(data: Dict[str, Any]) -> str:
    """
    Convert dictionary to markdown table.
    
    Input:
    {
        "headers": ["College", "Fees", "Placements"],
        "rows": [
            {"College": "COEP", "Fees": "₹1.2L", "Placements": "95%"},
            {"College": "VJTI", "Fees": "₹1.1L", "Placements": "92%"}
        ]
    }
    
    Output: Markdown table string
    """
    
    if not data.get("rows") or not data.get("headers"):
        return ""
    
    headers = data["headers"]
    rows = data["rows"]
    
    # Build header row
    md_lines = ["| " + " | ".join(headers) + " |"]
    md_lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
    
    # Build data rows
    for row in rows:
        values = [str(row.get(h, "-")) for h in headers]
        md_lines.append("| " + " | ".join(values) + " |")
    
    return "\n".join(md_lines)


def inject_sources_as_footnotes(response: str, sources: list) -> str:
    """
    Append sources as markdown footnotes.
    
    Example:
    "The fee is ₹1.2 lakh [1].\n\n[1] Source: https://coep.ac.in"
    """
    
    if not sources:
        return response
    
    # Find all [Source N] citations and replace with [N]
    for i, source in enumerate(sources, 1):
        response = response.replace(f"[Source {i}]", f"[{i}]")
    
    # Append footnotes
    footnotes = []
    for i, source in enumerate(sources, 1):
        url = source.get("source_url", "#")
        college = source.get("college_name", "Source")
        credibility = source.get("credibility_score", 0)
        
        footnote = f"[{i}] {college} (Credibility: {credibility:.0%}) - {url}"
        footnotes.append(footnote)
    
    if footnotes:
        response += "\n\n---\n\n**Sources:**\n\n" + "\n".join(footnotes)
    
    return response
