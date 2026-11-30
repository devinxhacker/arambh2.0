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

    # Forward temporal metadata and reflect the actual indexing result.
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.AI_SERVICE_URL}/ai/ingest",
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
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
            response.raise_for_status()
            ingestion = response.json()
    except (httpx.HTTPError, ValueError) as e:
        await col.update_one(
            {"_id": result.inserted_id},
            {"$set": {"status": "failed", "error_message": str(e)}},
        )
        raise HTTPException(
            status_code=502,
            detail="Document was uploaded, but indexing could not be completed.",
        ) from e

    if not isinstance(ingestion, dict) or ingestion.get("status") != "indexed":
        error = (
            ingestion.get("error", "AI service did not index the document")
            if isinstance(ingestion, dict)
            else "AI service returned an invalid indexing response"
        )
        await col.update_one(
            {"_id": result.inserted_id},
            {"$set": {"status": "failed", "error_message": error}},
        )
        raise HTTPException(status_code=502, detail=error)

    return {
        "document_id": doc_id,
        "status": "indexed",
        "chunk_count": ingestion.get("chunk_count", 0),
        "message": "Document uploaded and indexed",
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
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    role = current_user.get("role")
    if role not in {"admin", "superadmin", "college_admin"}:
        raise HTTPException(status_code=403, detail="Admin access required")
    col = get_collection("documents")
    doc = await col.find_one({"_id": ObjectId(doc_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if role == "college_admin" and str(doc.get("college_id") or "") != str(current_user.get("college_id") or ""):
        raise HTTPException(status_code=404, detail="Document not found")
    return {
        "status": doc["status"],
        "chunk_count": doc.get("chunk_count", 0),
        "error": doc.get("error_message"),
        "temporal_metadata": doc.get("temporal_metadata", {}),
    }


@router.post("/{doc_id}/reindex")
async def reindex_document(doc_id: str, current_user=Depends(get_current_admin)):
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    col = get_collection("documents")
    doc = await col.find_one({"_id": ObjectId(doc_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    metadata = doc.get("temporal_metadata", {})
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{settings.AI_SERVICE_URL}/ai/ingest",
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
                json={
                    "document_id": doc_id,
                    "file_path": doc["file_path"],
                    "college_id": doc.get("college_id"),
                    "college_name": doc.get("college_name"),
                    "document_type": doc.get("document_type", "general"),
                    **metadata,
                },
            )
            response.raise_for_status()
            ingestion = response.json()
    except (httpx.HTTPError, ValueError) as e:
        await col.update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": {"status": "failed", "error_message": str(e)}},
        )
        raise HTTPException(status_code=502, detail="Document could not be reindexed") from e

    if not isinstance(ingestion, dict) or ingestion.get("status") != "indexed":
        error = ingestion.get("error", "AI service did not index the document") if isinstance(ingestion, dict) else "AI service returned an invalid response"
        await col.update_one(
            {"_id": ObjectId(doc_id)},
            {"$set": {"status": "failed", "error_message": error}},
        )
        raise HTTPException(status_code=502, detail=error)
    return {"status": "indexed", "chunk_count": ingestion.get("chunk_count", 0)}


@router.delete("/{doc_id}")
async def delete_document(doc_id: str, current_user=Depends(get_current_admin)):
    if not ObjectId.is_valid(doc_id):
        raise HTTPException(status_code=400, detail="Invalid document ID")
    col = get_collection("documents")
    doc = await col.find_one({"_id": ObjectId(doc_id)})
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.delete(
                f"{settings.AI_SERVICE_URL}/ai/admin/sources",
                params={"source_file": doc.get("filename")},
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
            )
            response.raise_for_status()
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail="Document could not be removed from the knowledge index") from e

    file_path = doc.get("file_path")
    if file_path and os.path.exists(file_path):
        os.remove(file_path)
    await col.delete_one({"_id": ObjectId(doc_id)})
    return {"message": "Document and indexed content removed"}
