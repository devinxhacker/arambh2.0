"""
User Routes — college admin requests, profile updates, role management
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from datetime import datetime
from bson import ObjectId

from app.core.security import get_current_user
from app.repositories.college_admin_request_repository import CollegeAdminRequestRepository
from app.repositories.college_repository import CollegeRepository
from app.repositories.user_repository import UserRepository

router = APIRouter()


class RequestCollegeAdminForm(BaseModel):
    college_name: str
    college_details: str  # Why they want to be admin, what they'll contribute


@router.post("/request-college-admin")
async def request_college_admin_role(
    form: RequestCollegeAdminForm,
    current_user=Depends(get_current_user)
):
    """User requests college admin role."""
    try:
        user_id = str(current_user["_id"])
        user_email = current_user["email"]
        
        # Check if already has college admin role or pending request
        existing = await CollegeAdminRequestRepository.get_by_user_id(user_id)
        if current_user.get("role") == "college_admin" or (
            existing and existing.get("status") in {"pending", "approved"}
        ):
            raise HTTPException(status_code=400, detail="Request already exists")
        
        # Create request
        request_data = {
            "user_id": ObjectId(user_id),
            "user_email": user_email,
            "college_name": form.college_name,
            "college_details": form.college_details,
            "status": "pending",
            "admin_notes": "",
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
        }
        college = await CollegeRepository.search_by_name(form.college_name)
        if college:
            request_data["college_id"] = ObjectId(college["_id"])
        
        result = await CollegeAdminRequestRepository.create(request_data)
        
        return {
            "message": "College admin request submitted",
            "request_id": result,
            "status": "pending",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/request-status")
async def get_request_status(current_user=Depends(get_current_user)):
    """Get current user's college admin request status."""
    try:
        user_id = str(current_user["_id"])
        
        request_data = await CollegeAdminRequestRepository.get_by_user_id(user_id)
        
        if not request_data:
            return {
                "has_request": False,
                "request": None,
            }
        
        return {
            "has_request": True,
            "request": {
                "id": str(request_data["_id"]),
                "college_name": request_data["college_name"],
                "status": request_data["status"],
                "admin_notes": request_data.get("admin_notes", ""),
                "created_at": request_data["created_at"].isoformat(),
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/profile")
async def get_user_profile(current_user=Depends(get_current_user)):
    """Get current user's profile."""
    try:
        return {
            "id": str(current_user["_id"]),
            "email": current_user["email"],
            "name": current_user.get("name", ""),
            "role": current_user.get("role", "user"),
            "college_id": str(current_user.get("college_id")) if current_user.get("college_id") else None,
            "is_active": current_user.get("is_active", True),
            "created_at": current_user["created_at"].isoformat() if "created_at" in current_user else None,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class UpdateProfileForm(BaseModel):
    name: str
    preferred_language: str = "en"


@router.put("/profile")
async def update_user_profile(
    form: UpdateProfileForm,
    current_user=Depends(get_current_user)
):
    """Update user profile."""
    try:
        user_id = str(current_user["_id"])
        
        update_data = {
            "name": form.name,
            "preferred_language": form.preferred_language,
            "updated_at": datetime.utcnow(),
        }
        
        success = await UserRepository.update(user_id, update_data)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to update profile")
        
        return {"message": "Profile updated successfully"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
