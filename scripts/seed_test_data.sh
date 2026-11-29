#!/bin/bash

# Seed Test Data Script
# Quickly populate Qdrant with sample college data for testing

set -e

BACKEND_URL=${BACKEND_URL:-http://localhost:8000}
ADMIN_EMAIL=${ADMIN_EMAIL:-admin@arambh.com}
ADMIN_PASSWORD=${ADMIN_PASSWORD:-admin123}

echo "============================================"
echo "Arambh Test Data Seeding Script"
echo "============================================"
echo

# Check if services are running
echo "[1/5] Checking services..."
if ! curl -s "$BACKEND_URL/api/health" > /dev/null; then
  echo "❌ Backend not running at $BACKEND_URL"
  echo "Run: make dev or docker-compose up -d"
  exit 1
fi
echo "✅ Backend running"

# Login as admin
echo
echo "[2/5] Logging in as admin..."
TOKEN=$(curl -s -X POST "$BACKEND_URL/api/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$ADMIN_EMAIL\",\"password\":\"$ADMIN_PASSWORD\"}" \
  | jq -r '.access_token')

if [ "$TOKEN" == "null" ] || [ -z "$TOKEN" ]; then
  echo "❌ Login failed. Check credentials in .env or set ADMIN_EMAIL and ADMIN_PASSWORD"
  exit 1
fi
echo "✅ Logged in successfully"

# Create temp directory
TEMP_DIR=$(mktemp -d)
cd "$TEMP_DIR"
echo
echo "[3/5] Creating test documents in $TEMP_DIR..."

# VJIT Overview
cat > vjit_overview.txt << 'EOF'
VJIT (Vidya Jyothi Institute of Technology) - Complete Information

Location: Hyderabad, Telangana, India
Established: 1995
Affiliation: JNTUH (Jawaharlal Nehru Technological University Hyderabad)
Accreditation: NAAC Grade A+, NBA Accredited
NIRF Ranking 2026: 189
Type: Private Engineering College

Academic Programs:
1. B.Tech Programs (4 years):
   - Computer Science and Engineering (CSE)
   - Electronics and Communication Engineering (ECE)
   - Electrical and Electronics Engineering (EEE)
   - Mechanical Engineering (Mech)
   - Civil Engineering

2. M.Tech Programs (2 years):
   - Computer Science and Engineering
   - VLSI Design
   - Power Systems

3. MBA Program (2 years)
   - Finance, Marketing, HR specializations

Admission Process 2026-2027:
- Entrance Exams Accepted: TS EAMCET, JEE Main
- Application Period: May 1 - June 30, 2026
- Counseling Dates: July 15 - August 15, 2026
- Eligibility: 60% in 10+2 with PCM (Physics, Chemistry, Mathematics)
- Seats Available: 1,200 (B.Tech), 180 (M.Tech), 120 (MBA)

Fee Structure 2026-2027:
- B.Tech: ₹1,20,000 per year (excluding hostel)
- M.Tech: ₹80,000 per year
- MBA: ₹1,50,000 per year
- Hostel Fees: ₹60,000 per year (AC: ₹80,000)
- One-time Registration: ₹10,000

Scholarships Available:
- Merit-based: Up to 100% fee waiver for EAMCET rank < 1000
- Reserved Categories: SC/ST/OBC fee reimbursement via government
- Sports Quota: 25% fee waiver for state/national level players

Placements 2025:
- Companies Visited: 150+
- Students Placed: 1,100 out of 1,200 (92% placement rate)
- Highest Package: ₹45 LPA (Microsoft)
- Average Package: ₹8.5 LPA
- Median Package: ₹6.2 LPA
- Top Recruiters: Microsoft, Amazon, TCS, Infosys, Wipro, Accenture, Cognizant

Sector-wise Placements:
- IT/Software: 65%
- Core Engineering: 15%
- Consulting: 10%
- Finance/Banking: 5%
- Others: 5%

Top Recruiting Companies 2025:
1. Microsoft - ₹45 LPA (3 students)
2. Amazon - ₹32 LPA (8 students)
3. Google - ₹28 LPA (2 students)
4. Goldman Sachs - ₹25 LPA (5 students)
5. TCS - ₹7-9 LPA (200+ students)

Infrastructure:
- Campus Area: 20 acres
- Classrooms: 100+ smart classrooms with AC
- Labs: 50+ well-equipped labs
- Library: 50,000+ books, digital library access
- Hostels: Separate boys and girls hostels (capacity: 800)
- Sports: Football, cricket, basketball courts, indoor games
- Wi-Fi: Campus-wide high-speed internet

Faculty:
- Total Faculty: 180+
- PhD Holders: 45%
- Average Experience: 12 years
- Student-Faculty Ratio: 15:1

Research & Innovation:
- Research Papers Published: 150+ (2025)
- Patents Filed: 12
- Innovation Lab: Equipped with latest tools
- Industry Collaborations: 20+ MoUs with companies

Campus Life:
- Technical Clubs: Coding club, Robotics club, AI/ML club
- Cultural Events: Annual fest "Abhiyanth" (3-day event)
- Student Strength: 5,000+ students
- Diversity: Students from 15+ states

Contact Information:
- Website: www.vjit.ac.in
- Email: admissions@vjit.ac.in
- Phone: +91-40-2304-2758, +91-40-2304-2759
- Address: Aziznagar Gate, Hyderabad-Kandukur Road, R.R Dist., Hyderabad - 501301

Important Dates 2026-2027:
- Application Opens: May 1, 2026
- Application Deadline: June 30, 2026
- Entrance Exam: July 1-15, 2026 (EAMCET)
- Counseling: July 20 - August 10, 2026
- Classes Begin: August 20, 2026

Hostel Facilities:
- Accommodation Type: 2-seater, 3-seater, 4-seater rooms
- Mess: Vegetarian and Non-vegetarian options
- Security: 24/7 security with CCTV surveillance
- Medical: On-campus health center
- Laundry: Available within hostel premises

Alumni Network:
- Alumni Count: 15,000+
- Notable Alumni: Working in Microsoft, Google, Amazon, NASA
- Alumni Association: Active with regular meetups

Accreditations & Rankings:
- NAAC: A+ Grade (2024)
- NBA: Accredited programs (CSE, ECE, Mech)
- NIRF 2026: Rank 189 (Engineering)
- Outlook India: Top 150 Engineering Colleges
EOF

# CBIT Overview  
cat > cbit_overview.txt << 'EOF'
CBIT (Chaitanya Bharathi Institute of Technology) - Complete Information

Location: Hyderabad, Telangana, India
Established: 1979
Affiliation: JNTUH (Autonomous since 2002)
Accreditation: NAAC Grade A++, NBA Accredited
NIRF Ranking 2026: 142
Type: Private Engineering College (Autonomous)

Academic Programs:
1. B.Tech Programs (4 years):
   - Computer Science and Engineering (CSE)
   - Information Technology (IT)
   - Electronics and Communication Engineering (ECE)
   - Electrical and Electronics Engineering (EEE)
   - Mechanical Engineering
   - Civil Engineering
   - Chemical Engineering
   - Computer Science and Engineering (AI & ML)
   - Computer Science and Engineering (Data Science)

2. M.Tech Programs (2 years):
   - 12 specializations across CSE, ECE, EEE, Mech, Civil

3. MBA Program (2 years)
4. MCA Program (2 years)

Admission Process 2026-2027:
- Entrance Exams: TS EAMCET (primary), JEE Main (accepted)
- Application Period: May 1 - June 15, 2026
- Counseling: July 10 - August 5, 2026
- Eligibility: 60% in 10+2 with PCM
- Seats: 1,560 (B.Tech), 240 (M.Tech), 180 (MBA)

Fee Structure 2026-2027:
- B.Tech: ₹1,35,000 per year
- M.Tech: ₹90,000 per year
- MBA: ₹1,80,000 per year
- MCA: ₹70,000 per year
- Hostel: ₹70,000 per year (with AC: ₹95,000)
- Registration Fee: ₹15,000 (one-time)

Scholarships:
- Merit Scholarships: Up to 100% for EAMCET rank < 500
- Economically Weaker Sections: 50% fee concession
- Sports Excellence: 30% fee waiver
- Girl Students: Additional 10% fee concession

Placements 2025:
- Companies Participated: 200+
- Students Placed: 1,480 out of 1,560 (95% placement rate)
- Highest CTC: ₹52 LPA (Google)
- Average CTC: ₹10.2 LPA
- Median CTC: ₹8 LPA

Top Recruiters 2025:
1. Google - ₹52 LPA (5 students)
2. Microsoft - ₹48 LPA (7 students)
3. Amazon - ₹35 LPA (12 students)
4. Goldman Sachs - ₹30 LPA (8 students)
5. Deloitte - ₹15-18 LPA (40 students)
6. Accenture - ₹8-12 LPA (120 students)
7. TCS - ₹7-9 LPA (250+ students)

Branch-wise Placements:
- CSE: 98% (Avg: ₹12 LPA)
- IT: 97% (Avg: ₹11.5 LPA)
- ECE: 92% (Avg: ₹8.5 LPA)
- EEE: 88% (Avg: ₹7.8 LPA)
- Mech: 85% (Avg: ₹7 LPA)
- Civil: 80% (Avg: ₹6.5 LPA)

Infrastructure:
- Campus Size: 68 acres (green campus)
- Buildings: 15 academic blocks
- Classrooms: 150+ AC smart classrooms
- Laboratories: 80+ advanced labs
- Library: Central library with 1 lakh+ books, e-journals
- Hostels: 4 hostels (boys: 2, girls: 2) - capacity 1,200
- Auditorium: 2,000-seater air-conditioned auditorium
- Sports Complex: Olympic-size swimming pool, indoor stadium
- Canteen: 3 canteens serving multi-cuisine food

Faculty Excellence:
- Total Faculty: 320+
- PhD Holders: 60%
- Average Experience: 15 years
- Student-Faculty Ratio: 12:1
- Awards: 15+ faculty with national awards

Research:
- Annual Research Publications: 250+
- Patents: 25+ filed (2025)
- Research Centers: 8 centers of excellence
- Funded Projects: ₹10 crore+ research funding
- Industry Partnerships: 35+ MoUs

Campus Activities:
- Technical Clubs: 15+ (Robotics, AI, Blockchain, IoT)
- Cultural Fest: "Surabhi" - Annual cultural fest (4 days)
- Technical Fest: "Sudhee" - Technical symposium
- Student Chapters: IEEE, CSI, SAE, ACM
- NSS & NCC: Active social service wings

International Collaborations:
- Partner Universities: 12 universities across USA, UK, Germany
- Student Exchange Programs: Available for top performers
- International Internships: Facilitated by college

Alumni Success:
- Alumni Network: 25,000+ across globe
- Notable Alumni: CEOs, CTOs at Fortune 500 companies
- Alumni in USA: 2,000+
- Alumni Support: Active mentorship and placement assistance

Rankings & Accreditations:
- NIRF 2026: Rank 142 (Engineering)
- India Today: Top 100 Engineering Colleges (Rank 78)
- The Week: Top 150 Colleges
- NBA: 7 programs accredited
- NAAC: A++ Grade (3.6/4.0)

Admission Requirements:
- 10+2: Minimum 60% (55% for reserved categories)
- Entrance: EAMCET rank < 25,000 (general category)
- Age Limit: Maximum 25 years as on December 31, 2026

Contact Details:
- Website: www.cbit.ac.in
- Email: principal@cbit.ac.in, admissions@cbit.ac.in
- Phone: +91-40-2415-1600, +91-40-2415-1700
- Address: Gandipet Road, Kokapet, Hyderabad - 500075

Key Deadlines 2026:
- Online Application: May 1 - June 15, 2026
- Document Verification: June 20 - June 30, 2026
- Counseling Phase 1: July 10-20, 2026
- Counseling Phase 2: July 25 - August 5, 2026
- Academic Year Starts: August 15, 2026

Hostel Information:
- Total Capacity: 1,200 students
- Room Types: Single, double, triple occupancy
- Facilities: Wi-Fi, 24/7 power backup, study rooms
- Mess: Pure veg, non-veg options (all meals included)
- Recreation: TV room, indoor games, gym
- Warden: Resident warden in each hostel

Campus Connectivity:
- Distance from Airport: 25 km (Rajiv Gandhi International Airport)
- Distance from Railway Station: 18 km (Secunderabad)
- Public Transport: Regular buses from major areas
- College Bus: 50+ routes covering entire Hyderabad

Special Features:
- Autonomous Status: Own curriculum and faster syllabus updates
- Industry Tie-ups: Internship opportunities with 50+ companies
- Entrepreneurship Cell: Support for student startups
- Innovation Lab: Funded by DST, Government of India
- Green Campus: Solar panels, rainwater harvesting, waste management
EOF

echo "✅ Created 2 test documents"

# Upload documents
echo
echo "[4/5] Uploading documents to backend..."

VJIT_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/documents/upload" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@vjit_overview.txt" \
  -F "college_name=VJIT" \
  -F "college_id=vjit_hyd" \
  -F "document_type=general" \
  -F "admission_cycle=2026-2027" \
  -F "source_type=official_notice" \
  -F "verification_status=verified")

CBIT_RESPONSE=$(curl -s -X POST "$BACKEND_URL/api/documents/upload" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@cbit_overview.txt" \
  -F "college_name=CBIT" \
  -F "college_id=cbit_hyd" \
  -F "document_type=general" \
  -F "admission_cycle=2026-2027" \
  -F "source_type=official_notice" \
  -F "verification_status=verified")

VJIT_DOC_ID=$(echo "$VJIT_RESPONSE" | jq -r '.document_id')
CBIT_DOC_ID=$(echo "$CBIT_RESPONSE" | jq -r '.document_id')

echo "✅ Uploaded VJIT document (ID: $VJIT_DOC_ID)"
echo "✅ Uploaded CBIT document (ID: $CBIT_DOC_ID)"

# Wait for ingestion
echo
echo "[5/5] Waiting for AI ingestion to complete (30 seconds)..."
sleep 30

# Check status
echo
echo "Checking ingestion status..."
VJIT_STATUS=$(curl -s "$BACKEND_URL/api/documents/$VJIT_DOC_ID/status" \
  -H "Authorization: Bearer $TOKEN" | jq -r '.status')
CBIT_STATUS=$(curl -s "$BACKEND_URL/api/documents/$CBIT_DOC_ID/status" \
  -H "Authorization: Bearer $TOKEN" | jq -r '.status')

echo "VJIT Status: $VJIT_STATUS"
echo "CBIT Status: $CBIT_STATUS"

# Cleanup
rm -rf "$TEMP_DIR"

echo
echo "============================================"
echo "✅ Test data seeding complete!"
echo "============================================"
echo
echo "Now test your chatbot with these queries:"
echo "  1. Tell me about VJIT college"
echo "  2. What is the admission process for CBIT?"
echo "  3. Compare VJIT vs CBIT placements"
echo "  4. What are the B.Tech fees at VJIT?"
echo "  5. Which college has better placements?"
echo
echo "Check Qdrant collection:"
echo "  curl http://localhost:6333/collections/arambh_docs"
echo
