"""
College Repository — CRUD operations for colleges.
"""
import logging
from typing import List, Optional, Dict, Any
from datetime import datetime
from bson import ObjectId
from app.core.config import settings

logger = logging.getLogger(__name__)


class CollegeRepository:
    """Operations on colleges collection."""
    
    @staticmethod
    async def get_collection():
        """Get colleges collection from MongoDB."""
        from app.db import get_db
        db = await get_db()
        return db[settings.MONGODB_DB_NAME]["colleges"]
    
    @staticmethod
    async def create(college_data: Dict[str, Any]) -> str:
        """Create a new college."""
        try:
            col = await CollegeRepository.get_collection()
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
            return await col.find_one({"_id": ObjectId(college_id)})
        except Exception as e:
            logger.error(f"Failed to get college: {e}")
            return None
    
    @staticmethod
    async def get_all(skip: int = 0, limit: int = 50) -> List[Dict]:
        """Get all colleges with pagination."""
        try:
            col = await CollegeRepository.get_collection()
            return await col.find({}).skip(skip).limit(limit).to_list(limit)
        except Exception as e:
            logger.error(f"Failed to get colleges: {e}")
            return []
    
    @staticmethod
    async def search_by_name(name: str) -> Optional[Dict]:
        """Search college by name."""
        try:
            col = await CollegeRepository.get_collection()
            return await col.find_one({"name": {"$regex": name, "$options": "i"}})
        except Exception as e:
            logger.error(f"Failed to search college: {e}")
            return None
    
    @staticmethod
    async def update(college_id: str, update_data: Dict[str, Any]) -> bool:
        """Update college."""
        try:
            col = await CollegeRepository.get_collection()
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
