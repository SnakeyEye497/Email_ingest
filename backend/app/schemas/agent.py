from pydantic import BaseModel


class ReActStep(BaseModel):
    step: int
    thought: str
    action: str
    action_input: dict | str
    observation: str | None = None


class AgentResult(BaseModel):
    steps: list[ReActStep]
    dry_run: bool = False
    escalated: bool = False
    escalation_reason: str | None = None
    summary: str | None = None


class AgentDryRunRequest(BaseModel):
    email_id: str
