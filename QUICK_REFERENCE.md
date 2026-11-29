# Arambh Enhancements - Quick Reference

## 🚀 Quick Start After Deployment

### 1. Install Dependencies
```bash
# Frontend
cd frontend && npm install

# AI Services
cd ai-services && pip install -r requirements.txt

# Backend  
cd backend && pip install -r requirements.txt

# Rebuild Docker
docker compose up --build
```

### 2. Verify Installation
```bash
# Check all services running
docker compose ps

# Should show: running status for all 10 services
# ✓ mongodb, redis, qdrant, backend, ai-services, crawler, 
#   celery, celery-beat, frontend, nginx
```

### 3. Test Features

**Test Web Search + Tool Selection:**
```bash
curl -X POST http://localhost:8000/api/chat/message \
  -H "Content-Type: application/json" \
  -d '{
    "query": "COEP CSE fees",
    "session_id": "test123",
    "user_id": "user123",
    "enable_rag": true,
    "enable_web_search": true
  }'
```

**Expected Response:**
- Sources from both RAG and web
- Credibility scores visible
- Clean markdown formatting
- No asterisks

---

## 📊 Feature Matrix

| Feature | Location | Status | Usage |
|---------|----------|--------|-------|
| **Hybrid Search** | `enhanced_web_search.py` | ✅ | Automatic in pipeline |
| **Credibility Scoring** | `enhanced_web_search.py` | ✅ | Auto-ranked sources |
| **Markdown Formatting** | `response_formatter.py` | ✅ | Auto in Stage 8 |
| **Real-Time Status** | `rag_agent_enhanced.py` | ✅ | Stream events |
| **Semantic Memory** | `semantic_memory.py` | ✅ | Auto context retrieval |
| **Comparison Tables** | `comparison_agent.py` | ✅ | Auto on "compare" query |
| **Consensus Scoring** | `consensus_validator.py` | ✅ | Flags conflicts |
| **Tool Selection** | `ToolSelector.tsx` | ✅ | User toggles UI |

---

## 🔧 Configuration Quick Links

### .env File Updates Required

```bash
# Line: Add these new variables

ENABLE_RAG_SEARCH=true
ENABLE_WEB_SEARCH=true
WEB_SEARCH_MAX_RESULTS=5
WEB_SEARCH_TIMEOUT=10
WEB_SEARCH_CREDIBILITY_THRESHOLD=0.3
ENABLE_MARKDOWN_FORMATTING=true
MARKDOWN_PARSER=markdown
```

---

## 📁 File Structure Summary

```
arambh/
├── ai-services/app/agents/
│   ├── enhanced_web_search.py          [Web search + credibility]
│   ├── response_formatter.py            [Markdown formatting]
│   ├── semantic_memory.py               [Context retrieval]
│   ├── comparison_agent.py              [College comparisons]
│   ├── consensus_validator.py           [Multi-source validation]
│   ├── rag_agent_enhanced.py            [8-stage pipeline]
│   └── [existing agents]
│
├── frontend/src/
│   ├── components/chat/
│   │   ├── ToolSelector.tsx             [NEW: Tool controls]
│   │   ├── MessageBubble.tsx            [UPDATED: Markdown]
│   │   └── [existing components]
│   ├── store/chatStore.ts               [UPDATED: Tool state]
│   ├── hooks/useChat.ts                 [UPDATED: Tool params]
│   └── services/api.ts                  [UPDATED: API calls]
│
└── [documentation]
    ├── ENHANCEMENT_GUIDE.md             [Complete guide]
    ├── IMPLEMENTATION_SUMMARY.md        [Quick summary]
    └── QUICK_REFERENCE.md               [This file]
```

---

## 🎯 Key APIs

### Chat Request (New Format)
```json
{
  "query": "string",
  "session_id": "string",
  "user_id": "string",
  "language": "en|hi|mr",
  "enable_rag": true,         // NEW
  "enable_web_search": true   // NEW
}
```

### Chat Response (Enhanced)
```json
{
  "response": "markdown text",
  "response_html": "html",
  "plain_text": "plain",
  "sources": [
    {
      "college_name": "COEP",
      "credibility_score": 0.95,
      "source_type": "official_brochure"
    }
  ],
  "source_mix": {"rag": 3, "web": 2},
  "is_comparison": false,
  "has_tables": true,
  "confidence": 0.92
}
```

---

## 🧪 Testing Checklist

- [ ] Tool selection buttons work (RAG, Web Search)
- [ ] Can't disable both tools (error or disable button)
- [ ] Markdown renders properly (no asterisks)
- [ ] Comparison tables display (compare COEP vs VJTI)
- [ ] Agent status shows (progress bar updates)
- [ ] Sources show credibility scores
- [ ] Consensus scoring visible (conflict flags)
- [ ] Context awareness works ("What about placements?")
- [ ] Web search results appear in response
- [ ] All 10 Docker services running

---

## 🚨 Common Issues & Fixes

### Issue: "At least one tool must be enabled"
**Fix**: Frontend enforces this, but check API error response
```bash
# This will error (both false)
curl ... -d '{"enable_rag": false, "enable_web_search": false}'

# This works (at least one true)
curl ... -d '{"enable_rag": true, "enable_web_search": false}'
```

### Issue: Markdown not rendering (shows asterisks)
**Fix**: Check MessageBubble.tsx imports
```typescript
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

// Should use: <ReactMarkdown ...>
// NOT: <div whitespace-pre-wrap>
```

### Issue: Web search not working
**Fix**: Check timeout in .env
```bash
WEB_SEARCH_TIMEOUT=10  # Increase if needed
```

### Issue: Comparison table empty
**Fix**: Check college name extraction
```python
# Supported names: COEP, VJTI, RAIT, IIT, NIT, etc.
# Query: "Compare COEP and VJTI" ✓
# Query: "Compare University 1 and University 2" ✗
```

---

## 📊 Monitoring

### Check if Services Running
```bash
# Backend
curl http://localhost:8000/api/health

# AI Services  
curl http://localhost:8001/health

# Frontend
curl http://localhost:3000
```

### View Logs
```bash
# Real-time logs
docker compose logs -f

# Specific service
docker compose logs -f ai-services
docker compose logs -f backend
docker compose logs -f frontend
```

### Monitor Performance
```python
# Key metrics in response:
response["confidence"]        # Answer confidence (0-1)
response["source_mix"]        # {"rag": 3, "web": 2}
response["verification_summary"]  # Verification stats
response["conflict_summary"]   # Conflict data
```

---

## 🔄 Data Flow (Simplified)

```
User Query
    ↓
[Tool Selector] (enable_rag=?, enable_web_search=?)
    ↓
API Validation (at least one tool enabled)
    ↓
8-Stage Pipeline:
  1. Query Understanding
  2. Hybrid Retrieval (RAG + Web)
  3. Conflict Detection
  4. Evidence Verification
  5. Comparison (if applicable)
  6. Abstention Check
  7. Generation
  8. Formatting
    ↓
Response (markdown + sources + credibility)
    ↓
Frontend (ReactMarkdown rendering)
    ↓
User Sees: Formatted answer + sources + status updates
```

---

## 💡 Tips & Tricks

### For Users
- Use tool toggles to prefer RAG-only for verified data
- Enable web search for real-time college news
- Look at credibility scores (0-1) for source reliability
- Consensus score shows data agreement across sources
- Comparison queries generate automatic tables

### For Developers
- Each agent is independent (easy to test/modify)
- Status events stream real-time progress
- Credibility scoring is extensible
- Semantic memory uses existing Qdrant infrastructure
- Response formatter handles all markdown edge cases

### For Deployment
- Run `docker compose up --build` to rebuild images
- Verify `.env` has new variables
- Check `docker compose ps` for all 10 services
- Monitor logs during first run: `docker compose logs -f`
- Test with curl before full deployment

---

## 📚 Documentation Index

| Document | Purpose | Audience |
|----------|---------|----------|
| `ENHANCEMENT_GUIDE.md` | Detailed reference | Developers, DevOps |
| `IMPLEMENTATION_SUMMARY.md` | High-level overview | Managers, QA |
| `QUICK_REFERENCE.md` | This guide | Everyone |

---

## ✅ Deployment Checklist

Before going live:

- [ ] All dependencies installed
- [ ] Docker images rebuilt
- [ ] `.env` updated with new variables
- [ ] All 10 services running
- [ ] Health endpoints responding
- [ ] Tool selection working
- [ ] Markdown rendering working
- [ ] Web search results appearing
- [ ] Comparison tables generating
- [ ] Agent status events streaming
- [ ] Sources showing credibility scores
- [ ] No asterisks in responses
- [ ] Context awareness working
- [ ] Logs checked for errors

---

## 🎓 Example Queries to Try

```
1. "What are COEP fees?" 
   → Simple query, tests basic retrieval

2. "Compare COEP and VJTI for CSE"
   → Tests comparison agent, table generation

3. "VJTI scholarship" 
   → May have conflicting data, tests consensus

4. "Hi" (after previous questions)
   → Tests semantic memory, context awareness

5. "Tell me about IIT Delhi admissions"
   → Tests web search if RAG has no data

6. "Tell me about RAIT CSE fees and placements"
   → Tests multi-criteria retrieval

7. "Which college has best placements?" 
   → Tests abstention (may need more specific query)

8. "COEP hostel facilities vs VJTI"
   → Tests comparison + facet extraction
```

---

## 🎉 You're All Set!

The Arambh chatbot is now **production-ready** with all enhancements implemented.

**Start with:**
1. Deploy using `docker compose up --build`
2. Test features with curl commands above
3. Verify in frontend UI
4. Check logs for any issues
5. Refer to `ENHANCEMENT_GUIDE.md` for details

---

**Questions?** Check `ENHANCEMENT_GUIDE.md` for detailed documentation.

**Need help?** Look at log output: `docker compose logs -f`

**Ready to customize?** Each agent in `ai-services/app/agents/` is independent and well-documented.

---

Generated: 2026-11-28
Version: 1.0 Final
Status: ✅ Ready for Production
