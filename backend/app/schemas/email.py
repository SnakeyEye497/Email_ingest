from datetime import datetime
from pydantic import BaseModel, Field, EmailStr, field_validator, ConfigDict
import html
from uuid import UUID


class EmailIngestRequest(BaseModel):
    message_id: str = Field(..., min_length=1, max_length=500)
    thread_id: str = Field(..., min_length=1)
    sender: EmailStr
    subject: str = Field(default="")
    body: str = Field(default="")
    timestamp: datetime

    @field_validator("body")
    @classmethod
    def clean_body(cls, v: str) -> str:
        cleaned = html.unescape(v).strip()
        if len(cleaned) > 10000:
            cleaned = cleaned[:10000] + "\n[TRUNCATED — body exceeded 10,000 characters]"
        return cleaned


class EmailIngestResponse(BaseModel):
    status: str
    message_id: str
    job_id: str | None = None


class EmailOut(BaseModel):
    id: str
    thread_id: str
    message_id: str
    sender: str
    subject: str
    body: str
    timestamp: datetime
    sentiment_score: float | None = None
    category: str | None = None
    urgency: str | None = None
    requires_human: bool | None = None
    confidence: float | None = None
    status: str

    model_config = ConfigDict(from_attributes=True)

    @field_validator("id", "thread_id", mode="before")
    @classmethod
    def convert_uuid(cls, v):
        if isinstance(v, UUID):
            return str(v)
        return v


class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: dict | None = None
