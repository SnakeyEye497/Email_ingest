from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.email import Email
from app.models.thread import Thread
from app.schemas.email import EmailOut

router = APIRouter(prefix="/api", tags=["Threads"])


@router.get("/threads", response_model=list[EmailOut])
@router.get("/threads/", response_model=list[EmailOut], include_in_schema=False)
async def list_all_threads(db: AsyncSession = Depends(get_db)):
    stmt = (
        select(Email)
        .options(joinedload(Email.thread))
        .order_by(Email.timestamp.desc())
        .limit(100)
    )
    result = await db.execute(stmt)
    emails = result.unique().scalars().all()
    return [EmailOut.model_validate(e) for e in emails]


@router.get("/threads/{contact_email}", response_model=list[EmailOut])
async def get_threads_by_contact(contact_email: str, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(Email)
        .join(Thread, Email.thread_id == Thread.id)
        .where(Thread.sender_email == contact_email)
        .options(joinedload(Email.thread))
        .order_by(Email.timestamp.asc())
    )
    result = await db.execute(stmt)
    emails = result.unique().scalars().all()
    return [EmailOut.model_validate(e) for e in emails]
