# Quick Fix Guide - Chatbot Issues

## Problem Summary

Your chatbot is giving generic responses like "I don't have enough information" because:

1. ❌ **Web search broken**: DuckDuckGo HTML scraping returns 0 results
2. ❌ **No data in Qdrant**: Only 1 document retrieved per query (need 50-100+)

**Result**: With 0-1 total sources, the LLM has nothing to work with → generic responses

---

## Quick Fix (5 minutes)

### Step 1: Set Up Tavily Web Search

```bash
# 1. Get FREE API key (1,000 searches/month)
#    Visit: https://tavily.com
#    Sign up → Copy API key

# 2. Add to .env file
cd /Users/kirannandi/Projects/arambh
echo "TAVILY_API_KEY=tvly-your-key-here" >> .env

# 3. Restart AI service
docker-compose restart ai-services
```

**Verify:**
```bash
docker-compose logs -f ai-services | grep -i tavily
# Should see: "Tavily search found 5 results"
```

---

### Step 2: Seed Test Data

```bash
cd /Users/kirannandi/Projects/arambh

# Run automated seed script
./scripts/seed_test_data.sh
```

This will:
- ✅ Login as admin
- ✅ Create 2 comprehensive college documents (VJIT, CBIT)
- ✅ Upload to backend
- ✅ Trigger AI ingestion
- ✅ Wait for Qdrant indexing

**Expected output:**
```
✅ Test data seeding complete!
VJIT Status: completed
CBIT Status: completed
```

**Verify data in Qdrant:**
```bash
curl http://localhost:6333/collections/arambh_docs | jq '.result.points_count'
# Should show: 100+ (not 1-5)
```

---

### Step 3: Test Chatbot

Open chat: http://localhost:3000/chat

**Enable web search toggle** (new icon in chat input)

Ask these questions:
1. ✅ "Tell me about VJIT college"
2. ✅ "What is the admission process for CBIT?"  
3. ✅ "Compare VJIT vs CBIT placements"
4. ✅ "What are the B.Tech fees at VJIT?"
5. ✅ "Which college has better infrastructure?"

**Expected behavior:**
- ✅ Detailed responses with specific numbers
- ✅ Citations to sources
- ✅ Comparison tables (for comparison queries)
- ✅ No more "I don't have enough information"

---

## Troubleshooting

### Script fails: "Login failed"

**Solution:** Set correct admin credentials

```bash
# Check current .env
grep -E "ADMIN|JWT" .env

# If no admin user exists, create one:
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@arambh.com",
    "password": "admin123",
    "full_name": "Admin User"
  }'

# Then run script with explicit credentials:
ADMIN_EMAIL=admin@arambh.com ADMIN_PASSWORD=admin123 ./scripts/seed_test_data.sh
```

### Tavily returns errors

**Check API key:**
```bash
grep TAVILY_API_KEY .env
# Should NOT be empty

# Test API key:
curl -X POST https://api.tavily.com/search \
  -H "Content-Type: application/json" \
  -d "{\"api_key\":\"$(grep TAVILY_API_KEY .env | cut -d'=' -f2)\",\"query\":\"test\",\"max_results\":1}"
```

**If 401 Unauthorized:** Get new key from https://tavily.com

### Documents uploaded but not in Qdrant

**Check AI service logs:**
```bash
docker-compose logs ai-services | grep -E "ingest|error|chunk"
```

**Manually trigger ingestion:**
```bash
# Get document IDs
curl http://localhost:8000/api/documents/ \
  -H "Authorization: Bearer $TOKEN" \
  | jq '.[] | {id: ._id, filename: .original_filename, status: .status}'

# Check if ingestion failed
docker-compose logs ai-services | tail -100
```

**Restart AI service:**
```bash
docker-compose restart ai-services
sleep 10
./scripts/seed_test_data.sh  # Re-run seed
```

---

## Detailed Guides

For more options and advanced setup:

- **Web Search Setup**: See `TAVILY_SETUP.md`
  - Alternative APIs (Brave Search)
  - Troubleshooting web search
  - Testing web search directly

- **Data Ingestion**: See `DATA_INGESTION.md`
  - Manual document upload via admin portal
  - Crawler setup for bulk ingestion
  - Creating custom test data
  - Verifying Qdrant collections

---

## Expected Results After Fix

### Before Fix
```
User: "Tell me about VJIT college"
Bot: "I'm sorry, but I don't have enough reliable information about VJIT college..."
```

Logs:
```
WARNING: Web search returned no results
INFO: Retrieved 1 RAG docs + 0 web docs = 1 merged
```

### After Fix
```
User: "Tell me about VJIT college"
Bot: "VJIT (Vidya Jyothi Institute of Technology) is a private engineering college in Hyderabad 
established in 1995. Here's comprehensive information:

**Location & Accreditation:**
- Located in Hyderabad, Telangana
- NAAC Grade: A+
- NIRF Ranking 2026: 189
- Affiliated with JNTUH

**Academic Programs:**
VJIT offers B.Tech programs in CSE, ECE, EEE, Mechanical, and Civil Engineering, 
along with M.Tech and MBA programs.

**Admission Process 2026-2027:**
- Entrance Exams: TS EAMCET / JEE Main
- Application Period: May 1 - June 30, 2026
- Eligibility: 60% in 10+2 with PCM

**Fee Structure:**
- B.Tech: ₹1,20,000 per year
- M.Tech: ₹80,000 per year
- MBA: ₹1,50,000 per year
- Hostel: ₹60,000 per year

**Placements 2025:**
- Placement Rate: 92%
- Highest Package: ₹45 LPA (Microsoft)
- Average Package: ₹8.5 LPA
- Top Recruiters: Microsoft, Amazon, TCS, Infosys, Wipro

**Infrastructure:**
- 20-acre campus with 100+ smart classrooms
- 50+ laboratories
- Library with 50,000+ books
- Separate hostels for boys and girls (800 capacity)

**Contact:**
- Website: www.vjit.ac.in
- Email: admissions@vjit.ac.in
- Phone: +91-40-2304-2758

---
Sources:
[1] VJIT Official Documentation (verified)
[2] VJIT Admission Brochure 2026-2027
[3] www.vjit.ac.in (web search)
```

Logs:
```
INFO: Tavily search found 5 results. Top scores: [0.95, 0.87, 0.82]
INFO: Retrieved 8 RAG docs + 5 web docs = 13 merged
INFO: Generated response with 13 sources
```

---

## Admin Portal Access

After seeding data, you can also:

1. **View uploaded documents**:
   - Login: http://localhost:3000/admin
   - Go to "Documents" or "Data Approval Queue"
   - See VJIT and CBIT documents with status "completed"

2. **Check analytics**:
   - Admin Dashboard shows document count
   - View ingestion success rate

3. **Upload more documents**:
   - Click "Upload Document"
   - Add PDFs, DOCX, TXT files
   - System auto-ingests to Qdrant

---

## Production Checklist

Before deploying to production:

- [ ] Get Tavily API key (or Brave Search API)
- [ ] Add `TAVILY_API_KEY` to production `.env`
- [ ] Run crawler to bulk-ingest college websites
- [ ] Upload official documents (brochures, notices)
- [ ] Set up periodic crawler runs (Celery beat)
- [ ] Test chatbot with 20+ real queries
- [ ] Monitor Qdrant storage (should grow to 10k+ points)
- [ ] Set up admin approval workflow for college-uploaded data
- [ ] Configure rate limiting for web search API

---

## Still Having Issues?

**Check system status:**
```bash
cd /Users/kirannandi/Projects/arambh

# All services running?
docker-compose ps

# Check logs:
docker-compose logs backend | tail -50
docker-compose logs ai-services | tail -50
docker-compose logs crawler | tail -50

# Test each service:
curl http://localhost:8000/api/health  # Backend
curl http://localhost:8001/health       # AI Service
curl http://localhost:6333/health       # Qdrant
curl http://localhost:6379/ping         # Redis (should return PONG)

# MongoDB:
docker exec -it arambh-mongodb-1 mongosh -u admin -p arambh_secret_change_me --eval "db.adminCommand('ping')"
```

**Nuclear option (complete restart):**
```bash
docker-compose down
docker-compose up -d
sleep 30
./scripts/seed_test_data.sh
```

---

## Summary

**Two fixes required:**

1. ✅ **Web search**: Set `TAVILY_API_KEY` in `.env` → Restart AI service
2. ✅ **Data**: Run `./scripts/seed_test_data.sh` → Wait 30 seconds

**Total time:** 5 minutes

**Result:** Chatbot gives detailed, accurate responses with citations ✨
