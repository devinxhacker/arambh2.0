"""
College Admin Routes — data upload, college analytics, submission tracking
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from datetime import datetime
from typing import Optional
from bson import ObjectId

from app.core.security import get_current_user
from app.core.rbac import UserRole, require_role

router = APIRouter()


@router.get("/dashboard")
async def get_college_admin_dashboard(current_user=Depends(require_role(UserRole.COLLEGE_ADMIN))):
    """Get college admin dashboard — pending approvals, submission stats."""
    try:
        user_id = str(current_user.get("_id", current_user.get("id", "")))
        college_id = current_user.get("college_id")
        
        # Return basic dashboard data
        return {
            "college": {
                "id": str(college_id) if college_id else "N/A",
                "name": current_user.get("college_name", "Your College"),
                "city": "City",
                "state": "State",
            },
            "stats": {
                "pending_approvals": 0,
                "approved_submissions": 0,
                "rejected_submissions": 0,
                "total_submissions": 0,
            },
            "recent_submissions": [],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/upload-data")
async def upload_college_data(
    data_type: str = Form(...),
    title: str = Form(...),
    description: str = Form(...),
    file: Optional[UploadFile] = File(None),
    url: Optional[str] = Form(None),
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN))
):
    """Upload data for college admin approval workflow."""
    try:
        if data_type not in ["document", "webpage"]:
            raise HTTPException(status_code=400, detail="Invalid data_type")
        
        if data_type == "document" and not file:
            raise HTTPException(status_code=400, detail="File required for document")
        
        if data_type == "webpage" and not url:
            raise HTTPException(status_code=400, detail="URL required for webpage")
        
        return {
            "message": "Data submitted for approval",
            "submission_id": "sub_" + str(ObjectId()),
            "status": "pending",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/submissions")
async def get_college_submissions(
    status: Optional[str] = None,
    current_user=Depends(require_role(UserRole.COLLEGE_ADMIN))
):
    """Get college admin's submissions (pending/approved/rejected)."""
    try:
        return {
            "total": 0,
            "submissions": [],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/analytics")
async def get_college_analytics(current_user=Depends(require_role(UserRole.COLLEGE_ADMIN))):
    """Get college-specific analytics."""
    try:
        return {
            "college_id": str(current_user.get("college_id", "")),
            "stats": {
                "total_queries": 0,
                "unique_users": 0,
                "average_satisfaction": 0.0,
            },
            "time_period": "last_30_days",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
