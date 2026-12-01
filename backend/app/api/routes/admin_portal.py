"""
Admin Portal Routes — Full admin dashboard and management endpoints.
"""
import httpx
import re
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId

from app.core.security import get_current_user, hash_password
from app.core.rbac import UserRole, require_role
from app.core.config import settings
from app.core.database import get_collection
from app.core.redis_client import cache_delete
from app.repositories.user_repository import UserRepository
from app.repositories.college_repository import CollegeRepository
from app.repositories.college_admin_request_repository import CollegeAdminRequestRepository
from app.repositories.data_approval_repository import DataApprovalRepository

router = APIRouter(tags=["admin"])


# ─────────────────────────────────────────────────────────────────────────────
# Models
# ─────────────────────────────────────────────────────────────────────────────

class CollegeCreate(BaseModel):
    name: str
    city: str
    state: str
    website: Optional[str] = None
    type: str = "engineering"


class UserRoleUpdate(BaseModel):
    role: UserRole
    college_id: Optional[str] = None


class AdminUserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.USER
    college_id: Optional[str] = None


class AdminUserUpdate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    role: UserRole
    college_id: Optional[str] = None
    is_active: bool = True


class AdminApprovalAction(BaseModel):
    admin_notes: str = ""


class IndexedPointUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


async def _call_ai_admin(method: str, path: str, **kwargs):
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.request(
                method,
                f"{settings.AI_SERVICE_URL}{path}",
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
                **kwargs,
            )
            response.raise_for_status()
            return response.json()
    except (httpx.HTTPError, ValueError) as e:
        raise HTTPException(
            status_code=502,
            detail="The knowledge index could not complete this request.",
        ) from e


def _serialize_record(record: Dict[str, Any]) -> Dict[str, Any]:
    serialized = dict(record)
    if "_id" in serialized:
        serialized["id"] = str(serialized["_id"])
        serialized["_id"] = str(serialized["_id"])
    for key in ("user_id", "college_id", "college_admin_id"):
        if serialized.get(key) is not None:
            serialized[key] = str(serialized[key])
    for key in ("created_at", "updated_at", "processed_at"):
        value = serialized.get(key)
        if hasattr(value, "isoformat"):
            serialized[key] = value.isoformat()
    return serialized


# ─────────────────────────────────────────────────────────────────────────────
# Dashboard / Analytics
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/dashboard")
async def get_dashboard(current_user=Depends(require_role(UserRole.ADMIN))):
    """Get admin dashboard analytics."""
    try:
        # Get user statistics
        all_users = await UserRepository.get_all_users(limit=10000)
        total_users = len(all_users)
        admin_count = len([u for u in all_users if u.get("role") == UserRole.ADMIN])
        college_admin_count = len([u for u in all_users if u.get("role") == UserRole.COLLEGE_ADMIN])
        user_count = len([u for u in all_users if u.get("role") == UserRole.USER])
        
        # Get college statistics
        total_colleges = await CollegeRepository.count_total()
        
        # Get pending approvals count
        pending_college_admin_requests = await CollegeAdminRequestRepository.count_pending()
        pending_data_approvals = await DataApprovalRepository.count_pending()
        
        return {
            "total_users": total_users,
            "users_by_role": {
                "admin": admin_count,
                "college_admin": college_admin_count,
                "user": user_count,
            },
            "total_colleges": total_colleges,
            "pending_approvals": {
                "college_admin_requests": pending_college_admin_requests,
                "data_submissions": pending_data_approvals,
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# User Management
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/users")
async def list_users(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """List all users with pagination."""
    try:
        users = await UserRepository.get_all_users(skip=skip, limit=limit)
        total = await UserRepository.count_total()
        
        # Remove sensitive fields
        for user in users:
            user.pop("password_hash", None)
        
        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "users": users,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/users", status_code=201)
async def create_user(
    user_data: AdminUserCreate,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    if user_data.role == UserRole.SUPERADMIN and current_user.get("role") != UserRole.SUPERADMIN:
        raise HTTPException(status_code=403, detail="Only a superadmin can create another superadmin")
    email = str(user_data.email).lower()
    if await UserRepository.get_by_email(email):
        raise HTTPException(status_code=409, detail="Email is already registered")

    user_doc = {
        "name": user_data.name.strip(),
        "email": email,
        "hashed_password": hash_password(user_data.password),
        "role": user_data.role.value,
        "is_active": True,
        "preferred_language": "en",
        "created_at": datetime.utcnow(),
    }
    if user_data.role == UserRole.COLLEGE_ADMIN:
        if not user_data.college_id or not ObjectId.is_valid(user_data.college_id):
            raise HTTPException(status_code=400, detail="A valid college is required for college admins")
        college = await CollegeRepository.get_by_id(user_data.college_id)
        if not college:
            raise HTTPException(status_code=404, detail="College not found")
        user_doc["college_id"] = ObjectId(user_data.college_id)
        user_doc["college_name"] = college.get("name", "")

    user_id = await UserRepository.create(user_doc)
    return {
        "id": user_id,
        "name": user_doc["name"],
        "email": email,
        "role": user_data.role.value,
        "is_active": True,
    }


@router.put("/users/{user_id}")
async def update_user(
    user_id: str,
    user_data: AdminUserUpdate,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")
    existing = await UserRepository.get_by_id(user_id)
    if not existing:
        raise HTTPException(status_code=404, detail="User not found")
    if (
        existing.get("role") == UserRole.SUPERADMIN.value
        or user_data.role == UserRole.SUPERADMIN
    ) and current_user.get("role") != UserRole.SUPERADMIN.value:
        raise HTTPException(status_code=403, detail="Only a superadmin can manage superadmin accounts")
    if str(current_user.get("_id", "")) == user_id and (
        not user_data.is_active
        or user_data.role not in {UserRole.ADMIN, UserRole.SUPERADMIN}
    ):
        raise HTTPException(status_code=400, detail="You cannot remove your own admin access")

    email = str(user_data.email).lower()
    email_owner = await UserRepository.get_by_email(email)
    if email_owner and str(email_owner["_id"]) != user_id:
        raise HTTPException(status_code=409, detail="Email is already registered")

    update_data = {
        "name": user_data.name.strip(),
        "email": email,
        "role": user_data.role.value,
        "is_active": user_data.is_active,
        "updated_at": datetime.utcnow(),
    }
    if user_data.role == UserRole.COLLEGE_ADMIN:
        if not user_data.college_id or not ObjectId.is_valid(user_data.college_id):
            raise HTTPException(status_code=400, detail="A valid college is required for college admins")
        college = await CollegeRepository.get_by_id(user_data.college_id)
        if not college:
            raise HTTPException(status_code=404, detail="College not found")
        update_data["college_id"] = ObjectId(user_data.college_id)
        update_data["college_name"] = college.get("name", "")
    else:
        update_data["college_id"] = None
        update_data["college_name"] = None

    if not await UserRepository.update(user_id, update_data):
        raise HTTPException(status_code=404, detail="User not found")
    if not user_data.is_active:
        await cache_delete(f"refresh:{user_id}")
    return {"message": "User updated successfully"}


@router.get("/users/{user_id}")
async def get_user(
    user_id: str,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Get user details."""
    try:
        user = await UserRepository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        if (
            user.get("role") == UserRole.SUPERADMIN.value
            or role_update.role == UserRole.SUPERADMIN
        ) and current_user.get("role") != UserRole.SUPERADMIN.value:
            raise HTTPException(status_code=403, detail="Only a superadmin can manage superadmin accounts")
        if str(current_user.get("_id", "")) == user_id and role_update.role not in {
            UserRole.ADMIN,
            UserRole.SUPERADMIN,
        }:
            raise HTTPException(status_code=400, detail="You cannot remove your own admin access")
        
        user.pop("password_hash", None)
        user.pop("hashed_password", None)
        user["_id"] = str(user["_id"])
        if user.get("college_id") is not None:
            user["college_id"] = str(user["college_id"])
        return user
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/users/{user_id}/role")
async def update_user_role(
    user_id: str,
    role_update: UserRoleUpdate,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Update user role."""
    try:
        user = await UserRepository.get_by_id(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        update_data = {
            "role": role_update.role.value,
            "updated_at": datetime.utcnow(),
        }
        
        if role_update.role == UserRole.COLLEGE_ADMIN:
            if not role_update.college_id or not ObjectId.is_valid(role_update.college_id):
                raise HTTPException(status_code=400, detail="A valid college is required for college admins")
            college = await CollegeRepository.get_by_id(role_update.college_id)
            if not college:
                raise HTTPException(status_code=404, detail="College not found")
            update_data["college_id"] = ObjectId(role_update.college_id)
            update_data["college_name"] = college.get("name", "")
        else:
            update_data["college_id"] = None
            update_data["college_name"] = None
        
        success = await UserRepository.update(user_id, update_data)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to update user")
        
        return {"message": "User role updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/users/{user_id}")
async def deactivate_user(
    user_id: str,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    if not ObjectId.is_valid(user_id):
        raise HTTPException(status_code=400, detail="Invalid user ID")
    if str(current_user.get("_id", "")) == user_id:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    user = await UserRepository.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.get("role") == UserRole.SUPERADMIN.value and current_user.get("role") != UserRole.SUPERADMIN.value:
        raise HTTPException(status_code=403, detail="Only a superadmin can deactivate a superadmin")
    success = await UserRepository.update(
        user_id,
        {"is_active": False, "updated_at": datetime.utcnow()},
    )
    if not success:
        raise HTTPException(status_code=404, detail="User not found")
    await cache_delete(f"refresh:{user_id}")
    return {"message": "User deactivated"}


# ─────────────────────────────────────────────────────────────────────────────
# College Management
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/colleges")
async def list_colleges(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """List all colleges."""
    try:
        colleges = await CollegeRepository.get_all(skip=skip, limit=limit)
        total = await CollegeRepository.count_total()
        
        return {
            "total": total,
            "skip": skip,
            "limit": limit,
            "colleges": colleges,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/colleges")
async def create_college(
    college: CollegeCreate,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Create a new college."""
    try:
        college_id = await CollegeRepository.create(college.dict())
        return {
            "message": "College created successfully",
            "college_id": college_id,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/colleges/{college_id}")
async def update_college(
    college_id: str,
    college: CollegeCreate,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Update college details."""
    try:
        success = await CollegeRepository.update(college_id, college.dict())
        
        if not success:
            raise HTTPException(status_code=404, detail="College not found")
        
        return {"message": "College updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/colleges/{college_id}")
async def delete_college(
    college_id: str,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Delete a college."""
    try:
        success = await CollegeRepository.delete(college_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="College not found")
        
        return {"message": "College deleted successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# College Admin Requests
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/college-admin-requests")
async def list_college_admin_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """List college admin requests."""
    try:
        if status == "pending":
            requests = await CollegeAdminRequestRepository.get_all_pending(skip=skip, limit=limit)
        else:
            requests = await CollegeAdminRequestRepository.get_all(skip=skip, limit=limit)
        
        return {
            "requests": [_serialize_record(request) for request in requests],
            "skip": skip,
            "limit": limit,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/college-admin-requests/{request_id}/approve")
async def approve_college_admin_request(
    request_id: str,
    action: AdminApprovalAction,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Approve college admin request."""
    try:
        request = await CollegeAdminRequestRepository.get_by_id(request_id)
        if not request:
            raise HTTPException(status_code=404, detail="Request not found")
        
        college = None
        college_id = request.get("college_id")
        if not college_id and request.get("college_name"):
            college = await CollegeRepository.search_by_name(request["college_name"])
            college_id = college.get("_id") if college else None
        if not college_id:
            raise HTTPException(
                status_code=400,
                detail="Create the requested college before approving this account.",
            )

        updated = await UserRepository.update(
            str(request["user_id"]),
            {
                "role": "college_admin",
                "college_id": ObjectId(str(college_id)),
                "college_name": request.get("college_name", ""),
                "updated_at": datetime.utcnow(),
            },
        )
        if not updated:
            raise HTTPException(status_code=400, detail="Failed to assign college admin role")

        success = await CollegeAdminRequestRepository.approve(request_id, action.admin_notes)
        if not success:
            raise HTTPException(status_code=400, detail="Failed to approve request")
        
        return {"message": "College admin request approved"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/college-admin-requests/{request_id}/reject")
async def reject_college_admin_request(
    request_id: str,
    action: AdminApprovalAction,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Reject college admin request."""
    try:
        request = await CollegeAdminRequestRepository.get_by_id(request_id)
        if not request:
            raise HTTPException(status_code=404, detail="Request not found")
        
        success = await CollegeAdminRequestRepository.reject(request_id, action.admin_notes)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to reject request")
        
        return {"message": "College admin request rejected"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────────────────────────────────────
# Data Approval Queue
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/approval-queue")
async def list_approval_queue(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    status: Optional[str] = None,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """List data approval queue."""
    try:
        if status == "pending":
            approvals = await DataApprovalRepository.get_all_pending(skip=skip, limit=limit)
        else:
            approvals = await DataApprovalRepository.get_all(skip=skip, limit=limit)
        
        return {
            "approvals": [_serialize_record(approval) for approval in approvals],
            "skip": skip,
            "limit": limit,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/approval-queue/{approval_id}/approve")
async def approve_data_submission(
    approval_id: str,
    action: AdminApprovalAction,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Approve data submission."""
    try:
        approval = await DataApprovalRepository.get_by_id(approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        
        data_type = approval.get("data_type")
        payload = {
            "college_id": str(approval["college_id"]) if approval.get("college_id") else None,
            "college_name": approval.get("college_name"),
            "verification_status": "verified",
        }
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                if data_type == "document" and approval.get("file_path"):
                    response = await client.post(
                        f"{settings.AI_SERVICE_URL}/ai/ingest",
                        headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
                        json={
                            **payload,
                            "document_id": approval_id,
                            "file_path": approval["file_path"],
                            "document_type": approval.get("source_type", "brochure"),
                            "source_type": approval.get("source_type", "brochure"),
                        },
                    )
                elif data_type == "webpage" and approval.get("url"):
                    response = await client.post(
                        f"{settings.AI_SERVICE_URL}/ai/ingest/url",
                        headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
                        json={**payload, "url": approval["url"], "source_type": "webpage"},
                    )
                else:
                    raise HTTPException(
                        status_code=400,
                        detail="Submission is missing a supported document or webpage source.",
                    )
                response.raise_for_status()
                ingestion = response.json()
        except HTTPException:
            raise
        except (httpx.HTTPError, ValueError) as e:
            raise HTTPException(
                status_code=502,
                detail="Data could not be indexed; the submission remains pending.",
            ) from e

        if not isinstance(ingestion, dict) or ingestion.get("status") != "indexed":
            raise HTTPException(
                status_code=502,
                detail=(
                    ingestion.get("error", "Data could not be indexed; the submission remains pending.")
                    if isinstance(ingestion, dict)
                    else "Data could not be indexed; the submission remains pending."
                ),
            )

        success = await DataApprovalRepository.approve(approval_id, action.admin_notes)
        if not success:
            raise HTTPException(status_code=400, detail="Data was indexed but could not be approved")
        
        return {
            "message": "Data approved and indexed",
            "chunk_count": ingestion.get("chunk_count", 0),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/approval-queue/{approval_id}/reject")
async def reject_data_submission(
    approval_id: str,
    action: AdminApprovalAction,
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """Reject data submission."""
    try:
        approval = await DataApprovalRepository.get_by_id(approval_id)
        if not approval:
            raise HTTPException(status_code=404, detail="Approval not found")
        
        success = await DataApprovalRepository.reject(approval_id, action.admin_notes)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to reject data")
        
        return {"message": "Data submission rejected"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/knowledge")
async def list_knowledge_points(
    limit: int = Query(100, ge=1, le=100),
    offset: Optional[str] = None,
    college_id: Optional[str] = None,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    params = {"limit": limit}
    if offset:
        params["offset"] = offset
    if college_id:
        params["college_id"] = college_id
    return await _call_ai_admin(
        "GET",
        "/ai/admin/points",
        params=params,
    )


@router.put("/knowledge/points/{point_id}")
async def update_knowledge_point(
    point_id: str,
    update: IndexedPointUpdate,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    return await _call_ai_admin(
        "PUT",
        f"/ai/admin/points/{point_id}",
        json=update.model_dump(),
    )


@router.delete("/knowledge/sources")
async def delete_knowledge_source(
    source_url: Optional[str] = None,
    source_file: Optional[str] = None,
    current_user=Depends(require_role(UserRole.ADMIN)),
):
    if bool(source_url) == bool(source_file):
        raise HTTPException(status_code=400, detail="Provide exactly one source_url or source_file")
    result = await _call_ai_admin(
        "DELETE",
        "/ai/admin/sources",
        params={"source_url": source_url, "source_file": source_file},
    )
    if source_file:
        documents = get_collection("documents")
        document = await documents.find_one({"filename": source_file})
        if document:
            _remove_uploaded_file(document.get("file_path"))
            await documents.delete_one({"_id": document["_id"]})

        approvals = get_collection("data_approval_queue")
        cursor = approvals.find({
            "$or": [
                {"source_file": source_file},
                {"file_path": {"$regex": f"{re.escape(source_file)}$"}},
            ],
        })
        async for approval in cursor:
            _remove_uploaded_file(approval.get("file_path"))
            await approvals.update_one(
                {"_id": approval["_id"]},
                {"$set": {
                    "status": "removed",
                    "admin_notes": "Removed from the knowledge base by an administrator.",
                    "processed_at": datetime.utcnow(),
                }},
            )
    return result


def _remove_uploaded_file(file_path: Optional[str]):
    if not file_path:
        return
    upload_root = Path(settings.UPLOAD_DIR).resolve()
    target = Path(file_path).resolve()
    if target.is_relative_to(upload_root):
        target.unlink(missing_ok=True)
