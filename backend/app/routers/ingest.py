import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.models.email import Email
from app.models.thread import Thread
from app.models.contact import Contact
from app.schemas.email import EmailIngestRequest, EmailIngestResponse, ErrorResponse
from app.services.heuristic_filter import heuristic_filter
from app.services.priority_queue import enqueue_email

router = APIRouter(prefix="/api", tags=["Ingestion"])

_redis_pool = None


async def get_redis() -> Redis:
    global _redis_pool
    if _redis_pool is None:
        settings = get_settings()
        _redis_pool = Redis.from_url(settings.redis_url, decode_responses=True)
    return _redis_pool


@router.post("/ingest", response_model=EmailIngestResponse)
async def ingest_email(request: EmailIngestRequest, db: AsyncSession = Depends(get_db), redis: Redis = Depends(get_redis)):
    settings = get_settings()

    dedup_key = f"dedup:email:{request.message_id}"
    already_seen = await redis.get(dedup_key)
    if already_seen:
        return EmailIngestResponse(status="duplicate", message_id=request.message_id, job_id=None)

    stmt = select(Email).where(Email.message_id == request.message_id)
    result = await db.execute(stmt)
    existing = result.scalar_one_or_none()
    if existing:
        return EmailIngestResponse(status="duplicate", message_id=request.message_id, job_id=str(existing.id))

    stmt = select(Contact).where(Contact.email == request.sender)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()
    if not contact:
        contact = Contact(
            email=request.sender,
            name=request.sender.split("@")[0],
            created_at=datetime.now(timezone.utc),
            last_contact_at=datetime.now(timezone.utc),
        )
        db.add(contact)
        await db.flush()

    stmt = select(Thread).where(Thread.thread_id == request.thread_id)
    result = await db.execute(stmt)
    thread = result.scalar_one_or_none()
    if not thread:
        thread = Thread(
            thread_id=request.thread_id,
            subject=request.subject,
            sender_email=request.sender,
            first_seen_at=request.timestamp,
            last_updated_at=request.timestamp,
        )
        db.add(thread)
        await db.flush()
    else:
        thread.last_updated_at = request.timestamp

    email = Email(
        thread_id=thread.id,
        message_id=request.message_id,
        sender=request.sender,
        subject=request.subject,
        body=request.body,
        timestamp=request.timestamp,
        status="Received",
    )

    filter_result = heuristic_filter(request.sender, request.subject, request.body)
    priority_score = 0.0
    if filter_result.urgency_flag:
        priority_score = 100.0
    elif filter_result.route == "internal":
        priority_score = -100.0
    elif filter_result.route == "spam":
        priority_score = -50.0

    if filter_result.route in ("spam", "security", "internal"):
        email.status = "Ignored"
        thread.status = "Ignored"
    else:
        if filter_result.urgency_flag:
            email.urgency = "High"

    db.add(email)
    await db.commit()
    await db.refresh(email)

    await redis.setex(dedup_key, 86400, str(email.id))

    if email.status != "Ignored":
        await enqueue_email(redis, str(email.id), priority_score)

    return EmailIngestResponse(status="accepted", message_id=request.message_id, job_id=str(email.id))
