from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.contact import Contact
from app.schemas.email import ErrorResponse

router = APIRouter(prefix="/api/contacts", tags=["Contacts"])


@router.get("/{email}")
async def get_contact(email: str, db: AsyncSession = Depends(get_db)):
    stmt = select(Contact).where(Contact.email == email)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="CONTACT_NOT_FOUND",
                message=f"Contact with email {email} not found",
                details={"email": email},
            ).model_dump(),
        )
    return {
        "id": str(contact.id),
        "email": contact.email,
        "name": contact.name,
        "company": contact.company,
        "status": contact.status,
        "account_value": float(contact.account_value) if contact.account_value else 0.0,
        "churn_risk_score": contact.churn_risk_score,
        "created_at": contact.created_at.isoformat() if contact.created_at else None,
        "last_contact_at": contact.last_contact_at.isoformat() if contact.last_contact_at else None,
    }


@router.patch("/{email}")
async def update_contact(email: str, updates: dict, db: AsyncSession = Depends(get_db)):
    stmt = select(Contact).where(Contact.email == email)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()
    if not contact:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="CONTACT_NOT_FOUND",
                message=f"Contact with email {email} not found",
                details={"email": email},
            ).model_dump(),
        )
    allowed_fields = {"status", "account_value", "churn_risk_score", "name", "company"}
    for field, value in updates.items():
        if field in allowed_fields:
            setattr(contact, field, value)
    await db.commit()
    await db.refresh(contact)
    return {
        "id": str(contact.id),
        "email": contact.email,
        "name": contact.name,
        "company": contact.company,
        "status": contact.status,
        "account_value": float(contact.account_value) if contact.account_value else 0.0,
        "churn_risk_score": contact.churn_risk_score,
    }
