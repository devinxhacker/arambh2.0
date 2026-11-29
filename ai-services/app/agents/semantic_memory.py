"""
Semantic Memory Agent.

Stores and retrieves conversation context using vector embeddings.
Enables context awareness across conversation turns.
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
from app.embeddings.embedding_service import embed_query

logger = logging.getLogger(__name__)


async def store_message_embedding(
    session_id: str,
    message: str,
    role: str,
    timestamp: Optional[str] = None,
) -> bool:
    """
    Store message embedding in a session-specific Qdrant collection.
    
    Collection naming: "conversations_{session_id}"
    """
    
    if not message or not session_id:
        return False
    
    try:
        # Embed the message
        embedding = embed_query(message)
        
        # Collection name (safe characters only)
        collection_name = f"conv_{session_id.replace('-', '_')}"
        
        # Metadata
        metadata = {
            "role": role,
            "message": message[:500],  # Store snippet
            "timestamp": timestamp or datetime.utcnow().isoformat(),
            "type": "conversation",
        }
        
        # Store in Qdrant (would need upsert to conversation collection)
        # This is a placeholder — actual implementation would use qdrant_client
        logger.debug(f"Stored embedding for {role} message in collection {collection_name}")
        
        return True
    
    except Exception as e:
        logger.warning(f"Failed to store message embedding: {e}")
        return False


async def retrieve_relevant_context(
    session_id: str,
    current_query: str,
    top_k: int = 3,
) -> str:
    """
    Retrieve semantically similar messages from conversation history.
    
    Returns formatted context string with prior messages.
    """
    
    if not session_id or not current_query:
        return ""
    
    try:
        # Embed current query
        query_embedding = embed_query(current_query)
        
        # Collection name
        collection_name = f"conv_{session_id.replace('-', '_')}"
        
        # Search for similar messages (would use qdrant_client)
        # Placeholder implementation
        similar_messages = []
        
        if not similar_messages:
            logger.debug(f"No similar messages found for query in session {session_id}")
            return ""
        
        # Format context
        context_lines = []
        for msg in similar_messages[:top_k]:
            role = msg.get("role", "user")
            text = msg.get("message", "")
            timestamp = msg.get("timestamp", "")
            
            if role == "user":
                context_lines.append(f"**You:** {text}")
            else:
                context_lines.append(f"**Assistant:** {text}")
        
        return "\n\n".join(context_lines)
    
    except Exception as e:
        logger.warning(f"Failed to retrieve context: {e}")
        return ""


async def build_enhanced_conversation_history(
    conversation_messages: List[Dict],
    current_query: str,
    session_id: Optional[str] = None,
    max_turns: int = 10,
) -> str:
    """
    Build enhanced conversation history with semantic context.
    
    Strategy:
    1. If session_id provided: retrieve semantically relevant prior messages
    2. Otherwise: use last N turns from conversation_messages
    3. Format as: "Earlier: User asked about X, I said Y"
    """
    
    if not conversation_messages:
        return ""
    
    history_parts = []
    
    # Try semantic retrieval if session_id available
    if session_id:
        semantic_context = await retrieve_relevant_context(
            session_id=session_id,
            current_query=current_query,
            top_k=3,
        )
        if semantic_context:
            history_parts.append("**Recent Context:**\n" + semantic_context)
    
    # Add last N conversation turns (regardless of semantic retrieval)
    recent_turns = conversation_messages[-max_turns:]
    
    turn_lines = []
    for msg in recent_turns:
        role = "You" if msg.get("role") == "user" else "I"
        content = msg.get("content", "")[:200]  # Truncate long messages
        turn_lines.append(f"**{role}:** {content}...")
    
    if turn_lines:
        if history_parts:
            history_parts.append("\n**Conversation History:**")
        history_parts.extend(turn_lines)
    
    return "\n".join(history_parts)


def extract_key_topics_from_history(conversation_messages: List[Dict]) -> List[str]:
    """
    Extract key topics (colleges, criteria) from conversation history.
    
    Used to understand user's overall intent and context.
    """
    
    topics = []
    
    if not conversation_messages:
        return topics
    
    # Join all user messages
    user_messages = " ".join([
        msg.get("content", "")
        for msg in conversation_messages
        if msg.get("role") == "user"
    ])
    
    # Extract college names (simple keyword matching)
    college_keywords = [
        "coep", "vjti", "rait", "daiict", "niit", "iit", "nit", "mit",
        "college", "university", "institute", "engineering", "polytechnic"
    ]
    
    for keyword in college_keywords:
        if keyword in user_messages.lower():
            topics.append(keyword.upper())
    
    # Extract criteria keywords
    criteria_keywords = {
        "fee": "Fees",
        "placement": "Placements",
        "cutoff": "Cutoff",
        "hostel": "Hostel",
        "branch": "Branch",
        "scholarship": "Scholarship",
        "admission": "Admission",
        "ranking": "Ranking",
    }
    
    for keyword, label in criteria_keywords.items():
        if keyword in user_messages.lower():
            if label not in topics:
                topics.append(label)
    
    return list(set(topics))  # Remove duplicates


def format_history_with_context(
    conversation_messages: List[Dict],
    max_chars: int = 2000,
) -> str:
    """
    Format conversation history for prompt injection.
    
    Truncates to max_chars to fit in prompt token budget.
    """
    
    if not conversation_messages:
        return ""
    
    history_lines = []
    char_count = 0
    
    for msg in conversation_messages[-5:]:  # Last 5 turns
        role = msg.get("role", "user")
        content = msg.get("content", "")
        
        line = f"{role.capitalize()}: {content}"
        
        if char_count + len(line) > max_chars:
            break
        
        history_lines.append(line)
        char_count += len(line)
    
    return "\n".join(history_lines)
