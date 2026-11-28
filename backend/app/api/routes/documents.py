"""Document upload and management routes.

Stage 1 enhancement: upload endpoint now accepts temporal metadata fields
(admission_cycle, effective_date, expiry_date, published_date, source_type,
verification_status) and passes them to the AI ingestion service so every
chunk stored in Qdrant carries the full temporal context needed for Stage 2
retrieval and Stage 3 conflict detection.
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from typing import Optional
import os, shutil, uuid, httpx
from datetime import datetime
from app.core.security import get_current_user, get_current_admin
from app.core.config import settings
from app.core.database import get_collection
from bson import ObjectId

router = APIRouter()


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    college_id: Optional[str] = Form(None),
    college_name: Optional[str] = Form(None),
    document_type: str = Form("general"),
    # Stage 1: Temporal metadata fields
    admission_cycle: Optional[str] = Form(None),
    effective_date: Optional[str] = Form(None),
    expiry_date: Optional[str] = Form(None),
    published_date: Optional[str] = Form(None),
    source_type: str = Form("general"),            # official_notice|brochure|webpage|general
    verification_status: str = Form("unverified"),
    current_user=Depends(get_current_admin)
):
    """Upload a document and trigger async ingestion.

    Stage 1: temporal metadata is stored on the document record and forwarded
    to the AI ingestion service for per-chunk tagging in Qdrant.
    """
    ext = file.filename.split(".")[-1].lower()
    if ext not in settings.get_allowed_file_types():
        raise HTTPException(status_code=400, detail=f"File type .{ext} not allowed")
    if file.size and file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    unique_name = f"{uuid.uuid4()}.{ext}"
    file_path = os.path.join(settings.UPLOAD_DIR, unique_name)

    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    doc = {
        "filename": unique_name,
        "original_filename": file.filename,
        "file_type": ext,
        "file_size": os.path.getsize(file_path),
        "college_id": college_id,
        "college_name": college_name,
        "document_type": document_type,
        "status": "pending",
        "uploaded_by": str(current_user["_id"]),
        "file_path": file_path,
        "created_at": datetime.utcnow(),
        # Stage 1: store temporal metadata on the document record
        "temporal_metadata": {
            "admission_cycle": admission_cycle,
            "effective_date": effective_date,
            "expiry_date": expiry_date,
            "published_date": published_date or datetime.utcnow().strftime("%Y-%m-%d"),
            "source_type": source_type,
            "verification_status": verification_status,
        },
    }
    col = get_collection("documents")
    result = await col.insert_one(doc)
    doc_id = str(result.inserted_id)

    # Trigger AI ingestion asynchronously — forward temporal metadata
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            await client.post(
                f"{settings.AI_SERVICE_URL}/ai/ingest",
                json={
                    "document_id": doc_id,
                    "file_path": file_path,
                    "college_id": college_id,
                    "college_name": college_name,
                    "document_type": document_type,
                    # Stage 1: temporal metadata
                    "admission_cycle": admission_cycle,
                    "effective_date": effective_date,
                    "expiry_date": expiry_date,
                    "published_date": published_date,
                    "source_type": source_type,
                    "verification_status": verification_status,
                }
            )
    except Exception:
        pass  # Background retry expected

    return {
        "document_id": doc_id,
        "status": "pending",
        "message": "Upload successful, indexing started",
        "admission_cycle": admission_cycle,
        "source_type": source_type,
    }


@router.get("/")
async def list_documents(current_user=Depends(get_current_admin)):
    col = get_collection("documents")
    cursor = col.find({}).sort("created_at", -1).limit(50)
    docs = []
    async for doc in cursor:
        doc["_id"] = str(doc["_id"])
        docs.append(doc)
    return docs


@router.get("/{doc_id}/status")
async def get_document_status(doc_id: str, current_user=Depends(get_current_user)):
    col = get_collection("documents")
    doc = await col.find_one({"_id": ObjectId(doc_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "status": doc["status"],
        "chunk_count": doc.get("chunk_count", 0),
        "error": doc.get("error_message"),
        "temporal_metadata": doc.get("temporal_metadata", {}),
    }
