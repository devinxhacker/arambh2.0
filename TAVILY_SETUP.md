# Web Search Setup Guide

## Problem
DuckDuckGo HTML scraping is unreliable and returns 0 results, causing the chatbot to give generic responses.

## Solution
Switched to **Tavily AI Search** - a proper search API designed for AI applications.

---

## Setup Instructions

### 1. Get Tavily API Key (FREE)

1. Go to https://tavily.com/
2. Click "Get API Key" or "Sign Up"
3. Sign up with email (GitHub/Google also supported)
4. Get your API key from dashboard
5. **Free tier**: 1,000 searches/month (more than enough for testing)

### 2. Add API Key to .env

Open `/Users/kirannandi/Projects/arambh/.env` and add:

```bash
TAVILY_API_KEY=tvly-xxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

### 3. Restart AI Service

```bash
cd /Users/kirannandi/Projects/arambh
make restart-ai
```

Or manually:
```bash
docker-compose restart ai-services
```

### 4. Test Web Search

Ask the chatbot with web search enabled:
- "Tell me about VJIT college"
- "What are the latest AICTE admission guidelines?"
- "Compare IIT Delhi vs IIT Bombay placements"

---

## What Changed

**Files Modified:**
- ✅ Created `ai-services/app/agents/tavily_search.py` - New Tavily integration
- ✅ Updated `ai-services/app/agents/rag_agent_enhanced.py` - Use Tavily instead of DuckDuckGo
- ✅ Updated `ai-services/app/agents/comparison_agent.py` - Use Tavily for comparisons
- ✅ Updated `.env.example` - Added TAVILY_API_KEY placeholder
- ✅ Updated `requirements.txt` - Added documentation (no new deps needed, uses httpx)

**What Tavily Provides:**
- ✅ Reliable search results (no HTML scraping)
- ✅ Built-in relevance scoring
- ✅ Publication dates for freshness
- ✅ 1,000 free searches/month
- ✅ Fast API response (< 2s)

---

## Alternative: Brave Search API

If you prefer Brave Search (privacy-focused):

1. Get API key: https://brave.com/search/api/
2. Free tier: 2,000 searches/month
3. Add to `.env`: `BRAVE_API_KEY=...`
4. Modify `tavily_search.py` to use Brave API

---

## Verification

After setup, check AI service logs:
```bash
docker-compose logs -f ai-services | grep -i "tavily\|web search"
```

You should see:
```
INFO:app.agents.tavily_search:Tavily search found 5 results. Top scores: [0.95, 0.87, 0.82]
```

Instead of:
```
WARNING:app.agents.enhanced_web_search:Web search returned no results
```

---

## Next: Data Ingestion

Web search is now fixed, but you still need data in Qdrant.
See `DATA_INGESTION.md` for instructions on uploading college documents.
