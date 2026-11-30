"""
College Repository — CRUD operations for colleges.
"""
import logging
import re
from typing import List, Optional, Dict, Any
from datetime import datetime
from bson import ObjectId
from app.core.database import get_collection

logger = logging.getLogger(__name__)


class CollegeRepository:
    """Operations on colleges collection."""
    
    @staticmethod
    async def get_collection():
        """Get colleges collection from MongoDB."""
        return get_collection("colleges")

    @staticmethod
    def _prepare(college_data: Dict[str, Any]) -> Dict[str, Any]:
        data = dict(college_data)
        if "college_type" not in data and data.get("type"):
            data["college_type"] = data["type"]
        if data.get("city") or data.get("state"):
            location = dict(data.get("location") or {})
            location.setdefault("city", data.get("city", ""))
            location.setdefault("state", data.get("state", ""))
            data["location"] = location
        return data

    @staticmethod
    def _serialize(college: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        if not college:
            return None
        college["_id"] = str(college["_id"])
        college["id"] = college["_id"]
        if not college.get("location") and (college.get("city") or college.get("state")):
            college["location"] = {
                "city": college.get("city", ""),
                "state": college.get("state", ""),
            }
        return college
    
    @staticmethod
    async def create(college_data: Dict[str, Any]) -> str:
        """Create a new college."""
        try:
            col = await CollegeRepository.get_collection()
            college_data = CollegeRepository._prepare(college_data)
            college_data["created_at"] = datetime.utcnow()
            result = await col.insert_one(college_data)
            logger.info(f"College created: {result.inserted_id}")
            return str(result.inserted_id)
        except Exception as e:
            logger.error(f"Failed to create college: {e}")
            raise
    
    @staticmethod
    async def get_by_id(college_id: str) -> Optional[Dict]:
        """Get college by ID."""
        try:
            col = await CollegeRepository.get_collection()
            return CollegeRepository._serialize(
                await col.find_one({"_id": ObjectId(college_id)})
            )
        except Exception as e:
            logger.error(f"Failed to get college: {e}")
            return None
    
    @staticmethod
    async def get_all(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all colleges with pagination."""
        try:
            col = await CollegeRepository.get_collection()
            results = await col.find({}).skip(skip).limit(limit).to_list(limit)
            return [CollegeRepository._serialize(college) for college in results]
        except Exception as e:
            logger.error(f"Failed to get colleges: {e}")
            return []
    
    @staticmethod
    async def search_by_name(name: str) -> Optional[Dict]:
        """Search college by name."""
        try:
            col = await CollegeRepository.get_collection()
            return CollegeRepository._serialize(
                await col.find_one({"name": {"$regex": re.escape(name), "$options": "i"}})
            )
        except Exception as e:
            logger.error(f"Failed to search college: {e}")
            return None
    
    @staticmethod
    async def update(college_id: str, update_data: Dict[str, Any]) -> bool:
        """Update college."""
        try:
            col = await CollegeRepository.get_collection()
            update_data = CollegeRepository._prepare(update_data)
            update_data["updated_at"] = datetime.utcnow()
            result = await col.update_one(
                {"_id": ObjectId(college_id)},
                {"$set": update_data}
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"Failed to update college: {e}")
            return False

    @staticmethod
    async def search(
        query: str = "",
        filters: Optional[Dict[str, Any]] = None,
        skip: int = 0,
        limit: int = 20,
    ) -> List[Dict[str, Any]]:
        col = await CollegeRepository.get_collection()
        criteria = dict(filters or {})
        if query.strip():
            regex = {"$regex": re.escape(query.strip()), "$options": "i"}
            text_criteria = {
                "$or": [
                    {"name": regex},
                    {"short_name": regex},
                    {"location.city": regex},
                    {"city": regex},
                ]
            }
            criteria = {"$and": [criteria, text_criteria]} if criteria else text_criteria
        results = await col.find(criteria).skip(skip).limit(limit).to_list(limit)
        return [CollegeRepository._serialize(college) for college in results]
    
    @staticmethod
    async def delete(college_id: str) -> bool:
        """Delete college."""
        try:
            col = await CollegeRepository.get_collection()
            result = await col.delete_one({"_id": ObjectId(college_id)})
            return result.deleted_count > 0
        except Exception as e:
            logger.error(f"Failed to delete college: {e}")
            return False
    
    @staticmethod
    async def count_total() -> int:
        """Count total colleges."""
        try:
            col = await CollegeRepository.get_collection()
            return await col.count_documents({})
        except Exception as e:
            logger.error(f"Failed to count colleges: {e}")
            return 0
