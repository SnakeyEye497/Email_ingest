import json
import litellm
from app.config import get_settings
from app.schemas.classification import ClassificationResult, DetectedEntities


CLASSIFICATION_SYSTEM_PROMPT = (
    "You are an email classification assistant. "
    "Given an email, thread history, and RAG context, classify the email and return a JSON object with exactly this schema:\n"
    "{\n"
    '  "category": "Complaint" | "Inquiry" | "Bug Report" | "Feature Request" | "Compliance" | "Legal" | "Billing" | "Spam" | "Internal" | "Other",\n'
    '  "sentiment": "Positive" | "Neutral" | "Negative" | "Mixed",\n'
    '  "sentiment_score": <float between -1.0 and 1.0>,\n'
    '  "urgency": "Critical" | "High" | "Medium" | "Low",\n'
    '  "requires_human": <true or false>,\n'
    '  "escalation_reason": "<reason or null>",\n'
    '  "suggested_reply": "<reply text or null>",\n'
    '  "confidence": <float between 0.0 and 1.0>,\n'
    '  "detected_entities": {\n'
    '    "order_ids": ["..."],\n'
    '    "ticket_ids": ["..."],\n'
    '    "monetary_amounts": ["..."],\n'
    '    "deadlines": ["..."],\n'
    '    "products_mentioned": ["..."]\n'
    '  },\n'
    '  "policy_citations": ["..."]\n'
    "}\n"
    "Conflict resolution rules:\n"
    "- If sentiment is Positive but the body contains refund/complaint keywords, prefer Negative sentiment and set sentiment_score <= 0.\n"
    "- If confidence < 0.7, set requires_human = true and provide escalation_reason.\n"
    "- If category is Legal, Compliance, or the body mentions legal action, always set requires_human = true.\n"
    "- If any detected entity contains 'ransomware', 'data breach', 'unauthorized access', or 'legal threat', set category to 'Legal', urgency to 'Critical', requires_human to true, and do not provide a suggested_reply.\n"
    "- For Critical urgency, do NOT include a suggested_reply."
)


async def classify_email(email, thread_history: list | None = None, rag_chunks: list | None = None) -> ClassificationResult:
    settings = get_settings()

    thread_text = ""
    if thread_history:
        parts = []
        for msg in thread_history:
            sender = getattr(msg, "sender", "unknown")
            body = getattr(msg, "body", "")
            parts.append(f"From: {sender}\n{body}")
        thread_text = "\n---\n".join(parts)

    rag_text = ""
    if rag_chunks:
        chunks = []
        for c in rag_chunks:
            if isinstance(c, dict):
                chunks.append(c.get("chunk_text", ""))
            else:
                chunks.append(str(c))
        rag_text = "\n".join(chunks)

    body = getattr(email, "body", str(email))
    subject = getattr(email, "subject", "")

    user_content = f"Subject: {subject}\n\nBody:\n{body}"
    if thread_text:
        user_content = f"Thread History:\n{thread_text}\n\n---\n\n{user_content}"
    if rag_text:
        user_content = f"RAG Context:\n{rag_text}\n\n---\n\n{user_content}"

    response = await litellm.acompletion(
        model=settings.llm_model,
        messages=[
            {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        response_format={"type": "json_object"},
        api_key=settings.llm_api_key,
    )

    raw = response.choices[0].message.content
    data = json.loads(raw)

    entities_data = data.get("detected_entities", {})
    entities = DetectedEntities(
        order_ids=entities_data.get("order_ids", []),
        ticket_ids=entities_data.get("ticket_ids", []),
        monetary_amounts=entities_data.get("monetary_amounts", []),
        deadlines=entities_data.get("deadlines", []),
        products_mentioned=entities_data.get("products_mentioned", []),
    )

    return ClassificationResult(
        category=data.get("category", "Other"),
        sentiment=data.get("sentiment", "Neutral"),
        sentiment_score=data.get("sentiment_score", 0.0),
        urgency=data.get("urgency", "Low"),
        requires_human=data.get("requires_human", False),
        escalation_reason=data.get("escalation_reason"),
        suggested_reply=data.get("suggested_reply"),
        confidence=data.get("confidence", 0.0),
        detected_entities=entities,
        policy_citations=data.get("policy_citations", []),
    )
