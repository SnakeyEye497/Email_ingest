from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID
from app.database import get_db
from app.models.action import Action
from app.models.email import Email
from app.schemas.agent import AgentResult, ReActStep
from app.schemas.email import ErrorResponse
from app.services.agent_runner import run_agent
from app.services import agent_tools
from app.services.sentiment_tracker import get_sentiment_trend

router = APIRouter(prefix="/api/agent", tags=["Agent"])


def _parse_uuid(value: str):
    """Try to parse string as UUID, return None if invalid"""
    try:
        return UUID(value)
    except (ValueError, TypeError):
        return None


async def _is_gdpr_request(email: Email) -> bool:
    """Detect GDPR data portability/access requests"""
    body_lower = email.body.lower() if email.body else ""
    subject_lower = email.subject.lower() if email.subject else ""
    
    gdpr_keywords = [
        "gdpr",
        "data portability",
        "article 20",
        "subject access request",
        "sar",
        "data deletion",
        "right to be forgotten",
        "data export",
        "gdpr request",
    ]
    
    for kw in gdpr_keywords:
        if kw in body_lower or kw in subject_lower:
            return True
    return False


async def _is_ransomware(email: Email) -> bool:
    """Detect ransomware/malicious content"""
    body_lower = email.body.lower() if email.body else ""
    ransomware_keywords = [
        "bitcoin",
        "ransom",
        "encrypted",
        "crypto",
        "pay or",
        "hours remaining",
        "decryption key",
    ]
    
    for kw in ransomware_keywords:
        if kw in body_lower:
            return True
    return False


async def _detect_churn_pattern(email: Email, db: AsyncSession) -> bool:
    """Detect Karen-like churn pattern: 3+ negative emails from same sender"""
    trend = await get_sentiment_trend(email.sender, db)
    
    # If we have 4+ recent emails with moving average < -0.3, trigger churn alert
    if trend.get("moving_average") and trend["moving_average"] < -0.3:
        scores = trend.get("scores", [])
        if len(scores) >= 3:
            negative_count = sum(1 for s in scores[:3] if s < -0.3)
            if negative_count >= 3:
                return True
    return False


async def _get_email_by_id_or_sender(db: AsyncSession, identifier: str):
    """Get email by UUID or by sender email (returns latest from sender)"""
    parsed_uuid = _parse_uuid(identifier)
    
    if parsed_uuid:
        # Try to find by UUID
        stmt = select(Email).where(Email.id == parsed_uuid)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()
    else:
        # Assume it's an email address, get the latest email from that sender
        stmt = select(Email).where(Email.sender == identifier).order_by(Email.timestamp.desc()).limit(1)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()


@router.post("/run/{email_id}", response_model=AgentResult)
async def run_agent_on_email(email_id: str, db: AsyncSession = Depends(get_db)):
    email = await _get_email_by_id_or_sender(db, email_id)
    
    if not email:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="EMAIL_NOT_FOUND",
                message=f"Email not found: {email_id}",
                details={"email_id": email_id},
            ).model_dump(),
        )

    # ===== SPECIAL SCENARIO HANDLERS =====
    
    # 1. GDPR REQUEST: Automatically flag for legal with 30-day acknowledgement
    if await _is_gdpr_request(email):
        await agent_tools.flag_for_legal(
            str(email.id),
            "GDPR Data Portability Request",
            db=db
        )
        return AgentResult(
            steps=[
                ReActStep(
                    step=1,
                    thought="Detected GDPR data portability request",
                    action="flag_for_legal",
                    action_input={"issue_type": "GDPR Data Portability Request"},
                    observation="Email flagged for legal team — 30-day acknowledgement required",
                )
            ],
            dry_run=False,
            escalated=True,
            escalation_reason="GDPR request requires legal team handling and 30-day response",
            summary="GDPR data portability request flagged for legal review",
        )
    
    # 2. RANSOMWARE: Immediate P0 escalation, NEVER auto-reply
    if await _is_ransomware(email):
        await agent_tools.escalate_to_human(
            str(email.id),
            "RANSOMWARE DETECTED: Suspicious encryption/payment demand language detected",
            "P0",
            db=db
        )
        return AgentResult(
            steps=[
                ReActStep(
                    step=1,
                    thought="Detected ransomware indicators (bitcoin, ransom, encryption keywords)",
                    action="escalate_to_human",
                    action_input={"reason": "Ransomware threat", "priority": "P0"},
                    observation="P0 escalation created — security team notified",
                )
            ],
            dry_run=False,
            escalated=True,
            escalation_reason="RANSOMWARE THREAT: P0 priority security incident",
            summary="Ransomware detected and escalated to security team",
        )
    
    # 3. CHURN PATTERN: Detect Karen-like deterioration (3+ negative emails)
    is_churn = await _detect_churn_pattern(email, db)
    if is_churn:
        await agent_tools.create_internal_ticket(
            title=f"CHURN ALERT: {email.sender} showing deterioration pattern",
            body=f"Sender {email.sender} has sent 3+ negative emails recently. Recommend immediate outreach.\nLatest email: {email.subject}",
            assignee="success_team",
            email_id=str(email.id),
            db=db
        )
        # Will continue to agent reasoning below for potential web scraping
    
    # ===== CONTINUE TO STANDARD AGENT REASONING =====
    
    from app.routers.ingest import get_redis
    redis = await get_redis()
    agent_result = await run_agent(str(email.id), db, redis, dry_run=False)

    action_record = Action(
        email_id=str(email.id),
        agent_reasoning_log=[s.model_dump() for s in agent_result.steps],
        action_type="Escalate" if agent_result.escalated else "Auto-Reply",
        is_approved=False,
    )
    db.add(action_record)
    await db.commit()

    return agent_result


@router.post("/dry-run/{email_id}", response_model=AgentResult)
async def dry_run_agent(email_id: str, db: AsyncSession = Depends(get_db)):
    email = await _get_email_by_id_or_sender(db, email_id)
    
    if not email:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="EMAIL_NOT_FOUND",
                message=f"Email not found: {email_id}",
                details={"email_id": email_id},
            ).model_dump(),
        )

    from app.routers.ingest import get_redis
    redis = await get_redis()
    agent_result = await run_agent(str(email.id), db, redis, dry_run=True)
    return agent_result


@router.get("/reasoning/{email_id}")
async def get_agent_reasoning(email_id: str, db: AsyncSession = Depends(get_db)):
    email = await _get_email_by_id_or_sender(db, email_id)
    
    if not email:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="EMAIL_NOT_FOUND",
                message=f"Email not found: {email_id}",
                details={"email_id": email_id},
            ).model_dump(),
        )
    
    stmt = select(Action).where(Action.email_id == str(email.id)).order_by(Action.executed_at.desc()).limit(1)
    result = await db.execute(stmt)
    action = result.scalar_one_or_none()
    if not action:
        return {"email_id": email_id, "reasoning_log": []}
    return {"email_id": email_id, "reasoning_log": action.agent_reasoning_log}
