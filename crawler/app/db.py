"""Crawler job persistence helpers."""
import os
from datetime import datetime
from typing import Any, Dict, Optional

from bson import ObjectId
from motor.motor_asyncio import AsyncIOMotorClient


class CrawlerJobStore:
    def __init__(self):
        mongo_url = os.getenv("MONGODB_URL")
        if not mongo_url:
            raise RuntimeError("MONGODB_URL is not configured for the crawler")
        client = AsyncIOMotorClient(mongo_url)
        self.client = client
        self.jobs = client[os.getenv("MONGODB_DB_NAME", "arambh")].crawler_jobs

    @staticmethod
    def _object_id(job_id: str) -> ObjectId:
        if not ObjectId.is_valid(job_id):
            raise ValueError(f"Invalid crawler job ID: {job_id}")
        return ObjectId(job_id)

    async def mark_running(self, job_id: str) -> None:
        result = await self.jobs.update_one(
            {"_id": self._object_id(job_id)},
            {"$set": {
                "status": "running",
                "started_at": datetime.utcnow(),
                "pages_crawled": 0,
                "pages_indexed": 0,
            }, "$unset": {"error_message": "", "completed_at": ""}},
        )
        if result.matched_count == 0:
            raise ValueError(f"Crawler job {job_id} was not found")

    async def update_progress(self, job_id: str, pages_crawled: int) -> None:
        result = await self.jobs.update_one(
            {"_id": self._object_id(job_id)},
            {"$set": {"status": "running"}, "$max": {"pages_crawled": pages_crawled}},
        )
        if result.matched_count == 0:
            raise ValueError(f"Crawler job {job_id} was not found")

    async def finish(
        self,
        job_id: str,
        status: str,
        pages_crawled: int,
        pages_indexed: int,
        error_message: Optional[str] = None,
    ) -> None:
        update: Dict[str, Any] = {"$set": {
            "status": status,
            "pages_crawled": pages_crawled,
            "pages_indexed": pages_indexed,
            "completed_at": datetime.utcnow(),
        }}
        if error_message:
            update["$set"]["error_message"] = error_message
        else:
            update["$unset"] = {"error_message": ""}
        result = await self.jobs.update_one({"_id": self._object_id(job_id)}, update)
        if result.matched_count == 0:
            raise ValueError(f"Crawler job {job_id} was not found")

    def close(self) -> None:
        self.client.close()


async def get_job_status(job_id: str) -> Optional[Dict[str, Any]]:
    client = AsyncIOMotorClient(os.getenv("MONGODB_URL", ""))
    try:
        db = client[os.getenv("MONGODB_DB_NAME", "arambh")]
        job = await db.crawler_jobs.find_one({"_id": CrawlerJobStore._object_id(job_id)})
        if job:
            job["_id"] = str(job["_id"])
        return job
    finally:
        client.close()
