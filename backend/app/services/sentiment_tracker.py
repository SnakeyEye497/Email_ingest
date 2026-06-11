from sqlalchemy import select
from app.models.email import Email
from app.models.thread import Thread
from app.models.contact import Contact


SENTIMENT_WINDOW_SIZE = 5


async def get_sentiment_trend(sender_email: str, db) -> dict:
    """Get sentiment trend for a sender with moving average and deterioration detection"""
    stmt = (
        select(Email.sentiment_score)
        .join(Thread, Email.thread_id == Thread.id)
        .where(Thread.sender_email == sender_email)
        .where(Email.sentiment_score.isnot(None))
        .order_by(Email.timestamp.desc())
        .limit(SENTIMENT_WINDOW_SIZE)
    )
    result = await db.execute(stmt)
    scores = [row[0] for row in result.fetchall() if row[0] is not None]

    if not scores:
        return {"moving_average": None, "scores": [], "deterioration": False, "consecutive_negatives": 0}

    moving_average = sum(scores) / len(scores)
    deterioration = detect_deterioration(scores)
    consecutive_negatives = count_consecutive_negatives(scores)

    return {
        "moving_average": moving_average,
        "scores": scores,
        "deterioration": deterioration,
        "consecutive_negatives": consecutive_negatives,
    }


def detect_deterioration(scores: list[float]) -> bool:
    """Detect if sentiment is getting worse (recent < prior by 0.2+)"""
    if len(scores) < 4:
        return False
    recent = scores[:2]
    prior = scores[2:]
    recent_avg = sum(recent) / len(recent)
    prior_avg = sum(prior) / len(prior)
    return recent_avg < prior_avg - 0.2


def count_consecutive_negatives(scores: list[float], threshold: float = -0.3) -> int:
    """Count consecutive negative scores from most recent"""
    count = 0
    for score in scores:
        if score < threshold:
            count += 1
        else:
            break
    return count


async def should_escalate(sender_email: str, db) -> bool:
    """Check if sender should trigger escalation based on sentiment"""
    trend = await get_sentiment_trend(sender_email, db)
    
    # Escalate if deterioration detected
    if trend["deterioration"]:
        return True
    
    # Escalate if 3+ consecutive negative emails (Karen churn pattern)
    if trend["consecutive_negatives"] >= 3:
        return True

    stmt = select(Contact).where(Contact.email == sender_email)
    result = await db.execute(stmt)
    contact = result.scalar_one_or_none()
    if contact and contact.churn_risk_score > 0.7:
        return True

    return False
