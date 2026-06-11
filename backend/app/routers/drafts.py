from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.action import Action
from app.models.email import Email
from app.schemas.email import ErrorResponse

router = APIRouter(prefix="/api/drafts", tags=["Drafts"])


@router.patch("/{email_id}")
async def approve_or_reject_draft(email_id: str, body: dict, db: AsyncSession = Depends(get_db)):
    stmt = select(Action).where(Action.email_id == email_id).order_by(Action.executed_at.desc().nullslast()).limit(1)
    result = await db.execute(stmt)
    action = result.scalar_one_or_none()
    if not action:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="DRAFT_NOT_FOUND",
                message=f"No action found for email {email_id}",
                details={"email_id": email_id},
            ).model_dump(),
        )

    approved = body.get("approved", False)
    action.is_approved = approved
    action.approved_by = body.get("approved_by", "system")

    await db.commit()
    return {
        "action_id": str(action.id),
        "email_id": email_id,
        "is_approved": action.is_approved,
        "approved_by": action.approved_by,
    }


@router.post("/{email_id}/send")
async def send_draft(email_id: str, db: AsyncSession = Depends(get_db)):
    stmt = select(Action).where(Action.email_id == email_id, Action.is_approved == True)
    result = await db.execute(stmt)
    action = result.scalar_one_or_none()
    if not action:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="APPROVED_DRAFT_NOT_FOUND",
                message=f"No approved draft found for email {email_id}",
                details={"email_id": email_id},
            ).model_dump(),
        )

    stmt = select(Email).where(Email.id == email_id)
    result = await db.execute(stmt)
    email = result.scalar_one_or_none()
    if email:
        email.status = "Replied"

    action.executed_at = datetime.now(timezone.utc)

    await db.commit()
    return {
        "status": "sent",
        "email_id": email_id,
        "action_id": str(action.id),
        "executed_at": action.executed_at.isoformat(),
    }
