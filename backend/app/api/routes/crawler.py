"""Crawler trigger routes."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from typing import Optional
import httpx
import logging
import os
from app.core.security import get_current_admin
from app.core.config import settings
from app.core.database import get_collection
from datetime import datetime
from urllib.parse import urlparse

router = APIRouter()
logger = logging.getLogger(__name__)

class CrawlRequest(BaseModel):
    url: str
    college_id: Optional[str] = None
    job_type: str = "full"
    max_depth: int = Field(default=int(os.getenv("CRAWLER_MAX_DEPTH", "3")), ge=0, le=8)
    max_pages: int = Field(
        default=int(os.getenv("CRAWLER_MAX_PAGES_PER_SITE", "100")),
        ge=1,
        le=1000,
    )

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        value = value.strip()
        try:
            parsed = urlparse(value)
            _ = parsed.port
        except ValueError as exc:
            raise ValueError("URL must be an absolute HTTP or HTTPS URL") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            raise ValueError("URL must be an absolute HTTP or HTTPS URL without credentials")
        return value

@router.post("/start")
async def start_crawl(req: CrawlRequest, current_user=Depends(get_current_admin)):
    col = get_collection("crawler_jobs")
    job = {
        "url": req.url, "college_id": req.college_id, "job_type": req.job_type,
        "status": "pending", "pages_crawled": 0, "pages_indexed": 0,
        "created_by": str(current_user["_id"]), "created_at": datetime.utcnow()
    }
    result = await col.insert_one(job)
    job_id = str(result.inserted_id)
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{settings.CRAWLER_SERVICE_URL}/crawler/start",
                json={"job_id": job_id, **req.model_dump()},
                headers={"X-Internal-Token": settings.JWT_SECRET_KEY},
            )
            response.raise_for_status()
    except Exception as e:
        logger.exception("Failed to enqueue crawler job %s", job_id)
        await col.update_one(
            {"_id": result.inserted_id},
            {"$set": {"status": "failed", "error_message": str(e)}},
        )
        raise HTTPException(status_code=502, detail="Crawler service could not accept the job") from e
    return {"job_id": job_id, "status": "pending"}

@router.get("/jobs")
async def list_jobs(current_user=Depends(get_current_admin)):
    col = get_collection("crawler_jobs")
    cursor = col.find({}).sort("created_at", -1).limit(30)
    jobs = []
    async for j in cursor:
        j["_id"] = str(j["_id"])
        jobs.append(j)
    return jobs
