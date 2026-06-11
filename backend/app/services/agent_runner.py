import json
import litellm
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.config import get_settings
from app.models.email import Email
from app.models.thread import Thread
from app.schemas.agent import ReActStep, AgentResult
from app.services import agent_tools
from app.services.rag_pipeline import retrieve_chunks


AGENT_SYSTEM_PROMPT = (
    "You are a support agent assistant using the ReAct pattern: Thought, Action, Action Input, Observation.\n"
    "Available tools:\n"
    "- search_knowledge_base: query(str) -> search RAG knowledge base\n"
    "- get_thread_history: sender_email(str) -> get email thread history\n"
    "- get_contact_profile: email(str) -> get contact profile\n"
    "- check_account_status: email(str) -> check billing/subscription status\n"
    "- draft_reply: context(str), tone(str), policy_refs(list[str]) -> draft a reply\n"
    "- escalate_to_human: email_id(str), reason(str), priority(str) -> escalate to human\n"
    "- create_internal_ticket: title(str), body(str), assignee(str) -> create ticket\n"
    "- scrape_public_sentiment: company_name(str) -> scrape sentiment\n"
    "- flag_for_legal: email_id(str), issue_type(str) -> flag for legal\n"
    "- send_auto_reply: email_id(str), draft_id(str) -> send auto reply\n"
    "- FINISH: summary(str) -> complete the task\n\n"
    "CRITICAL AUTO-REPLY RULES:\n"
    "⚠️ NEVER send auto-reply if:\n"
    "   1. Email urgency is 'Critical' or 'High' → MUST escalate_to_human\n"
    "   2. Email category is 'Legal', 'GDPR', 'Ransomware', 'Security' → MUST flag_for_legal AND escalate_to_human\n"
    "   3. Email contains legal keywords (gdpr, gdpr article, subject access, data deletion, etc)\n"
    "   4. Email contains ransomware keywords (bitcoin, ransom, encrypted, crypto, etc)\n"
    "   5. Sender has churn_risk_score > 0.8 → MUST escalate_to_human with high priority\n"
    "   6. Email sentiment is negative (sentiment_score < -0.3) → MUST escalate_to_human\n\n"
    "PROPER WORKFLOW:\n"
    "1. Always call get_thread_history FIRST to understand context\n"
    "2. Check email urgency and category from context\n"
    "3. If any guard rule triggered → escalate_to_human (never continue to draft_reply)\n"
    "4. Only after ALL checks pass → draft_reply → send_auto_reply\n"
    "5. If uncertain, always escalate → err on side of human review\n\n"
    "Maximum 6 steps. Respond in JSON format:\n"
    '{"thought": "...", "action": "tool_name", "action_input": {...}}\n'
    'When done, use action "FINISH" with action_input {"summary": "..."}.'
)


async def run_agent(email_id: str, db, redis, dry_run: bool = False) -> AgentResult:
    settings = get_settings()

    stmt = select(Email, Thread).join(Thread, Email.thread_id == Thread.id).where(Email.id == email_id)
    result = await db.execute(stmt)
    row = result.first()

    if not row:
        return AgentResult(
            steps=[],
            dry_run=dry_run,
            escalated=True,
            escalation_reason="Email not found",
        )

    email, thread = row

    if email.urgency == "Critical":
        await db.refresh(email)
        return AgentResult(
            steps=[],
            dry_run=dry_run,
            escalated=True,
            escalation_reason=f"Critical urgency detected — immediate escalation required",
        )

    steps: list[ReActStep] = []
    conversation = []
    tool_map = {
        "search_knowledge_base": lambda ai: retrieve_chunks(ai.get("query", ""), db, top_k=3),
        "get_thread_history": lambda ai: agent_tools.get_thread_history(ai.get("sender_email", ""), db),
        "get_contact_profile": lambda ai: agent_tools.get_contact_profile(ai.get("email", ""), db),
        "check_account_status": lambda ai: agent_tools.check_account_status(ai.get("email", ""), db),
        "draft_reply": lambda ai: agent_tools.draft_reply(ai.get("context", ""), ai.get("tone", "professional"), ai.get("policy_refs", [])),
        "escalate_to_human": lambda ai: agent_tools.escalate_to_human(ai.get("email_id", str(email.id)), ai.get("reason", ""), ai.get("priority", "High"), db=db),
        "create_internal_ticket": lambda ai: agent_tools.create_internal_ticket(ai.get("title", ""), ai.get("body", ""), ai.get("assignee", ""), email_id=str(email.id), db=db),
        "scrape_public_sentiment": lambda ai: agent_tools.scrape_public_sentiment(ai.get("company_name", ""), redis, db),
        "flag_for_legal": lambda ai: agent_tools.flag_for_legal(ai.get("email_id", str(email.id)), ai.get("issue_type", ""), db=db),
        "send_auto_reply": lambda ai: agent_tools.send_auto_reply(ai.get("email_id", str(email.id)), ai.get("draft_id", ""), db=db),
    }

    for step_num in range(settings.max_agent_steps):
        messages = [
            {"role": "system", "content": AGENT_SYSTEM_PROMPT},
            {"role": "user", "content": f"Handle email from {email.sender}: {email.subject}\n\n{email.body[:2000]}"},
        ]
        messages.extend(conversation)

        llm_response = await litellm.acompletion(
            model=settings.llm_model,
            messages=messages,
            response_format={"type": "json_object"},
            api_key=settings.llm_api_key,
        )

        raw = llm_response.choices[0].message.content
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            steps.append(ReActStep(
                step=step_num + 1,
                thought="Failed to parse LLM response",
                action="FINISH" if step_num == settings.max_agent_steps - 1 else "escalate_to_human",
                action_input={"summary": "LLM output parsing error", "reason": "Invalid JSON from LLM"},
                observation="JSON parse error",
            ))
            break

        thought = parsed.get("thought", "")
        action = parsed.get("action", "FINISH")
        action_input = parsed.get("action_input", {})

        if action == "FINISH":
            steps.append(ReActStep(
                step=step_num + 1,
                thought=thought,
                action=action,
                action_input=action_input,
                observation="Task completed",
            ))
            break

        if action not in tool_map:
            observation = f"Unknown tool: {action}"
        elif dry_run:
            observation = f"[DRY RUN — not executed] {action}({json.dumps(action_input)})"
        else:
            try:
                tool_fn = tool_map[action]

                if action == "search_knowledge_base":
                    obs = await tool_fn(action_input)
                    if isinstance(obs, list):
                        obs = json.dumps(obs, default=str)
                else:
                    obs = await tool_fn(action_input)

                observation = str(obs) if not isinstance(obs, str) else obs
            except Exception as e:
                observation = f"Tool error: {type(e).__name__}: {e}"

        steps.append(ReActStep(
            step=step_num + 1,
            thought=thought,
            action=action,
            action_input=action_input,
            observation=observation,
        ))

        conversation.append({"role": "assistant", "content": raw})
        conversation.append({"role": "user", "content": f"Observation: {observation}"})
    else:
        steps.append(ReActStep(
            step=settings.max_agent_steps + 1,
            thought="Maximum steps reached without completion",
            action="escalate_to_human",
            action_input={"reason": "Agent loop exhausted without FINISH", "priority": "High"},
            observation="Escalated to human",
        ))

    escalated = any(s.action == "escalate_to_human" for s in steps)
    escalation_reason = None
    for s in steps:
        if s.action == "escalate_to_human":
            if isinstance(s.action_input, dict):
                escalation_reason = s.action_input.get("reason", s.observation)
            else:
                escalation_reason = s.observation
            break

    last_finish = None
    for s in reversed(steps):
        if s.action == "FINISH":
            last_finish = s
            break

    summary = None
    if last_finish and isinstance(last_finish.action_input, dict):
        summary = last_finish.action_input.get("summary")

    return AgentResult(
        steps=steps,
        dry_run=dry_run,
        escalated=escalated,
        escalation_reason=escalation_reason,
        summary=summary,
    )
