import json
from datetime import datetime
from sqlalchemy import select
from uuid import uuid4

from app.models.email import Email
from app.models.thread import Thread
from app.models.contact import Contact
from app.models.action import Action


async def get_thread_history(sender_email: str, db) -> str:
    stmt = (
        select(Email)
        .join(Thread, Email.thread_id == Thread.id)
        .where(Thread.sender_email == sender_email)
        .order_by(Email.timestamp.asc())
        .limit(20)
    )
    result = await db.execute(stmt)
    emails = result.scalars().all()

    if not emails:
        return f"No thread history found for {sender_email}"

    lines = []
    for e in emails:
        ts = e.timestamp.isoformat() if hasattr(e.timestamp, 'isoformat') else e.timestamp
        lines.append(f"[{ts}] {e.sender}: {e.subject} - {(e.body or '')[:200]}")
    return "Thread history:\n" + "\n".join(lines)


async def get_contact_profile(email: str, db) -> str:
    stmt = select(Contact).where(Contact.email == email)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()

    if not contact:
        return f"No contact profile found for {email}"

    return (
        f"Contact: {contact.name or 'N/A'}\n"
        f"Email: {contact.email}\n"
        f"Company: {contact.company or 'N/A'}\n"
        f"Status: {contact.status or 'N/A'}\n"
        f"Account Value: {contact.account_value or 0}\n"
        f"Churn Risk: {contact.churn_risk_score or 0.0}"
    )


async def check_account_status(email: str, db) -> str:
    stmt = select(Contact).where(Contact.email == email)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()

    if not contact:
        return f"No account found for {email}"

    return (
        f"Account Status: {contact.status or 'N/A'}\n"
        f"Account Value: ${contact.account_value or 0:,.2f}\n"
        f"Churn Risk Score: {contact.churn_risk_score or 0.0}\n"
        f"Last Contact: {contact.last_contact_at.isoformat() if contact.last_contact_at else 'N/A'}"
    )


async def draft_reply(context: str, tone: str, policy_refs: list[str]) -> str:
    refs = "\n".join(f"- {r}" for r in policy_refs) if policy_refs else "None"
    return (
        f"Draft Reply\n"
        f"Tone: {tone}\n"
        f"Context: {context}\n"
        f"Policy References:\n{refs}\n\n"
        f"[Draft reply generated -- pending approval]"
    )


async def escalate_to_human(email_id: str, reason: str, priority: str, db=None) -> str:
    if db:
        action = Action(
            email_id=email_id,
            agent_reasoning_log=[{
                "step": 0,
                "thought": f"Escalating due to: {reason}",
                "action": "escalate_to_human",
                "action_input": {"reason": reason, "priority": priority},
                "observation": "Escalation initiated"
            }],
            action_type="Escalate",
            proposed_content=reason,
            is_approved=False,
        )
        db.add(action)
        try:
            await db.commit()
        except:
            await db.rollback()

    return (
        f"Escalation Created\n"
        f"Email ID: {email_id}\n"
        f"Reason: {reason}\n"
        f"Priority: {priority}\n"
        f"Status: Pending human review"
    )


async def create_internal_ticket(title: str, body: str, assignee: str, email_id: str = None, db=None) -> str:
    if db and email_id:
        action = Action(
            email_id=email_id,
            agent_reasoning_log=[{
                "step": 0,
                "thought": f"Creating ticket: {title}",
                "action": "create_internal_ticket",
                "action_input": {"title": title, "body": body, "assignee": assignee},
                "observation": "Ticket created"
            }],
            action_type="Ticket",
            proposed_content=body[:500],
            is_approved=False,
        )
        db.add(action)
        try:
            await db.commit()
        except:
            await db.rollback()

    return (
        f"Ticket Created\n"
        f"Title: {title}\n"
        f"Assignee: {assignee}\n"
        f"Status: Open"
    )


async def scrape_public_sentiment(company_name: str, redis, db) -> str:
    from app.services.web_scraper import scrape_with_cache
    url = f"https://www.google.com/search?q={company_name}+reviews"
    result = await scrape_with_cache(company_name, url, redis, db)
    if result.get("fallback"):
        return f"Failed to scrape sentiment for {company_name}: {result.get('error', 'unknown error')}"
    data = result.get("data", result)
    return f"Public sentiment data for {company_name}: {json.dumps(data, default=str)[:1000]}"


async def flag_for_legal(email_id: str, issue_type: str, db=None) -> str:
    if db:
        action = Action(
            email_id=email_id,
            agent_reasoning_log=[{
                "step": 0,
                "thought": f"Flagging for legal review: {issue_type}",
                "action": "flag_for_legal",
                "action_input": {"issue_type": issue_type},
                "observation": "Legal flag created"
            }],
            action_type="Legal",
            proposed_content=f"Legal issue: {issue_type}",
            is_approved=False,
        )
        db.add(action)

        stmt = select(Email).where(Email.id == email_id)
        result = await db.execute(stmt)
        email = result.scalar_one_or_none()
        if email:
            email.requires_human = True
            email.status = "legal_review"

        try:
            await db.commit()
        except:
            await db.rollback()

    return (
        f"Legal Flag Created\n"
        f"Email ID: {email_id}\n"
        f"Issue Type: {issue_type}\n"
        f"Status: Flagged for legal review"
    )


async def send_auto_reply(email_id: str, draft_id: str, db=None) -> str:
    if db:
        stmt = select(Email).where(Email.id == email_id)
        result = await db.execute(stmt)
        email = result.scalar_one_or_none()

        if email:
            if email.category in ["Legal", "Ransomware", "GDPR"] or email.urgency == "Critical":
                return (
                    f"Auto-Reply BLOCKED\n"
                    f"Email ID: {email_id}\n"
                    f"Reason: Protected category ({email.category}) or critical urgency\n"
                    f"Status: Escalating instead"
                )

            action = Action(
                email_id=email_id,
                agent_reasoning_log=[{
                    "step": 0,
                    "thought": "Sending auto-reply",
                    "action": "send_auto_reply",
                    "action_input": {"draft_id": draft_id},
                    "observation": "Auto-reply sent"
                }],
                action_type="Auto-Reply",
                proposed_content=f"Draft ID: {draft_id}",
                is_approved=True,
            )
            db.add(action)
            email.status = "auto_replied"

            try:
                await db.commit()
            except:
                await db.rollback()

    return (
        f"Auto-Reply Sent\n"
        f"Email ID: {email_id}\n"
        f"Draft ID: {draft_id}\n"
        f"Status: Delivered"
    )
