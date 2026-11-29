"""
College Admin Request Repository — CRUD operations for admin requests.
"""
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from bson import ObjectId
from app.core.config import settings

logger = logging.getLogger(__name__)


class CollegeAdminRequestRepository:
    """Operations on college_admin_requests collection."""
    
    @staticmethod
    async def get_collection():
        """Get college admin requests collection."""
        from app.db import get_db
        db = await get_db()
        return db[settings.MONGODB_DB_NAME]["college_admin_requests"]
    
    @staticmethod
    async def create(request_data: Dict[str, Any]) -> str:
        """Create a new college admin request."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            request_data["created_at"] = datetime.utcnow()
            request_data["status"] = "pending"
            result = await col.insert_one(request_data)
            logger.info(f"College admin request created: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Failed to create request: {e}")
            raise
    
    @staticmethod
    async def get_by_id(request_id: str) -> Optional[Dict]:
        """Get request by ID."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            return await col.find_one({"_id": ObjectId(request_id)})
        except Exception as e:
            logger.error(f"Failed to get request: {e}")
            return None
    
    @staticmethod
    async def get_by_user_id(user_id: str) -> Optional[Dict]:
        """Get latest request by user ID."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            return await col.find_one(
                {"user_id": ObjectId(user_id)},
                sort=[("created_at", -1)]
            )
        except Exception as e:
            logger.error(f"Failed to get user request: {e}")
            return None
    
    @staticmethod
    async def get_all_pending(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all pending requests."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            return await col.find({"status": "pending"}) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get pending requests: {e}")
            return []
    
    @staticmethod
    async def get_all(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all requests."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            return await col.find({}) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get requests: {e}")
            return []
    
    @staticmethod
    async def approve(request_id: str, admin_notes: str = "") -> bool:
        """Approve a college admin request."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            result = await col.update_one(
                {"_id": ObjectId(request_id)},
                {
                    "$set": {
                        "status": "approved",
                        "admin_notes": admin_notes,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to approve request: {e}")
            return False
    
    @staticmethod
    async def reject(request_id: str, admin_notes: str = "") -> bool:
        """Reject a college admin request."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            result = await col.update_one(
                {"_id": ObjectId(request_id)},
                {
                    "$set": {
                        "status": "rejected",
                        "admin_notes": admin_notes,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to reject request: {e}")
            return False
    
    @staticmethod
    async def count_pending() -> int:
        """Count pending requests."""
        try:
            col = await CollegeAdminRequestRepository.get_collection()
            return await col.count_documents({"status": "pending"})
        except Exception as e:
            logger.error(f"Failed to count pending requests: {e}")
            return 0
