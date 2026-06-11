import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Boolean, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base


class Action(Base):
    __tablename__ = "actions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email_id = Column(UUID(as_uuid=True), ForeignKey("emails.id", ondelete="CASCADE"), nullable=False)
    agent_reasoning_log = Column(JSONB)
    action_type = Column(String(30))
    proposed_content = Column(Text)
    is_approved = Column(Boolean, default=False)
    approved_by = Column(String(255))
    executed_at = Column(DateTime(timezone=True))
    escalation_priority = Column(String(10), default="High")  # P0, P1, High, Normal
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)

    __table_args__ = (
        CheckConstraint("action_type IN ('Auto-Reply','Escalate','Legal-Flag','Ticket-Created','Ignored')", name="ck_action_type"),
    )
