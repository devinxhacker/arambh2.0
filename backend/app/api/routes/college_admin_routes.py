"""College admin dashboard, upload, and submission endpoints."""
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import httpx
from bson import ObjectId
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.rbac import UserRole, require_role
from app.repositories.college_repository import CollegeRepository
from app.repositories.data_approval_repository import DataApprovalRepository

router = APIRouter()


class SubmissionUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=2000)
    url: Optional[str] = None


def _require_college_id(current_user: dict) -> str:
    college_id = str(current_user.get("college_id") or "")
    if not ObjectId.is_valid(college_id):
        raise HTTPException(status_code=403, detail="Your account is not assigned to a valid college")
    return college_id


def _serialize_submission(submission: dict) -> dict:
    created_at = submission.get("created_at")
    return {
        "id": str(submission.get("_id", "")),
        "title": submission.get("title", ""),
        "description": submission.get("description", ""),
        "data_type": submission.get("data_type", ""),
        "status": submission.get("status", "pending"),
        "url": submission.get("url"),
        "original_filename": submission.get("original_filename"),
        "admin_notes": submission.get("admin_notes", ""),
        "college_name": submission.get("college_name", ""),
        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else created_at,
    }


@router.get("/dashboard")
async def get_college_admin_dashboard(
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    user_id = str(current_user.get("_id", current_user.get("id", "")))
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=401, detail="Invalid college admin account")

    college_id = _require_college_id(current_user)
    college = await CollegeRepository.get_by_id(str(college_id)) if college_id else None
    recent = await DataApprovalRepository.get_by_college(college_id, limit=5)

    return {
        "college": {
            "id": str(college_id) if college_id else None,
            "name": (
                (college or {}).get("name")
                or current_user.get("college_name")
                or "Your College"
            ),
            "city": ((college or {}).get("location") or {}).get("city", ""),
            "state": ((college or {}).get("location") or {}).get("state", ""),
        },
        "stats": {
            "pending_approvals": await DataApprovalRepository.count_by_college(college_id, "pending"),
            "approved_submissions": await DataApprovalRepository.count_by_college(college_id, "approved"),
            "rejected_submissions": await DataApprovalRepository.count_by_college(college_id, "rejected"),
            "total_submissions": await DataApprovalRepository.count_by_college(college_id),
        },
        "recent_submissions": [_serialize_submission(item) for item in recent],
    }


@router.post("/upload-data")
async def upload_college_data(
    data_type: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    if data_type not in {"document", "webpage"}:
        raise HTTPException(status_code=400, detail="Invalid data_type")
    if not title.strip() or not description.strip():
        raise HTTPException(status_code=400, detail="Title and description are required")
    if data_type == "document" and not file:
        raise HTTPException(status_code=400, detail="File required for document")
    if data_type == "webpage":
        parsed_url = urlparse(url or "")
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise HTTPException(status_code=400, detail="A valid HTTP or HTTPS URL is required")

    user_id = str(current_user.get("_id", current_user.get("id", "")))
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=401, detail="Invalid college admin account")

    file_path = None
    original_filename = None
    if file:
        original_filename = Path(file.filename or "upload").name
        extension = Path(original_filename).suffix.lower().lstrip(".")
        if extension not in settings.get_allowed_file_types():
            raise HTTPException(
                status_code=400,
                detail=f"File type .{extension or 'unknown'} is not allowed",
            )
        content = await file.read(settings.MAX_FILE_SIZE_MB * 1024 * 1024 + 1)
        if len(content) > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail="File exceeds the upload size limit")

        upload_dir = Path(settings.UPLOAD_DIR) / "college-admin"
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{uuid.uuid4().hex}.{extension}"
        file_path.write_bytes(content)

    college_id = current_user.get("college_id")
    if not college_id or not ObjectId.is_valid(str(college_id)):
        if file_path:
            file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=403, detail="Your account is not assigned to a valid college")
    college = await CollegeRepository.get_by_id(str(college_id))
    if not college:
        if file_path:
            file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=403, detail="Your assigned college could not be found")

    submission = {
        "user_id": ObjectId(user_id),
        "college_admin_id": ObjectId(user_id),
        "college_id": ObjectId(str(college_id)) if college_id else None,
        "college_name": college.get("name", current_user.get("college_name", "")),
        "data_type": data_type,
        "title": title.strip(),
        "description": description.strip(),
        "url": url if data_type == "webpage" else None,
        "file_path": str(file_path) if file_path else None,
        "source_file": file_path.name if file_path else None,
        "original_filename": original_filename,
        "source_type": "webpage" if data_type == "webpage" else "brochure",
        "uploaded_by": user_id,
        "created_at": datetime.utcnow(),
    }
    try:
        submission_id = await DataApprovalRepository.create(submission)
    except Exception:
        if file_path:
            file_path.unlink(missing_ok=True)
        raise

    return {
        "message": "Data submitted for approval",
        "submission_id": submission_id,
        "status": "pending",
    }


@router.get("/submissions")
async def get_college_submissions(
    status: Optional[str] = None,
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    if status and status not in {"pending", "approved", "rejected"}:
        raise HTTPException(status_code=400, detail="Invalid submission status")

    college_id = _require_college_id(current_user)

    submissions = await DataApprovalRepository.get_by_college(
        college_id,
        limit=100,
        status=status,
    )
    total = await DataApprovalRepository.count_by_college(college_id, status)
    return {
        "total": total,
        "submissions": [_serialize_submission(item) for item in submissions],
    }


@router.put("/submissions/{submission_id}")
async def update_college_submission(
    submission_id: str,
    update: SubmissionUpdate,
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    college_id = _require_college_id(current_user)
    if not ObjectId.is_valid(submission_id):
        raise HTTPException(status_code=400, detail="Invalid submission ID")
    existing = await DataApprovalRepository.get_by_id(submission_id)
    if not existing or str(existing.get("college_id") or "") != college_id:
        raise HTTPException(status_code=404, detail="Submission not found")

    update_data = {
        "title": update.title.strip(),
        "description": update.description.strip(),
    }
    if existing.get("data_type") == "webpage":
        parsed_url = urlparse(update.url or "")
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            raise HTTPException(status_code=400, detail="A valid HTTP or HTTPS URL is required")
        update_data["url"] = update.url

    updated = await DataApprovalRepository.update_unapproved_by_college(
        submission_id,
        college_id,
        update_data,
    )
    if not updated:
        raise HTTPException(
            status_code=409,
            detail="Approved submissions cannot be edited; submit a new version for review.",
        )
    return {"message": "Submission updated and returned to the approval queue"}


@router.delete("/submissions/{submission_id}")
async def delete_college_submission(
    submission_id: str,
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    college_id = _require_college_id(current_user)
    if not ObjectId.is_valid(submission_id):
        raise HTTPException(status_code=400, detail="Invalid submission ID")
    deleted = await DataApprovalRepository.delete_unapproved_by_college(
        submission_id,
        college_id,
    )
    if not deleted:
        raise HTTPException(
            status_code=409,
            detail="Submission not found or already approved. Contact an admin to remove indexed data.",
        )
    file_path = deleted.get("file_path")
    if file_path:
        Path(file_path).unlink(missing_ok=True)
    return {"message": "Submission removed"}


@router.get("/knowledge")
async def get_college_knowledge(
    limit: int = 100,
    offset: Optional[str] = None,
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    college_id = _require_college_id(current_user)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{settings.AI_SERVICE_URL}/ai/admin/points",
                params={"limit": min(max(limit, 1), 100), "offset": offset, "college_id": college_id},
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
            )
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as e:
        raise HTTPException(status_code=502, detail="College knowledge data could not be loaded") from e


@router.get("/analytics")
async def get_college_analytics(
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN)),
):
    college_id = _require_college_id(current_user)
    return {
        "college_id": college_id,
        "stats": {
            "total_submissions": await DataApprovalRepository.count_by_college(college_id),
            "pending_submissions": await DataApprovalRepository.count_by_college(college_id, "pending"),
        },
        "time_period": "all_time",
    }
