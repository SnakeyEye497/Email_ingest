from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.email import Email
from app.models.action import Action

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/sentiment-trend/{sender_email}")
async def get_sentiment_trend(sender_email: str, db: AsyncSession = Depends(get_db)):
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    stmt = select(
        func.date_trunc("day", Email.timestamp).label("day"),
        func.avg(Email.sentiment_score).label("avg_sentiment"),
    ).where(
        Email.sender == sender_email,
        Email.sentiment_score.isnot(None),
        Email.timestamp >= thirty_days_ago,
    ).group_by(
        text("day")
    ).order_by(
        text("day")
    )
    result = await db.execute(stmt)
    rows = result.fetchall()
    return [{"date": str(row[0]), "avg_sentiment": float(row[1])} for row in rows]


@router.get("/category-breakdown")
async def get_category_breakdown(db: AsyncSession = Depends(get_db)):
    stmt = select(
        Email.category,
        func.count(Email.id).label("count"),
    ).where(
        Email.category.isnot(None),
    ).group_by(
        Email.category,
    ).order_by(
        func.count(Email.id).desc(),
    )
    result = await db.execute(stmt)
    rows = result.fetchall()
    return [{"category": row[0], "count": row[1]} for row in rows]


@router.get("/response-time")
async def get_response_time(db: AsyncSession = Depends(get_db)):
    stmt = select(
        func.avg(
            func.extract("epoch", Action.executed_at - Email.timestamp)
        ).label("avg_response_seconds"),
        func.min(
            func.extract("epoch", Action.executed_at - Email.timestamp)
        ).label("min_response_seconds"),
        func.max(
            func.extract("epoch", Action.executed_at - Email.timestamp)
        ).label("max_response_seconds"),
    ).select_from(
        Action
    ).join(
        Email, Action.email_id == Email.id
    ).where(
        Action.executed_at.isnot(None),
        Action.action_type == "Auto-Reply",
    )
    result = await db.execute(stmt)
    row = result.fetchone()
    if row and row[0] is not None:
        return {
            "avg_response_seconds": float(row[0]),
            "min_response_seconds": float(row[1]),
            "max_response_seconds": float(row[2]),
        }
    return {"avg_response_seconds": None, "min_response_seconds": None, "max_response_seconds": None}
