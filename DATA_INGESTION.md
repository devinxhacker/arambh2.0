# Data Ingestion Guide

## Problem
Qdrant collection `arambh_docs` has minimal data (only 1 doc per query), causing the chatbot to give generic "I don't have enough information" responses.

## Solution
You have **3 options** to populate Qdrant with college data:

---

## Option 1: Upload Documents Manually (Quickest)

### Step 1: Prepare Documents

Collect college documents in these formats:
- PDF (brochures, admission notices, placement reports)
- DOCX (announcements, policies)
- TXT (general information)
- CSV (fee structures, program lists)

### Step 2: Upload via API or Admin Portal

**Via Admin Portal (Easiest):**
1. Login as admin: http://localhost:3000/admin
2. Go to "Data Approval Queue" or "Documents" section
3. Click "Upload Document"
4. Fill in metadata:
   - College ID (optional)
   - College Name
   - Document Type (general, admission_notice, placement_report, etc.)
   - Admission Cycle (e.g., "2026-2027")
   - Source Type (official_notice, brochure, webpage)
   - Verification Status (unverified, verified, official)
5. Upload file

**Via cURL:**
```bash
# Login first to get token
TOKEN=$(curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@arambh.com","password":"your_password"}' \
  | jq -r '.access_token')

# Upload document
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@/path/to/VJIT_Brochure_2026.pdf" \
  -F "college_name=VJIT" \
  -F "document_type=brochure" \
  -F "admission_cycle=2026-2027" \
  -F "source_type=official_notice" \
  -F "verification_status=verified"
```

### Step 3: Verify Ingestion

Check document status:
```bash
curl -X GET "http://localhost:8000/api/documents/{doc_id}/status" \
  -H "Authorization: Bearer $TOKEN"
```

Expected response:
```json
{
  "status": "completed",
  "chunk_count": 42,
  "error": null
}
```

Check AI service logs:
```bash
docker-compose logs -f ai-services | grep -i "ingest\|chunk"
```

You should see:
```
INFO:app.rag.ingestion:Ingested document doc_123: 42 chunks stored in Qdrant
```

---

## Option 2: Run Crawler (Automated)

The crawler automatically scrapes college websites and ingests data.

### Step 1: Check Crawler Status

```bash
docker-compose ps crawler
```

If not running:
```bash
docker-compose up -d crawler
```

### Step 2: Trigger Crawl via API

**Crawl a single college:**
```bash
curl -X POST http://localhost:8002/crawl \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.vjit.ac.in",
    "college_id": "vjit_hyd",
    "max_depth": 3,
    "max_pages": 100
  }'
```

Response:
```json
{
  "job_id": "crawl_abc123",
  "status": "started",
  "url": "https://www.vjit.ac.in"
}
```

**Check crawl status:**
```bash
curl http://localhost:8002/status/crawl_abc123
```

### Step 3: Crawl Multiple Colleges

Create a script `crawl_colleges.sh`:
```bash
#!/bin/bash

COLLEGES=(
  "https://www.vjit.ac.in|vjit_hyd"
  "https://www.cbit.ac.in|cbit_hyd"
  "https://www.griet.ac.in|griet_hyd"
)

for entry in "${COLLEGES[@]}"; do
  IFS='|' read -r url college_id <<< "$entry"
  echo "Crawling $college_id..."
  curl -X POST http://localhost:8002/crawl \
    -H "Content-Type: application/json" \
    -d "{\"url\":\"$url\",\"college_id\":\"$college_id\",\"max_depth\":2,\"max_pages\":50}"
  sleep 5
done
```

Run:
```bash
chmod +x crawl_colleges.sh
./crawl_colleges.sh
```

### Step 4: Monitor Progress

```bash
docker-compose logs -f crawler | grep -i "crawl\|page"
docker-compose logs -f ai-services | grep -i "ingest"
```

---

## Option 3: Seed with Sample Data (Testing)

For quick testing, create sample documents:

### Create Test Documents

```bash
mkdir -p /tmp/arambh_test_data
cd /tmp/arambh_test_data

# VJIT Overview
cat > vjit_overview.txt << 'EOF'
VJIT (Vidya Jyothi Institute of Technology) Overview

Location: Hyderabad, Telangana
Established: 1995
Affiliation: JNTUH (Jawaharlal Nehru Technological University)
NAAC Grade: A+
NIRF Ranking 2026: 189

Programs Offered:
- B.Tech (CSE, ECE, EEE, Mech, Civil)
- M.Tech (CSE, VLSI, Power Systems)
- MBA

Admission Process:
- Entrance Exam: EAMCET / JEE Main
- Application Period: May-June 2026
- Counseling: July-August 2026

Fees (2026-2027):
- B.Tech: ₹1,20,000 per year
- M.Tech: ₹80,000 per year
- MBA: ₹1,50,000 per year

Placements 2025:
- Highest Package: ₹45 LPA (Microsoft)
- Average Package: ₹8.5 LPA
- Top Recruiters: Microsoft, Amazon, TCS, Infosys, Wipro
- Placement Rate: 92%

Contact:
- Website: www.vjit.ac.in
- Email: admissions@vjit.ac.in
- Phone: +91-40-2304-2758
EOF

# CBIT Overview
cat > cbit_overview.txt << 'EOF'
CBIT (Chaitanya Bharathi Institute of Technology) Overview

Location: Hyderabad, Telangana
Established: 1979
Affiliation: JNTUH (Autonomous)
NAAC Grade: A++
NIRF Ranking 2026: 142

Programs Offered:
- B.Tech (CSE, IT, ECE, EEE, Mech, Civil, Chemical)
- M.Tech (12 specializations)
- MBA, MCA

Admission Process:
- Entrance Exam: EAMCET / JEE Main
- Application Deadline: June 15, 2026
- Counseling: July 2026

Fees (2026-2027):
- B.Tech: ₹1,35,000 per year
- M.Tech: ₹90,000 per year
- MBA: ₹1,80,000 per year

Placements 2025:
- Highest Package: ₹52 LPA (Google)
- Average Package: ₹10.2 LPA
- Top Recruiters: Google, Amazon, Deloitte, Accenture, Goldman Sachs
- Placement Rate: 95%

Contact:
- Website: www.cbit.ac.in
- Email: principal@cbit.ac.in
- Phone: +91-40-2415-1600
EOF

```

### Upload Test Documents

```bash
cd /tmp/arambh_test_data

# Get admin token
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@arambh.com","password":"your_password"}' \
  | jq -r '.access_token')

# Upload VJIT data
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@vjit_overview.txt" \
  -F "college_name=VJIT" \
  -F "document_type=general" \
  -F "admission_cycle=2026-2027" \
  -F "source_type=official_notice" \
  -F "verification_status=verified"

# Upload CBIT data
curl -X POST http://localhost:8000/api/documents/upload \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@cbit_overview.txt" \
  -F "college_name=CBIT" \
  -F "document_type=general" \
  -F "admission_cycle=2026-2027" \
  -F "source_type=official_notice" \
  -F "verification_status=verified"
```

---

## Verification

### Check Qdrant Data

**Via Docker:**
```bash
docker exec -it arambh-qdrant-1 sh
# Inside container:
wget -qO- http://localhost:6333/collections/arambh_docs
```

**Via API:**
```bash
curl http://localhost:6333/collections/arambh_docs
```

Expected response:
```json
{
  "result": {
    "status": "green",
    "points_count": 150,  // Should be > 0
    "vectors_count": 150
  }
}
```

### Test Chatbot

Ask questions:
1. "Tell me about VJIT college"
2. "What is the admission process for CBIT?"
3. "Compare VJIT vs CBIT placements"
4. "What are the B.Tech fees at VJIT?"

Check logs:
```bash
docker-compose logs -f ai-services | grep -i "retrieved"
```

You should see:
```
INFO:app.agents.rag_agent_enhanced:Retrieved 5 RAG docs + 3 web docs = 8 merged
```

Instead of:
```
INFO:app.agents.rag_agent_enhanced:Retrieved 1 RAG docs + 0 web docs = 1 merged
```

---

## Troubleshooting

### No chunks stored in Qdrant

**Check AI service ingestion endpoint:**
```bash
docker-compose logs ai-services | grep -i "ingest\|error"
```

**Manually trigger ingestion:**
```bash
curl -X POST http://localhost:8001/ai/ingest \
  -H "Content-Type: application/json" \
  -d '{
    "document_id": "test_123",
    "file_path": "/path/to/document.pdf",
    "college_name": "VJIT",
    "document_type": "general"
  }'
```

### Crawler not working

**Check crawler logs:**
```bash
docker-compose logs crawler | grep -i "error\|fail"
```

**Restart crawler:**
```bash
docker-compose restart crawler
```

### Documents uploaded but not searchable

**Check Qdrant connection:**
```bash
curl http://localhost:6333/health
```

**Verify embedding service:**
```bash
docker-compose logs ai-services | grep -i "embedding"
```

---

## Recommended Approach

**For Testing:**
1. ✅ Use Option 3 (sample data) first to verify system works
2. ✅ Test chatbot with sample queries
3. ✅ Check Qdrant has data

**For Production:**
1. ✅ Use Option 2 (crawler) to bulk-load college websites
2. ✅ Use Option 1 (manual upload) for official documents (brochures, notices)
3. ✅ Set up periodic crawler runs (Celery beat) for auto-updates

---

## Next Steps

After data is loaded:
1. ✅ Set up Tavily API for web search (see `TAVILY_SETUP.md`)
2. ✅ Test chatbot with real queries
3. ✅ Monitor RAG retrieval quality
4. ✅ Add more colleges via crawler
5. ✅ Set up admin approval workflow for college-uploaded data
