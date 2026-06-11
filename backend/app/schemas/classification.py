from pydantic import BaseModel


class DetectedEntities(BaseModel):
    order_ids: list[str] = []
    ticket_ids: list[str] = []
    monetary_amounts: list[str] = []
    deadlines: list[str] = []
    products_mentioned: list[str] = []


class ClassificationResult(BaseModel):
    category: str
    sentiment: str
    sentiment_score: float
    urgency: str
    requires_human: bool
    escalation_reason: str | None = None
    suggested_reply: str | None = None
    confidence: float
    detected_entities: DetectedEntities = DetectedEntities()
    policy_citations: list[str] = []
