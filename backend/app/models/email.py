import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Float, Boolean, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.database import Base


class Email(Base):
    __tablename__ = "emails"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(UUID(as_uuid=True), ForeignKey("threads.id", ondelete="CASCADE"), nullable=False)
    message_id = Column(String(500), unique=True, nullable=False)
    sender = Column(String(255), nullable=False)
    subject = Column(Text)
    body = Column(Text)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    sentiment_score = Column(Float)
    category = Column(String(50))
    urgency = Column(String(20))
    requires_human = Column(Boolean)
    confidence = Column(Float)
    raw_entities = Column(JSONB, default={})
    status = Column(String(20), default="Received")

    thread = relationship("Thread", backref="emails")

    __table_args__ = (
        CheckConstraint("status IN ('Received','Processing','Replied','Escalated','Ignored')", name="ck_email_status"),
    )
