import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, ForeignKey, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Thread(Base):
    __tablename__ = "threads"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    thread_id = Column(String(255), unique=True, nullable=False)
    subject = Column(Text)
    sender_email = Column(String(255), ForeignKey("contacts.email", ondelete="CASCADE"), nullable=False)
    first_seen_at = Column(DateTime(timezone=True), nullable=False)
    last_updated_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(20), default="Open")
    assigned_to = Column(String(255))

    __table_args__ = (
        CheckConstraint("status IN ('Open','Resolved','Escalated','Ignored')", name="ck_thread_status"),
    )
