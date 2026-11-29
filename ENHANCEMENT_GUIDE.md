# Arambh Chatbot Enhancements - Complete Implementation Guide

## 🎯 Overview

This document outlines all the enhancements made to the Arambh chatbot system, transforming it into a comprehensive, agentic RAG system with real-time agent visibility, multi-source data validation, and intelligent college comparisons.

## 📋 All Features Implemented

### 1. ✅ Hybrid RAG + Web Search with Tool Selection

**Location**: `ai-services/app/agents/enhanced_web_search.py`, `ai-services/app/agents/rag_agent_enhanced.py`

**Features**:
- **Dual-source retrieval**: Simultaneously searches college database (RAG) and web
- **Source credibility scoring**: Rates each source 0-1 based on:
  - Domain authority (official_notice=1.0, brochure=0.9, etc.)
  - SSL/HTTPS verification
  - Content keywords ("official", "notice", etc.)
  - Publish date freshness
  - Website reputation
- **Tool selection**: Users can enable/disable RAG and/or Web Search independently
- **Validation**: At least one tool must be enabled (enforced at API and frontend)

**Configuration** (in `.env`):
```env
ENABLE_RAG_SEARCH=true                    # Enable/disable RAG
ENABLE_WEB_SEARCH=true                    # Enable/disable web search
WEB_SEARCH_MAX_RESULTS=5                  # Results per query
WEB_SEARCH_TIMEOUT=10                     # Timeout in seconds
WEB_SEARCH_CREDIBILITY_THRESHOLD=0.3      # Minimum credibility
```

**Usage**:
```python
# API accepts tool preferences
{
  "query": "COEP fees",
  "enable_rag": true,
  "enable_web_search": true  # User can disable one or both (but not both)
}
```

---

### 2. ✅ Response Formatting with Markdown Support

**Location**: `ai-services/app/agents/response_formatter.py`

**Features**:
- **Clean markdown output**: Removes asterisks, normalizes headers/lists
- **Multi-format rendering**: HTML, markdown, plain text
- **HTML sanitization**: Prevents XSS; allows safe tags only
- **Feature detection**: Identifies tables, code blocks, lists
- **Source footnotes**: Appends sources as markdown footnotes with credibility scores

**Functions**:
- `format_response_for_ui()`: Main formatter
- `clean_response_text()`: Removes asterisk pollution
- `strip_markdown()`: Converts to plain text
- `escape_html()`: XSS prevention
- `sanitize_html()`: Removes unsafe tags
- `format_table_from_dict()`: Converts dict to markdown table
- `inject_sources_as_footnotes()`: Appends source citations

**Output**:
```python
{
  "markdown": "The **fee** is _₹1.2 lakh_...",
  "html": "<p>The <strong>fee</strong> is <em>₹1.2 lakh</em>...</p>",
  "plain_text": "The fee is ₹1.2 lakh...",
  "has_tables": false,
  "has_code_blocks": false,
  "has_lists": true
}
```

---

### 3. ✅ Real-Time Agent Visibility (Status Updates)

**Location**: `ai-services/app/agents/rag_agent_enhanced.py`

**Features**:
- **8-stage pipeline with status events**:
  - 5% - Understanding query
  - 15-30% - Searching (college DB, web)
  - 40% - Checking for conflicts
  - 50% - Verifying information
  - 55% - Comparing colleges (if applicable)
  - 60% - Deciding response approach
  - 70% - Generating answer
  - 80% - Formatting response
  - 100% - Complete
- **SSE event streaming**: Status events streamed to frontend in real-time
- **User-friendly messages**: "Searching college websites...", "Verifying data..."

**Stream Format**:
```json
{
  "type": "agent_status",
  "stage": "retrieval",
  "action": "Searching college websites...",
  "progress": 25
}
```

**Frontend**: Renders as animated status bar with emoji indicator (⚙️)

---

### 4. ✅ Semantic Memory (Conversation Context)

**Location**: `ai-services/app/agents/semantic_memory.py`

**Features**:
- **Vector-based context retrieval**: Embeds user messages for semantic similarity
- **Session-specific collections**: Stores conversation history per session
- **Context-aware responses**: "Earlier you asked about X, I said Y"
- **Topic extraction**: Identifies colleges and criteria from history
- **Fallback to recent turns**: Uses last N conversation turns if semantic retrieval fails

**Functions**:
- `store_message_embedding()`: Stores message vectors in Qdrant
- `retrieve_relevant_context()`: Finds semantically similar prior messages
- `build_enhanced_conversation_history()`: Formats context for prompt injection
- `extract_key_topics_from_history()`: Identifies colleges/criteria mentioned
- `format_history_with_context()`: Truncates history to fit prompt budget

**Usage**:
- Simple "hi" queries now understood with full context
- Prevents repeated questions
- Enables natural multi-turn conversations

---

### 5. ✅ Dynamic College Comparison Tables

**Location**: `ai-services/app/agents/comparison_agent.py`

**Features**:
- **Query detection**: Identifies "compare COEP vs VJTI" queries
- **Multi-college data fetch**: Retrieves data for all colleges in parallel
- **Automatic table generation**: Formats as markdown table
- **Data confidence scoring**: Shows data quality per college
- **Insight generation**: Highlights key findings ("COEP leads in placement")
- **Dynamic criteria extraction**: Understands "fees", "placements", "cutoff", etc.

**Trigger**:
```python
# Query contains: "compare", "vs", "versus", "difference between"
# Example: "Compare COEP and VJTI for CSE fees and placements"
# Output: Markdown comparison table + insights
```

**Output**:
```markdown
| College | Fees | Placements |
| --- | --- | --- |
| COEP | ₹1.2L | 95% |
| VJTI | ₹1.1L | 92% |

📊 COEP leads in Placements (95%)
💰 VJTI offers the most affordable Fees (₹1.1L)
```

---

### 6. ✅ Multi-Source Consensus & Data Validation

**Location**: `ai-services/app/agents/consensus_validator.py`

**Features**:
- **Consensus scoring**: Calculates agreement rate across sources
- **Majority value detection**: Finds most common extracted value
- **Conflict identification**: Flags disagreement between sources
- **Confidence levels**: "high" (≥80%), "medium" (≥50%), "low" (<50%)
- **Value normalization**: Handles "₹1.2L" ≈ "1,20,000" ≈ "120K"
- **Claim type detection**: Extracts fees, placements, cutoff, etc.

**Functions**:
- `compute_data_consensus()`: Main consensus engine
- `extract_value_for_claim()`: NER-like value extraction
- `normalize_value()`: Standardizes extracted values
- `compute_consensus_badge()`: Generates visual indicators

**Output**:
```python
{
  "consensus_score": 0.95,         # 95% agreement
  "majority_value": "₹1.2 lakh",
  "total_sources": 5,
  "agreeing_sources": 4,
  "conflicting_sources": 1,
  "confidence": "high",
  "values": {
    "₹1.2 lakh": {"count": 4, "sources": ["COEP", "News1", "News2"]},
    "₹1.3 lakh": {"count": 1, "sources": ["Reddit"]},
  }
}
```

---

### 7. ✅ Tool Selection UI (Frontend)

**Location**: `frontend/src/components/chat/ToolSelector.tsx`

**Features**:
- **Toggle buttons**: Enable/disable RAG and Web Search independently
- **Mutual exclusion enforcement**: Can't disable both tools
- **Visual feedback**: Green highlight for enabled tools
- **Descriptive tooltip**: Explains why a tool can't be disabled
- **Persistent state**: Settings saved in Zustand store

**UI**:
```
┌─────────────────────────────────┐
│ Search Tools                    │
├─────────────────────────────────┤
│ [✓ College Database] [✓ Web]   │
│ Using both tools for best results
└─────────────────────────────────┘
```

**State Management**:
```typescript
// Zustand store
enableRag: boolean
enableWebSearch: boolean
setEnableRag(enabled: boolean)
setEnableWebSearch(enabled: boolean)
```

---

### 8. ✅ Enhanced Markdown Rendering (Frontend)

**Location**: `frontend/src/components/chat/MessageBubble.tsx`

**Features**:
- **React-Markdown**: Renders markdown to HTML safely
- **GFM support**: Tables, code blocks, strikethrough, etc.
- **Custom components**: Styled links, tables, code blocks
- **XSS prevention**: HTML sanitization via react-markdown
- **No asterisk pollution**: Proper markdown parsing

**Supported**:
- **Bold**: `**text**` → bold
- **Italic**: `_text_` → italic
- **Code**: `` `code` `` → inline code
- **Tables**: Markdown tables with borders
- **Links**: `[text](url)` → clickable links
- **Lists**: `- item` → bullet lists

---

## 🏗️ Architecture Changes

### Enhanced RAG Pipeline (8 Stages)

```
Stage 1: Query Understanding
  ↓ (extract intent, cycle, colleges, criteria, language)
Stage 2: Hybrid Retrieval (RAG + Web Search + Merge)
  ↓ (deduplicate, score credibility, rank by relevance)
Stage 3: Conflict Detection
  ↓ (NLI-based contradiction detection)
Stage 4: Evidence Verification
  ↓ (claim decomposition, NLI verification)
Stage 5: College Comparison (optional)
  ↓ (if comparison query detected)
Stage 6: Abstention Check
  ↓ (decide: answer or refuse)
Stage 7: Evidence-Grounded Generation
  ↓ (LLM with [Source N] inline citations)
Stage 8: Response Formatting
  ↓ (markdown cleanup, HTML generation)
Output: Formatted response with metadata
```

---

## 🔧 Configuration

### Environment Variables (`.env`)

```bash
# Tool Controls
ENABLE_RAG_SEARCH=true                    # Default: true
ENABLE_WEB_SEARCH=true                    # Default: true

# Web Search
WEB_SEARCH_MAX_RESULTS=5                  # Results per query
WEB_SEARCH_TIMEOUT=10                     # Seconds
WEB_SEARCH_CREDIBILITY_THRESHOLD=0.3      # Min credibility

# Response Formatting
ENABLE_MARKDOWN_FORMATTING=true           # Enable formatting
MARKDOWN_PARSER=markdown                  # Library to use
```

### Feature Flags (Already Existing)

```bash
ENABLE_CONFLICT_DETECTION=true
ENABLE_EVIDENCE_VERIFICATION=true
ENABLE_CITATION_VALIDATION=true
```

---

## 📡 API Changes

### ChatRequest (Backend)

```python
class ChatRequest(BaseModel):
    query: str
    session_id: str
    user_id: str
    language: str = "en"
    college_filter: Optional[str] = None
    conversation_history: List[Dict] = []
    enable_rag: bool = True          # NEW
    enable_web_search: bool = True   # NEW
```

### Chat Response Format

```json
{
  "response": "The fee is ₹1.2 lakh...",
  "response_html": "<p>The <strong>fee</strong>...</p>",
  "plain_text": "The fee is ₹1.2 lakh...",
  "sources": [
    {
      "college_name": "COEP",
      "source_url": "https://coep.ac.in",
      "credibility_score": 0.95,
      "source_type": "official_brochure",
      "relevance": 0.98
    }
  ],
  "confidence": 0.92,
  "source_mix": {"rag": 3, "web": 2},
  "is_comparison": false,
  "has_tables": false,
  "has_code_blocks": false,
  "agent_status": {
    "stage": "complete",
    "progress": 100
  }
}
```

---

## 🧪 Testing the Features

### 1. Test Tool Selection

```bash
# RAG only
curl -X POST http://localhost:8000/api/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "query": "COEP fees",
    "enable_rag": true,
    "enable_web_search": false
  }'

# Web search only
# (same query, enable_rag: false, enable_web_search: true)

# Both (default)
# (both true)

# Invalid (error)
# (both false) → 400 error
```

### 2. Test Markdown Rendering

```bash
# Ask for a comparison to trigger table generation
curl -X POST http://localhost:8000/api/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "query": "Compare COEP vs VJTI for CSE fees and placements"
  }'

# Response will include markdown table in "response" field
# Frontend will render with react-markdown
```

### 3. Test Agent Status

```bash
# Use streaming endpoint to see agent status updates
curl -X POST http://localhost:8000/api/chat/message \
  -H "Content-Type: application/json" \
  -d '{"query": "COEP fees", "stream": true}'

# Will emit events:
# {"type": "agent_status", "stage": "understanding", "progress": 5}
# {"type": "agent_status", "stage": "retrieval", "progress": 25}
# ... etc
# {"type": "token", "content": "The fee is..."}
```

### 4. Test Semantic Memory

```bash
# First message
"What are COEP's fees?"

# Wait for response

# Follow-up (simple query with context)
"And what about placements?"

# System should understand: "placements at COEP?" (from context)
```

---

## 📦 New Dependencies

### Frontend (package.json)
```json
{
  "@tanstack/react-table": "^8.17.0",
  "react-markdown": "^9.0.1",
  "remark-gfm": "^4.0.0"
}
```

### Backend (ai-services/requirements.txt)
```
markdown>=3.6.0,<4.0.0
markdownify>=0.11.6,<0.12.0
nltk>=3.8.1,<4.0.0
spacy>=3.7.2,<4.0.0
beautifulsoup4>=4.12.3,<5.0.0
lxml>=5.2.2,<7.0.0
redis>=6.1.0,<8.0.0  # Updated from 5.0.4
```

---

## 🚀 Deployment Notes

### Install Dependencies

```bash
cd frontend && npm install
cd ../ai-services && pip install -r requirements.txt
cd ../backend && pip install -r requirements.txt
```

### Docker Rebuild Required

```bash
docker compose up --build
```

---

## 📊 Monitoring & Observability

### Log Levels
```
DEBUG: Detailed pipeline steps, credibility scoring
INFO: Stage transitions, retrieval results, comparison triggers
WARNING: Fallbacks (web search when no RAG docs), merge conflicts
ERROR: Failed requests, API errors
```

### Key Metrics
- `source_mix`: Distribution of RAG vs web sources
- `confidence`: Answer confidence (0-1)
- `consensus_score`: Multi-source agreement (0-1)
- `processing_time`: Pipeline execution time per stage

---

## 🔒 Security Considerations

1. **XSS Prevention**: HTML sanitization in `response_formatter.py`
2. **Tool Validation**: API enforces at least one tool enabled
3. **Source Credibility**: Weights official sources higher than user-generated content
4. **Rate Limiting**: Existing middleware applies to web search calls
5. **API Keys**: Web search uses public DuckDuckGo (no key required)

---

## 🎓 Usage Examples

### Example 1: Simple Query
```
User: "What's the COEP CSE fee?"

System Response (Pipeline):
1. Understands: intent=fees, college=COEP, branch=CSE
2. Searches: RAG (3 results) + Web (2 results)
3. Merges: 5 total results, ranked by credibility
4. Verifies: All sources agree on ₹1.2 lakh
5. Generates: "The COEP CSE fee is ₹1.2 lakh [Source 1]"
6. Formats: Clean markdown, credibility badges
7. Output: "The COEP CSE fee is ₹1.2 lakh" + sources

Confidence: 0.95
Sources: 1 official brochure, 2 news sites, 2 educational websites
Data Consensus: 100% agreement
```

### Example 2: Comparison Query
```
User: "Compare COEP and VJTI for fees and placements"

System Response (Pipeline):
1. Detects: Comparison query (colleges=[COEP, VJTI], criteria=[fees, placements])
2. Retrieves: Data for each college-criteria combination in parallel
3. Builds: Comparison table
4. Generates: Answer + table
5. Outputs:

| College | Fees | Placements |
| --- | --- | --- |
| COEP | ₹1.2L | 95% |
| VJTI | ₹1.1L | 92% |

📊 COEP leads in Placements (95%)
💰 VJTI offers the most affordable Fees (₹1.1L)
```

### Example 3: Conflicting Data
```
User: "VJTI scholarship details"

System Response (Pipeline):
1. Retrieves: 5 sources with different scholarship amounts
2. Computes Consensus:
   - Source 1: ₹50K per year (official)
   - Source 2: ₹50K per year (news)
   - Source 3: ₹25K per year (reddit)
   Consensus: 60% agreement on ₹50K
3. Outputs:
   "VJTI typically offers scholarships of ₹50K per year [1][2]
   ⚠️ Note: Some sources cite ₹25K [3]. Please verify with official website."
   
   Data Confidence: Medium (60% agreement)
   Sources: 2 official + 1 unreliable
```

---

## 🐛 Troubleshooting

### "At least one tool must be enabled" Error
- **Cause**: User tried to disable both RAG and Web Search
- **Fix**: Frontend enforces this, but API validates too
- **Code**: `if not enable_rag and not enable_web_search: raise HTTPException`

### Markdown Not Rendering
- **Cause**: React-Markdown not installed or asterisks breaking parsing
- **Fix**: Run `npm install react-markdown remark-gfm`
- **Check**: MessageBubble uses ReactMarkdown component

### Web Search Times Out
- **Cause**: DuckDuckGo rate limiting or network issue
- **Fix**: Increase `WEB_SEARCH_TIMEOUT` in `.env`
- **Fallback**: System falls back to RAG results

### Comparison Table Empty
- **Cause**: College names not recognized
- **Fix**: Ensure exact college names or abbreviations match
- **Example**: "COEP", "coep", "College of Engineering Pune" all work

---

## 📝 Notes

- All changes are **backward compatible** with existing code
- Old `/api/chat` endpoint still works (defaults: `enable_rag=true`, `enable_web_search=true`)
- Response format unchanged for existing clients
- New features are **additive** (don't break old functionality)

---

## 🎯 Next Steps (Optional Enhancements)

1. **Persistent User Preferences**: Save tool preferences to database
2. **Custom Credibility Rules**: Allow admin to adjust domain weights
3. **A/B Testing**: Compare RAG-only vs hybrid search results
4. **ML-based Consensus**: Use NER + relation extraction for better value extraction
5. **Caching**: Cache consensus scores for common queries
6. **Analytics Dashboard**: Track tool usage, consensus rates, user satisfaction

---

## 📚 File Structure

```
ai-services/app/agents/
├── enhanced_web_search.py          # NEW: Web search + credibility scoring
├── response_formatter.py            # NEW: Markdown formatting
├── semantic_memory.py               # NEW: Conversation context
├── comparison_agent.py              # NEW: College comparisons
├── consensus_validator.py           # NEW: Multi-source validation
├── rag_agent_enhanced.py            # NEW: 8-stage pipeline
└── [existing agents...]

frontend/src/
├── components/chat/ToolSelector.tsx # NEW: Tool control UI
├── components/chat/MessageBubble.tsx # UPDATED: Markdown rendering
├── hooks/useChat.ts                 # UPDATED: Tool settings
├── store/chatStore.ts               # UPDATED: Tool state
└── services/api.ts                  # UPDATED: Streaming logic

backend/app/api/routes/
├── chat.py                          # UPDATED: Tool validation
```

---

Generated: 2026-11-28
Version: 1.0 Complete Implementation
