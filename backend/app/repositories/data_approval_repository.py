"""
Data Approval Repository — CRUD operations for data approval queue.
"""
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from bson import ObjectId
from app.core.database import get_collection

logger = logging.getLogger(__name__)


class DataApprovalRepository:
    """Operations on data_approval_queue collection."""
    
    @staticmethod
    async def get_collection():
        """Get data approval queue collection."""
        return get_collection("data_approval_queue")
    
    @staticmethod
    async def create(approval_data: Dict[str, Any]) -> str:
        """Create a new data approval request."""
        try:
            col = await DataApprovalRepository.get_collection()
            approval_data["created_at"] = datetime.utcnow()
            approval_data["status"] = "pending"
            result = await col.insert_one(approval_data)
            logger.info(f"Data approval created: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Failed to create data approval: {e}")
            raise
    
    @staticmethod
    async def get_by_id(approval_id: str) -> Optional[Dict]:
        """Get approval request by ID."""
        try:
            col = await DataApprovalRepository.get_collection()
            return await col.find_one({"_id": ObjectId(approval_id)})
        except Exception as e:
            logger.error(f"Failed to get approval: {e}")
            return None
    
    @staticmethod
    async def get_all_pending(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all pending data approvals."""
        try:
            col = await DataApprovalRepository.get_collection()
            return await col.find({"status": "pending"}) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get pending approvals: {e}")
            return []
    
    @staticmethod
    async def get_by_college(college_id: str, skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get approvals by college ID."""
        try:
            col = await DataApprovalRepository.get_collection()
            return await col.find({"college_id": ObjectId(college_id)}) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get college approvals: {e}")
            return []
    
    @staticmethod
    async def get_by_college_admin(
        college_admin_id: str,
        skip: int = 0,
        limit: int = 50,
        status: Optional[str] = None,
    ) -> List[Dict]:
        """Get approvals by college admin ID."""
        try:
            col = await DataApprovalRepository.get_collection()
            query: Dict[str, Any] = {"college_admin_id": ObjectId(college_admin_id)}
            if status:
                query["status"] = status
            return await col.find(query) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get admin approvals: {e}")
            return []

    @staticmethod
    async def count_by_college_admin(
        college_admin_id: str,
        status: Optional[str] = None,
    ) -> int:
        try:
            col = await DataApprovalRepository.get_collection()
            query: Dict[str, Any] = {"college_admin_id": ObjectId(college_admin_id)}
            if status:
                query["status"] = status
            return await col.count_documents(query)
        except Exception as e:
            logger.error(f"Failed to count admin approvals: {e}")
            return 0

    @staticmethod
    async def count_by_college(
        college_id: str,
        status: Optional[str] = None,
    ) -> int:
        col = await DataApprovalRepository.get_collection()
        query: Dict[str, Any] = {"college_id": ObjectId(college_id)}
        if status:
            query["status"] = status
        return await col.count_documents(query)

    @staticmethod
    async def update_unapproved_by_college(
        submission_id: str,
        college_id: str,
        update_data: Dict[str, Any],
    ) -> bool:
        col = await DataApprovalRepository.get_collection()
        result = await col.update_one(
            {
                "_id": ObjectId(submission_id),
                "college_id": ObjectId(college_id),
                "status": {"$in": ["pending", "rejected"]},
            },
            {"$set": {
                **update_data,
                "status": "pending",
                "admin_notes": "",
                "updated_at": datetime.utcnow(),
            }},
        )
        return result.modified_count > 0

    @staticmethod
    async def delete_unapproved_by_college(submission_id: str, college_id: str) -> Optional[Dict]:
        col = await DataApprovalRepository.get_collection()
        return await col.find_one_and_delete(
            {
                "_id": ObjectId(submission_id),
                "college_id": ObjectId(college_id),
                "status": {"$in": ["pending", "rejected"]},
            }
        )
    
    @staticmethod
    async def get_all(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all data approvals."""
        try:
            col = await DataApprovalRepository.get_collection()
            return await col.find({}) \
                .skip(skip) \
                .limit(limit) \
                .sort("created_at", -1) \
                .to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get approvals: {e}")
            return []
    
    @staticmethod
    async def approve(approval_id: str, admin_notes: str = "") -> bool:
        """Approve data submission."""
        try:
            col = await DataApprovalRepository.get_collection()
            result = await col.update_one(
                {"_id": ObjectId(approval_id)},
                {
                    "$set": {
                        "status": "approved",
                        "admin_notes": admin_notes,
                        "processed_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to approve data: {e}")
            return False
    
    @staticmethod
    async def reject(approval_id: str, admin_notes: str = "") -> bool:
        """Reject data submission."""
        try:
            col = await DataApprovalRepository.get_collection()
            result = await col.update_one(
                {"_id": ObjectId(approval_id)},
                {
                    "$set": {
                        "status": "rejected",
                        "admin_notes": admin_notes,
                        "processed_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to reject data: {e}")
            return False
    
    @staticmethod
    async def count_pending() -> int:
        """Count pending data approvals."""
        try:
            col = await DataApprovalRepository.get_collection()
            return await col.count_documents({"status": "pending"})
        except Exception as e:
            logger.error(f"Failed to count pending: {e}")
            return 0
