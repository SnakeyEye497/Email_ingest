import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, Numeric, DateTime, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID
from app.database import Base


class Contact(Base):
    __tablename__ = "contacts"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255))
    company = Column(String(255))
    status = Column(String(20), default="Active")
    account_value = Column(Numeric(12, 2), default=0)
    churn_risk_score = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    last_contact_at = Column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("status IN ('VIP','Blocked','Active','Churned')", name="ck_contact_status"),
    )
