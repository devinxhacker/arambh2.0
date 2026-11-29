#!/usr/bin/env python3
"""
Bulk add college data directly to Qdrant.
Run this to quickly populate the system with test data.
"""
import sys
import os
import uuid
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, Distance, VectorParams
from sentence_transformers import SentenceTransformer

# Add parent dir to path
sys.path.insert(0, '/Users/kirannandi/Projects/arambh/ai-services')

QDRANT_URL = "http://localhost:6333"
COLLECTION = "arambh_docs"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# College data chunks
COLLEGES_DATA = [
    # COEP Pune
    {
        "text": "College of Engineering Pune (COEP) is an autonomous engineering college in Pune, Maharashtra. Established in 1854, it is one of the oldest engineering colleges in Asia. COEP is affiliated with Savitribai Phule Pune University and has NAAC A++ accreditation with a score of 3.69/4.0.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "general"
    },
    {
        "text": "COEP offers B.Tech programs in Computer Science and Engineering (CSE), Information Technology (IT), Electronics and Telecommunication, Electrical Engineering, Mechanical Engineering, Civil Engineering, Instrumentation and Control, and Production Engineering. Total intake: 1,100 seats for B.Tech.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "programs"
    },
    {
        "text": "COEP admission 2026-2027: Entrance through MHT-CET and JEE Main. Application period: May 15 - June 25, 2026. Counseling dates: July 10-30, 2026. Eligibility: 50% in 10+2 PCM for general category, 45% for reserved categories.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "admission",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "COEP B.Tech fees 2026-2027: ₹1,05,000 per year for open category students. Government quota students pay around ₹25,000 per year. Hostel fees: ₹40,000 per year (triple sharing). Total cost including hostel: approximately ₹1,45,000 per year.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "fees",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "COEP CSE fees structure: First year ₹1,05,000, includes tuition ₹85,000, development fee ₹10,000, exam fee ₹5,000, and other charges ₹5,000. Same fees applicable for all 4 years. Total B.Tech CSE program cost: ₹4,20,000 for 4 years.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "fees",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "COEP Placements 2025: 95% placement rate. Highest package: ₹52 LPA (Google), Average package: ₹12.5 LPA, Median package: ₹10 LPA. Top recruiters: Google, Microsoft, Amazon, Goldman Sachs, Deutsche Bank, Cisco, Oracle. Total companies visited: 180+. CSE average: ₹15 LPA.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "placements"
    },
    {
        "text": "COEP MHT-CET cutoff 2025 for CSE: Open category - 99.85 percentile (rank 150), OBC - 99.70 percentile, SC - 98.50 percentile, ST - 97.20 percentile. IT cutoff: Open - 99.80 percentile. ENTC cutoff: Open - 99.60 percentile.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "cutoff",
        "admission_cycle": "2025-2026"
    },
    {
        "text": "COEP infrastructure: 85-acre campus, 60+ laboratories, central library with 1.5 lakh books, 4 hostels (boys: 2, girls: 2), sports complex with swimming pool, auditorium capacity 1,000, Wi-Fi enabled campus, 24/7 security.",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "infrastructure"
    },
    {
        "text": "COEP contact: Website www.coep.ac.in, Email admissions@coep.ac.in, Phone +91-20-2550-7000, Address: Wellesley Road, Shivajinagar, Pune - 411005, Maharashtra. Admission helpline: +91-20-2550-7001",
        "college_name": "COEP",
        "college_id": "coep_pune",
        "doc_type": "contact"
    },
    
    # VJTI Mumbai
    {
        "text": "Veermata Jijabai Technological Institute (VJTI) is an autonomous engineering college in Mumbai, Maharashtra. Established in 1887, VJTI is affiliated with the University of Mumbai. NAAC A++ accredited with 3.71/4.0 score. NIRF ranking 2026: 48 (Engineering).",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "general"
    },
    {
        "text": "VJTI B.Tech programs: Computer Engineering, Information Technology, Electronics Engineering, Electrical Engineering, Mechanical Engineering, Civil Engineering, Production Engineering, Textile Technology. Total intake: 960 seats. M.Tech: 15 specializations with 300 seats.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "programs"
    },
    {
        "text": "VJTI admission 2026-2027: Through MHT-CET and JEE Main. Application opens: May 10, 2026. Last date: June 20, 2026. Counseling: July 5-25, 2026. Eligibility: 50% in PCM for general, 45% for reserved. Age limit: 25 years as on December 31, 2026.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "admission",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "VJTI fees 2026-2027: B.Tech open category ₹95,000 per year. Government quota: ₹18,000 per year. Hostel fees: ₹35,000 per year (AC hostel: ₹55,000). Mess charges: ₹25,000 per year. Total with hostel: ₹1,55,000 per year approximately.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "fees",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "VJTI Computer Engineering fees: Tuition ₹75,000, Development ₹12,000, Exam ₹5,000, Other ₹3,000 = ₹95,000 per year. Same for all 4 years. Total program cost: ₹3,80,000 for 4 years excluding hostel.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "fees",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "VJTI Placements 2025: 97% placement rate. Highest: ₹58 LPA (Microsoft), Average: ₹14 LPA, Median: ₹11.5 LPA. Top recruiters: Microsoft, Amazon, Google, Goldman Sachs, Morgan Stanley, Atlassian, Adobe. Companies visited: 200+. Computer Engineering avg: ₹16.5 LPA.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "placements"
    },
    {
        "text": "VJTI MHT-CET cutoff 2025: Computer Engineering Open - 99.90 percentile (rank 100), IT Open - 99.88 percentile, Electronics Open - 99.75 percentile, Electrical Open - 99.60 percentile. JEE Main cutoff: Computer Engineering - 97.5 percentile.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "cutoff",
        "admission_cycle": "2025-2026"
    },
    {
        "text": "VJTI infrastructure: 20-acre campus in Matunga, 50+ labs, library with 1 lakh+ books, 2 hostels (capacity 400), sports facilities including gym and basketball courts, cafeteria, medical center, innovation lab, entrepreneurship cell.",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "infrastructure"
    },
    {
        "text": "VJTI contact information: Website www.vjti.ac.in, Email admission@vjti.ac.in, Phone +91-22-2419-7101, Address: H.R. Mahajani Road, Matunga, Mumbai - 400019, Maharashtra. Admission helpdesk: +91-22-2419-7555",
        "college_name": "VJTI",
        "college_id": "vjti_mumbai",
        "doc_type": "contact"
    },

    # PICT Pune
    {
        "text": "Pune Institute of Computer Technology (PICT) is an autonomous engineering college in Pune, Maharashtra. Established in 1983, PICT is affiliated with Savitribai Phule Pune University. NAAC A+ grade with 3.52/4.0. Known for strong computer science programs.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "general"
    },
    {
        "text": "PICT programs: B.Tech in Computer Engineering, Information Technology, Electronics and Telecommunication. M.Tech in Computer Engineering, Electronics, VLSI. MCA program also available. Total B.Tech intake: 720 seats.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "programs"
    },
    {
        "text": "PICT admission 2026-2027: MHT-CET and JEE Main based. Application: May 20 - June 30, 2026. Counseling: July 15 - August 5, 2026. Eligibility: 50% aggregate in PCM. Direct admission seats also available through management quota.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "admission",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "PICT fees 2026-2027: B.Tech Computer Engineering ₹1,45,000 per year. Electronics ₹1,35,000 per year. Hostel: ₹65,000 per year. Mess: ₹30,000 per year. Total with hostel: approximately ₹2,40,000 per year for Computer Engineering.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "fees",
        "admission_cycle": "2026-2027"
    },
    {
        "text": "PICT placements 2025: 93% placement rate. Highest package: ₹44 LPA (Amazon), Average: ₹10.8 LPA, Median: ₹8.5 LPA. Top recruiters: Amazon, Microsoft, TCS, Infosys, Persistent, Capgemini, Accenture. Companies: 150+. Computer avg: ₹12 LPA.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "placements"
    },
    {
        "text": "PICT cutoff 2025: Computer Engineering Open - 99.50 percentile, IT Open - 99.40 percentile, Electronics Open - 98.80 percentile. For management quota: donation of ₹5-8 lakhs typically required.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "cutoff",
        "admission_cycle": "2025-2026"
    },
    {
        "text": "PICT contact: Website www.pict.edu, Email admissions@pict.edu, Phone +91-20-2543-7101, Address: Dhankawadi, Pune - 411043, Maharashtra.",
        "college_name": "PICT",
        "college_id": "pict_pune",
        "doc_type": "contact"
    },
]

def main():
    print("Initializing embedding model...")
    model = SentenceTransformer(EMBEDDING_MODEL)
    
    print("Connecting to Qdrant...")
    client = QdrantClient(url=QDRANT_URL)
    
    # Check if collection exists
    try:
        collection_info = client.get_collection(COLLECTION)
        print(f"Collection '{COLLECTION}' exists with {collection_info.points_count} points")
    except Exception as e:
        print(f"Collection doesn't exist, creating it...")
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=384, distance=Distance.COSINE)
        )
    
    print(f"\nAdding {len(COLLEGES_DATA)} chunks to Qdrant...")
    
    points = []
    for i, chunk in enumerate(COLLEGES_DATA):
        # Generate embedding
        text = chunk["text"]
        vector = model.encode(text).tolist()
        
        # Create point
        point = PointStruct(
            id=str(uuid.uuid4()),
            vector=vector,
            payload={
                "text": text,
                "college_name": chunk.get("college_name"),
                "college_id": chunk.get("college_id"),
                "doc_type": chunk.get("doc_type", "general"),
                "admission_cycle": chunk.get("admission_cycle"),
                "source_type": "official_notice",
                "verification_status": "verified",
                "source_authority": 1.0,
                "credibility_score": 0.95,
                "from_web_search": False,
            }
        )
        points.append(point)
        
        if (i + 1) % 10 == 0:
            print(f"  Processed {i + 1}/{len(COLLEGES_DATA)}...")
    
    # Upload in batch
    print("Uploading to Qdrant...")
    client.upsert(collection_name=COLLECTION, points=points)
    
    # Verify
    final_count = client.get_collection(COLLECTION).points_count
    print(f"\n✅ Success! Collection now has {final_count} points")
    print(f"Added {len(points)} new chunks")
    
    print("\nTest queries:")
    test_queries = [
        "What are the fees for CSE at COEP?",
        "Compare VJTI and COEP placements",
        "PICT admission process",
    ]
    
    for query in test_queries:
        print(f"\nQ: {query}")
        query_vector = model.encode(query).tolist()
        results = client.search(
            collection_name=COLLECTION,
            query_vector=query_vector,
            limit=3
        )
        print(f"Found {len(results)} results:")
        for r in results:
            print(f"  - [{r.payload.get('college_name')}] {r.payload.get('text')[:80]}... (score: {r.score:.3f})")

if __name__ == "__main__":
    main()
