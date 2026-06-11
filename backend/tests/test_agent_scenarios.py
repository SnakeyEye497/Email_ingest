import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.schemas.agent import ReActStep, AgentResult
from app.schemas.classification import ClassificationResult, DetectedEntities


def test_react_step_schema():
    step = ReActStep(
        step=1,
        thought="I need to check thread history first",
        action="get_thread_history",
        action_input={"sender_email": "test@example.com"},
        observation="Found 3 previous emails",
    )
    assert step.step == 1
    assert step.action == "get_thread_history"
    assert step.observation == "Found 3 previous emails"


def test_agent_result_schema():
    steps = [
        ReActStep(
            step=1,
            thought="Check history",
            action="get_thread_history",
            action_input={"sender_email": "bob@acme.com"},
            observation="No previous emails",
        ),
        ReActStep(
            step=2,
            thought="Reply to customer",
            action="FINISH",
            action_input={"summary": "Resolved billing inquiry"},
            observation=None,
        ),
    ]
    result = AgentResult(steps=steps, dry_run=False)
    assert len(result.steps) == 2
    assert result.dry_run is False
    assert result.escalated is False


def test_agent_result_escalated():
    result = AgentResult(
        steps=[],
        dry_run=False,
        escalated=True,
        escalation_reason="Critical urgency — auto-escalated",
    )
    assert result.escalated is True
    assert "Critical" in result.escalation_reason


def test_classification_result_schema():
    result = ClassificationResult(
        category="Complaint",
        sentiment="Negative",
        sentiment_score=-0.8,
        urgency="High",
        requires_human=True,
        escalation_reason="Customer threatening public review",
        confidence=0.95,
        detected_entities=DetectedEntities(
            monetary_amounts=["$499"],
            products_mentioned=["Enterprise Plan"],
        ),
        policy_citations=["escalation_matrix.md: public review threat requires VP-level escalation"],
    )
    assert result.category == "Complaint"
    assert result.requires_human is True
    assert result.urgency == "High"
    assert result.detected_entities.monetary_amounts == ["$499"]


def test_classification_low_confidence():
    result = ClassificationResult(
        category="Inquiry",
        sentiment="Neutral",
        sentiment_score=0.0,
        urgency="Low",
        requires_human=True,
        escalation_reason="Low confidence classification — human review required",
        confidence=0.45,
    )
    assert result.confidence < 0.70
    assert result.requires_human is True


def test_critical_urgency_no_suggested_reply():
    result = ClassificationResult(
        category="Legal",
        sentiment="Negative",
        sentiment_score=-0.9,
        urgency="Critical",
        requires_human=True,
        escalation_reason="Legal threat detected",
        suggested_reply=None,
        confidence=0.98,
    )
    assert result.urgency == "Critical"
    assert result.suggested_reply is None


def test_dry_run_agent_result():
    steps = [
        ReActStep(
            step=1,
            thought="Check knowledge base",
            action="search_knowledge_base",
            action_input={"query": "refund policy"},
            observation="[DRY RUN — not executed]",
        ),
    ]
    result = AgentResult(steps=steps, dry_run=True)
    assert result.dry_run is True
    assert result.steps[0].observation == "[DRY RUN — not executed]"


def test_detected_entities_defaults():
    result = ClassificationResult(
        category="Bug Report",
        sentiment="Negative",
        sentiment_score=-0.5,
        urgency="Medium",
        requires_human=True,
        escalation_reason="Need engineering review",
        confidence=0.82,
    )
    assert result.detected_entities.order_ids == []
    assert result.detected_entities.ticket_ids == []
    assert result.detected_entities.monetary_amounts == []
