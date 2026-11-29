"""
Admin Portal Routes — Full admin dashboard and management endpoints.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
from bson import ObjectId

from app.core.security import get_current_user
from app.core.rbac import UserRole, require_role
from app.repositories.user_repository import UserRepository
from app.repositories.college_repository import CollegeRepository
from app.repositories.college_admin_request_repository import CollegeAdminRequestRepository
from app.repositories.data_approval_repository import DataApprovalRepository

router = APIRouter(prefix="/api/admin", tags=["admin"])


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


class AdminApprovalAction(BaseModel):
    admin_notes: str = ""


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
    limit: int = Query(50, ge=1, le=100),
    current_user=Depends(require_role(UserRole.ADMIN))
):
    """List all users with pagination."""
    try:
        users = await UserRepository.get_all_users(skip=skip, limit=limit)
        total = len(users)
        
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
        
        user.pop("password_hash", None)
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
        
        if role_update.college_id:
            update_data["college_id"] = ObjectId(role_update.college_id)
        
        success = await UserRepository.update(user_id, update_data)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to update user")
        
        return {"message": "User role updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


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
            "requests": requests,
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
        
        # Approve the request
        success = await CollegeAdminRequestRepository.approve(request_id, action.admin_notes)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to approve request")
        
        # Update user role to college_admin and assign college
        # Note: Assuming the request has user_id and college_id
        if "user_id" in request:
            await UserRepository.update(
                str(request["user_id"]),
                {
                    "role": "college_admin",
                    "college_id": request.get("college_id"),
                    "updated_at": datetime.utcnow(),
                }
            )
        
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
            "approvals": approvals,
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
        
        success = await DataApprovalRepository.approve(approval_id, action.admin_notes)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to approve data")
        
        # TODO: Trigger ingestion workflow:
        # - If document: Add to Qdrant
        # - If URL: Trigger crawler
        
        return {"message": "Data approved and queued for ingestion"}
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
