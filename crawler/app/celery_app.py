"""Celery app for async crawl tasks."""
from celery import Celery
import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

celery_app = Celery(
    "arambh_crawler",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=["app.celery_app"],
)
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    beat_schedule={
        "crawl-all-colleges-daily": {
            "task": "app.celery_app.scheduled_crawl",
            "schedule": 86400.0,  # 24 hours
        },
    },
)

@celery_app.task(
    name="app.celery_app.crawl_task",
    bind=True,
    max_retries=3,
    retry_backoff=True,
    retry_backoff_max=900,
    retry_jitter=True,
)
def crawl_task(
    self,
    job_id: str,
    url: str,
    college_id=None,
    max_depth=int(os.getenv("CRAWLER_MAX_DEPTH", "3")),
    max_pages=int(os.getenv("CRAWLER_MAX_PAGES_PER_SITE", "100")),
):
    """Celery task wrapping the async crawl_site function."""
    import asyncio
    try:
        from app.spider import crawl_site
        return asyncio.run(
            crawl_site(job_id=job_id, url=url, college_id=college_id, max_depth=max_depth, max_pages=max_pages)
        )
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(name="app.celery_app.scheduled_crawl")
def scheduled_crawl():
    """Scheduled task to re-crawl all registered college URLs."""
    import asyncio
    from datetime import datetime
    import motor.motor_asyncio

    async def _run():
        mongo_url = os.getenv("MONGODB_URL")
        if not mongo_url:
            raise RuntimeError("MONGODB_URL is not configured for scheduled crawls")
        client = motor.motor_asyncio.AsyncIOMotorClient(mongo_url)
        try:
            db = client[os.getenv("MONGODB_DB_NAME", "arambh")]
            colleges = await db.colleges.find(
                {"website": {"$type": "string", "$ne": ""}}
            ).to_list(100)
            for college in colleges:
                job = {
                    "url": college["website"],
                    "college_id": str(college["_id"]),
                    "job_type": "scheduled",
                    "status": "pending",
                    "pages_crawled": 0,
                    "pages_indexed": 0,
                    "created_at": datetime.utcnow(),
                }
                result = await db.crawler_jobs.insert_one(job)
                job_id = str(result.inserted_id)
                try:
                    crawl_task.delay(
                        job_id=job_id,
                        url=college["website"],
                        college_id=str(college["_id"]),
                    )
                except Exception as exc:
                    await db.crawler_jobs.update_one(
                        {"_id": result.inserted_id},
                        {"$set": {
                            "status": "failed",
                            "error_message": f"Could not enqueue scheduled crawl: {exc}",
                            "completed_at": datetime.utcnow(),
                        }},
                    )
                    raise
        finally:
            client.close()

    asyncio.run(_run())
