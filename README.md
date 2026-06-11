# SenAI Agentic CRM Intelligence Platform — Implementation Blueprint

> **Purpose of this document**: This README is a complete implementation blueprint. Every technology choice is justified with explicit reasoning tied to the SenAI assessment rubric, performance metrics, and architectural trade-offs. An LLM implementing this system should treat every section as a specification, not a suggestion.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Tech Stack — Full Decision Matrix](#2-tech-stack--full-decision-matrix)
3. [Repository Structure](#3-repository-structure)
4. [Component-by-Component Implementation Guide](#4-component-by-component-implementation-guide)
   - [4.1 Email Ingestion Pipeline](#41-email-ingestion-pipeline)
   - [4.2 Heuristic Pre-filter](#42-heuristic-pre-filter)
   - [4.3 LLM Classification Engine](#43-llm-classification-engine)
   - [4.4 RAG Pipeline](#44-rag-pipeline)
   - [4.5 Autonomous Triage Agent](#45-autonomous-triage-agent)
   - [4.6 Web Intelligence Module](#46-web-intelligence-module)
   - [4.7 Database Schema](#47-database-schema)
   - [4.8 FastAPI Backend](#48-fastapi-backend)
   - [4.9 Frontend Dashboard](#49-frontend-dashboard)
5. [Special Scenario Handling](#5-special-scenario-handling)
6. [Environment Variables](#6-environment-variables)
7. [Seeding the Knowledge Base](#7-seeding-the-knowledge-base)
8. [Running the Email Simulation](#8-running-the-email-simulation)
9. [Performance Benchmarks](#9-performance-benchmarks)
10. [Known Limitations & Scale-Up Path](#10-known-limitations--scale-up-path)
11. [Architecture Decisions & Trade-offs](#11-architecture-decisions--trade-offs)

---

## 1. System Overview

This system is a production-grade AI-powered CRM that autonomously:
- Receives and validates emails in real time
- Filters spam, security threats, and internal mail in under 10ms
- Classifies emails using an LLM with full thread history + retrieved policy context
- Runs an autonomous ReAct agent to decide actions (reply, escalate, create ticket, flag legal)
- Tracks sentiment trends per sender and fires escalation alerts on deterioration
- Scrapes live public reputation signals (G2, Trustpilot) for reputation-sensitive emails
- Exposes a full REST + WebSocket API
- Renders a React dashboard with inbox, thread workspace, and analytics views

**Dataset**: `email-data-advanced.json` — 60 emails, 30+ named threads, all scenarios described in SenAI assessment section 2.

**Critical constraint from SenAI docs (Section 11 — Automatic Disqualifiers)**:
- NEVER auto-reply to: spam, ransomware, legal cease-and-desist, GDPR requests
- NEVER classify GDPR request as generic Inquiry — must flag legal
- MUST handle duplicate `message_id` idempotently
- MUST produce agent reasoning traces — no black-box decisions
- MUST handle malformed email payloads with descriptive errors

---

## 2. Tech Stack — Full Decision Matrix

### 2.1 Backend Framework — FastAPI (Python)

**Choice**: FastAPI  
**Alternatives considered**: Express.js (Node), Django REST Framework, Flask

**Why FastAPI**:
- Native `async/await` support is essential because this system makes concurrent LLM API calls, DB queries, and web scraping simultaneously. A synchronous framework would block on every LLM call (avg ~2–4s latency).
- Automatic OpenAPI/Swagger spec generation from type hints — SenAI assessment section 13 explicitly requires `swagger.yaml` or `openapi.json`. With FastAPI this is zero additional work.
- Pydantic v2 models enforce the strict input schema SenAI requires at `POST /api/ingest` (section 3: "validates schema; rejects malformed input with descriptive errors"). Pydantic raises structured `ValidationError` objects that map directly to SenAI's required error envelope format (`error_code`, `message`, `details`).
- Python ecosystem has the best LLM tooling (LangChain, LiteLLM, sentence-transformers, httpx) — all needed for RAG and agent layers.

**Why not Express.js**: Node has excellent async I/O, but the Python ML ecosystem (sentence-transformers for embeddings, pgvector client, LangChain) has no equivalent in Node. You'd spend days bridging gaps.

**Why not Django**: Django ORM does not support pgvector natively without heavy patching. FastAPI + SQLAlchemy + pgvector is a well-documented stack.

---

### 2.2 Database — PostgreSQL 16 + pgvector extension

**Choice**: PostgreSQL 16 with `pgvector` extension  
**Alternatives considered**: PostgreSQL + Pinecone (separate vector DB), PostgreSQL + Chroma, PostgreSQL + Weaviate

**Why PostgreSQL**:
- SenAI assessment section 8 requires 7 specific normalized tables with foreign keys, JSON columns, and vector columns in the same schema. Using a separate vector DB (Pinecone, Chroma) means managing two databases, two connection pools, and two migration systems — massive complexity for a 2–3 day project.
- Section 8 performance requirements: `GET /threads/{contact_email}` must return in `<100ms` for threads up to 50 emails. This is a relational JOIN query — `threads JOIN emails WHERE sender_email = X ORDER BY timestamp`. PostgreSQL with a composite index on `(sender_email, timestamp)` handles this in 5–15ms.
- `pgvector` adds a `vector(1536)` column type to any table and supports `ivfflat` and `hnsw` indexes. SenAI section 8 requires vector similarity search in `<200ms` for top-3 chunks. With HNSW index on `knowledge_chunks.embedding`, this is achievable at ~10–50ms even on a laptop.
- Single backup, single connection string, single migration system (Alembic).

**Why not Pinecone**: Pinecone is a managed cloud service. It costs money per query, requires an API key, cannot be run locally for the demo, and does not support the relational queries the system also needs. The evaluator running your repo locally would need to set up a Pinecone account.

**Why not Chroma**: Chroma is excellent for pure RAG prototyping but has no SQL layer, no foreign keys, no audit log, no JSON columns. You'd still need PostgreSQL for everything else.

**pgvector HNSW vs IVFFlat**:
- Use `hnsw` for this workload. The knowledge base has ~50–100 chunks (6 documents × ~10–15 chunks each). IVFFlat requires specifying `lists` (number of clusters) and performs poorly on small datasets. HNSW has no such requirement and gives better recall at small scale.
- Index creation: `CREATE INDEX ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);`

---

### 2.3 Queue & Cache — Redis 7

**Choice**: Redis 7  
**Alternatives considered**: In-memory Python queue (deque), RabbitMQ, Celery + Redis

**Why Redis**:
- SenAI section 3 requires a priority queue for email ingestion. Redis `ZADD` (sorted set) with a float score is the canonical priority queue implementation — O(log N) insert, O(1) pop of highest priority item.
- SenAI section 7 (Web Intelligence) requires a 6-hour caching layer for scrape results to avoid rate limiting. Redis `SET key value EX 21600` (TTL = 6 hours in seconds) is exactly this. Zero additional code for cache expiry.
- Redis pub/sub enables the bonus WebSocket streaming requirement — agent decision events can be published to a Redis channel and consumed by the WebSocket handler.
- Deduplication check for `message_id` (SenAI section 3): `SET msg:{message_id} 1 NX EX 86400` — atomic check-and-set, returns nil if already exists.

**Why not RabbitMQ**: Overkill for 60 emails. RabbitMQ requires its own server, management UI, and AMQP client. Redis handles both queue and cache in one process.

**Why not Celery**: Celery is a task queue framework built on top of Redis/RabbitMQ. For this project it adds abstraction without benefit — direct Redis sorted set gives full control over priority scoring which SenAI requires.

---

### 2.4 LLM — Anthropic Claude via API (claude-sonnet-4-20250514)

**Choice**: Anthropic Claude Sonnet 4  
**Alternatives considered**: OpenAI GPT-4o, Google Gemini 1.5 Pro, local Ollama (Llama 3)

**Why Claude Sonnet 4**:
- SenAI section 4 Layer 2 requires structured JSON output with 10+ fields including nested objects (`detected_entities`). Claude has excellent instruction-following for structured output — lower hallucination rate on schema compliance compared to smaller models.
- The assessment requires handling "conflicting signals" (section 4 challenge). Claude's chain-of-thought reasoning is strong for resolving multi-signal ambiguity and producing a defensible `confidence` score.
- Context window: Claude Sonnet 4 supports 200K tokens. SenAI requires injecting full thread history + RAG chunks + system prompt into every classification call. For a 5-email thread + 3 RAG chunks + system prompt, that is ~3,000–5,000 tokens — well within limits.
- `confidence` scoring: Claude can be prompted to output calibrated confidence scores (0.0–1.0). SenAI section 4 requires auto-flagging for human review when confidence < 0.70.

**Why not GPT-4o**: Both are excellent. Claude is chosen here for its longer context window and slightly better instruction-following on structured output. Either works — document your choice.

**Why not Ollama/local models**: SenAI section 4 requires sub-second heuristic filtering but does NOT require LLM inference to be fast — it's async. However, local Llama 3 (8B or 70B) would produce significantly lower quality structured output and worse conflict resolution. Given this is an evaluation submission, quality of AI output is weighted at 25% (highest single criterion) — do not compromise it with a local model.

**LLM call pattern**: Use `litellm` as the abstraction layer. This lets you swap `anthropic/claude-sonnet-4-20250514` to `openai/gpt-4o` with one config change. LiteLLM handles retry logic, rate limit backoff, and cost tracking.

---

### 2.5 Embeddings — sentence-transformers (all-MiniLM-L6-v2)

**Choice**: `sentence-transformers/all-MiniLM-L6-v2` (local, no API cost)  
**Alternatives considered**: OpenAI `text-embedding-3-small`, Cohere Embed v3, BGE-M3

**Why all-MiniLM-L6-v2**:
- Runs fully locally — no API cost for embedding 50–100 knowledge chunks. The knowledge base is embedded once at seed time and rarely re-embedded.
- 384-dimensional vectors. SenAI's `<200ms` vector search requirement (section 8) is trivially met at this dimensionality with HNSW index.
- Strong performance on semantic similarity for English policy documents. MTEB benchmark score: 56.2 on retrieval tasks — sufficient for short policy doc retrieval where queries are specific (e.g. "refund policy 14 days").
- `sentence-transformers` library installs with `pip install sentence-transformers` — no account, no API key, works offline.

**Trade-off**: OpenAI `text-embedding-3-small` (1536 dims) has higher retrieval quality (MTEB ~62) but costs money per query and requires an API key. For a 6-document knowledge base this quality difference is not observable. At production scale (10,000+ documents) the trade-off reverses — document this in README.

**Why not BGE-M3**: Excellent model but 1024 dims and higher memory footprint. Unnecessary for this dataset size.

---

### 2.6 Agent Framework — Custom ReAct Loop (no LangChain agents)

**Choice**: Custom ReAct loop implementation  
**Alternatives considered**: LangChain AgentExecutor, LangGraph, AutoGen, CrewAI

**Why custom ReAct loop**:
- SenAI section 6 requires: "Each agent run must produce a structured reasoning log stored in DB showing: Thought → Action → Observation → Next." LangChain's AgentExecutor produces reasoning traces but in a format that requires parsing before DB storage. A custom loop produces exactly the schema you define.
- Max 6 tool calls enforcement (SenAI section 6): LangChain's `max_iterations` parameter exists but its behavior at the limit (what it returns, whether it escalates) is framework-defined. Custom loop gives you explicit control: `if step_count >= 6: escalate_to_human(reasoning_summary)`.
- Dry-run mode (SenAI section 6): trivial with a custom loop — pass `dry_run=True`, collect the plan, return without executing. Implementing dry-run cleanly in LangChain requires monkey-patching tool execution.
- `Critical urgency → never auto-reply` rule (SenAI section 6): in a custom loop this is a single `if` statement checked before any `send_auto_reply` tool call. In LangChain you'd need a custom callback handler.

**Trade-off**: LangChain provides built-in tool schemas, retry logic, and streaming. These are real benefits at production scale. For this evaluation, the explicit reasoning trace requirement makes custom implementation cleaner to demo and explain. Document: "At scale, migrate to LangGraph for its native state management and streaming."

**ReAct loop pseudocode** (implement exactly this structure):
```python
async def run_agent(email_id: str, dry_run: bool = False) -> AgentResult:
    email = await get_email_with_thread(email_id)
    
    # CRITICAL: never agent-process Critical emails without human
    if email.urgency == "Critical":
        return await escalate_to_human(email_id, "Critical urgency — auto-escalated", priority="P0")
    
    steps = []
    context = build_initial_context(email)
    
    for step_num in range(1, 7):  # max 6 steps — SenAI section 6
        thought_action = await llm_think(context, available_tools)
        
        step = ReActStep(
            step=step_num,
            thought=thought_action.thought,
            action=thought_action.action,
            action_input=thought_action.action_input,
        )
        
        if dry_run:
            step.observation = "[DRY RUN — not executed]"
            steps.append(step)
            if thought_action.action == "FINISH":
                break
            continue
        
        observation = await execute_tool(thought_action.action, thought_action.action_input)
        step.observation = observation
        steps.append(step)
        
        context = update_context(context, step)
        
        if thought_action.action == "FINISH":
            break
    else:
        # Exhausted 6 steps — SenAI requires escalation
        return await escalate_to_human(
            email_id,
            reason=f"Agent could not resolve in 6 steps. Last thought: {steps[-1].thought}",
            reasoning_log=steps
        )
    
    await store_reasoning_log(email_id, steps)
    return AgentResult(steps=steps, dry_run=dry_run)
```

---

### 2.7 Web Scraping — httpx + BeautifulSoup4

**Choice**: `httpx` (async HTTP) + `BeautifulSoup4` (HTML parsing)  
**Alternatives considered**: Playwright (headless browser), Scrapy, requests + bs4

**Why httpx + BeautifulSoup4**:
- SenAI section 7 requires: "Async scraping — must not block the main processing pipeline." `httpx.AsyncClient` is a drop-in async HTTP client for Python. Scraping runs in a background `asyncio.Task`, completely non-blocking.
- SenAI section 7 requires: "Handle scraping failures gracefully — agent should proceed without web data if scrape fails." `httpx` raises `httpx.RequestError` and `httpx.HTTPStatusError` — both catchable with `try/except`, after which the agent proceeds without the `market_intelligence` block.
- SenAI section 7 requires: "robots.txt compliance check before scraping any domain." `httpx` can fetch `https://domain.com/robots.txt` and `urllib.robotparser.RobotFileParser` parses it. Two lines of code.
- BeautifulSoup4 is the standard Python HTML parser — well-documented, battle-tested, no browser dependency.

**Why not Playwright**: Playwright launches a full Chromium/Firefox instance. That is ~300MB of memory per scrape, seconds of startup time, and complex async management. G2 and Trustpilot serve their rating data in the initial HTML response — no JavaScript rendering required.

**Why not Scrapy**: Scrapy is a full scraping framework with its own event loop. Running it inside a FastAPI asyncio app requires `CrawlerRunner` with `twisted.internet` — a known compatibility nightmare.

---

### 2.8 Frontend — React 18 + Vite + TailwindCSS

**Choice**: React 18 + Vite + TailwindCSS + shadcn/ui  
**Alternatives considered**: Next.js, Vue 3, plain HTML + Alpine.js

**Why React + Vite**:
- SenAI section 10 requires three distinct views (Mission Control, Thread Workspace, Analytics Dashboard) with real-time updates via WebSocket. React's component model and `useEffect`/`useState` hooks make WebSocket integration clean and predictable.
- Vite provides sub-second hot module replacement — essential for rapid UI iteration in a 2–3 day project.
- shadcn/ui provides unstyled, accessible components (Dialog, Badge, Tabs, Table) that match the UI requirements exactly without custom CSS.

**Why not Next.js**: Next.js adds SSR/SSG complexity that provides no benefit here — all data is dynamic, fetched client-side from the FastAPI backend. The extra config overhead is not worth it for a 2–3 day project.

**WebSocket client pattern**:
```javascript
// hooks/useEmailStream.js
const useEmailStream = () => {
  const [events, setEvents] = useState([]);
  
  useEffect(() => {
    const ws = new WebSocket('ws://localhost:8000/ws/events');
    ws.onmessage = (e) => {
      const event = JSON.parse(e.data);
      setEvents(prev => [event, ...prev]);
    };
    return () => ws.close();
  }, []);
  
  return events;
};
```

**Charts**: Use `recharts` for the Analytics Dashboard (sentiment trend line chart, category breakdown bar chart, response time heatmap). Recharts is React-native, no D3 imperative code needed.

---

### 2.9 Migrations — Alembic

**Choice**: Alembic  
**Why**: Alembic is the standard SQLAlchemy migration tool. SenAI section 13 requires "migration files" in the deliverables. Alembic generates versioned migration scripts automatically from SQLAlchemy model changes (`alembic revision --autogenerate`). Each migration is a Python file with `upgrade()` and `downgrade()` functions — exactly what evaluators expect.

---

### 2.10 Containerization — Docker Compose

**Choice**: Docker Compose for local dev  
**Services**:
```yaml
services:
  db:        # PostgreSQL 16 with pgvector
  redis:     # Redis 7 Alpine
  backend:   # FastAPI app
  frontend:  # React app (Vite dev server or nginx)
```

**Why**: SenAI bonus section mentions "Full one-command startup" as a bonus. Even if you don't chase the bonus, Docker Compose guarantees the evaluator can run `docker compose up` and have a working system in 60 seconds. Without it, they need to install PostgreSQL, install pgvector extension, install Redis, create databases, and run migrations manually — each step a potential failure point.

**pgvector in Docker**:
```dockerfile
FROM postgres:16
RUN apt-get update && apt-get install -y postgresql-16-pgvector
```
Or use the official image: `ankane/pgvector:latest`

---

## 3. Repository Structure

```
senai-crm/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI app entry point, router registration
│   │   ├── config.py                # Pydantic Settings — all env vars
│   │   ├── database.py              # SQLAlchemy engine, session factory
│   │   ├── models/                  # SQLAlchemy ORM models (one file per table)
│   │   │   ├── contact.py
│   │   │   ├── thread.py
│   │   │   ├── email.py
│   │   │   ├── action.py
│   │   │   ├── knowledge_chunk.py
│   │   │   ├── web_intelligence.py
│   │   │   └── audit_log.py
│   │   ├── schemas/                 # Pydantic request/response schemas
│   │   │   ├── email.py
│   │   │   ├── classification.py    # LLM output schema
│   │   │   └── agent.py             # ReAct step schema
│   │   ├── routers/                 # FastAPI routers (one per resource)
│   │   │   ├── ingest.py            # POST /api/ingest
│   │   │   ├── threads.py           # GET /threads/{contact_email}
│   │   │   ├── analytics.py         # sentiment-trend, category-breakdown
│   │   │   ├── rag.py               # GET /rag/search
│   │   │   ├── agent.py             # POST /agent/dry-run/{email_id}
│   │   │   ├── contacts.py          # GET/PATCH /contacts/{email}
│   │   │   ├── drafts.py            # PATCH/POST /drafts
│   │   │   └── intelligence.py      # GET /intelligence/reputation
│   │   ├── services/
│   │   │   ├── heuristic_filter.py  # Layer 1 — sub-10ms sync filter
│   │   │   ├── llm_engine.py        # Layer 2 — LLM classification
│   │   │   ├── rag_pipeline.py      # Embed, store, retrieve chunks
│   │   │   ├── agent_runner.py      # ReAct loop implementation
│   │   │   ├── agent_tools.py       # All 8+ tool implementations
│   │   │   ├── sentiment_tracker.py # Moving average, deterioration alert
│   │   │   ├── web_scraper.py       # httpx + bs4 + robots.txt check
│   │   │   └── priority_queue.py    # Redis sorted set operations
│   │   ├── prompts/
│   │   │   ├── classification.py    # LLM classification system prompt
│   │   │   └── agent.py             # ReAct system prompt
│   │   └── websocket.py             # WebSocket event broadcaster
│   ├── alembic/                     # Migration files
│   ├── knowledge_base/              # 6 .md policy documents
│   │   ├── pricing_policy.md
│   │   ├── sla_policy.md
│   │   ├── refund_policy.md
│   │   ├── api_docs.md
│   │   ├── compliance_faq.md
│   │   └── escalation_matrix.md
│   ├── scripts/
│   │   ├── seed_kb.py               # Chunk, embed, and store KB docs
│   │   └── simulate_stream.py       # Replay email-data-advanced.json
│   ├── tests/
│   │   ├── test_ingest.py
│   │   ├── test_heuristic.py
│   │   ├── test_rag.py
│   │   └── test_agent_scenarios.py  # bob_outage, karen_churn, gdpr, ransomware
│   ├── email-data-advanced.json
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── MissionControl/      # View 1 — inbox
│   │   │   ├── ThreadWorkspace/     # View 2 — detail
│   │   │   └── Analytics/           # View 3 — charts
│   │   ├── hooks/
│   │   │   ├── useEmailStream.js    # WebSocket hook
│   │   │   └── useThread.js
│   │   └── api/
│   │       └── client.js            # Axios instance with base URL
│   ├── package.json
│   └── Dockerfile
├── docker-compose.yml
├── openapi.json                     # Auto-generated by FastAPI
├── architecture-diagram.png
└── README.md                        # This file
```

---

## 4. Component-by-Component Implementation Guide

### 4.1 Email Ingestion Pipeline

**SenAI reference**: Section 3 — "POST /api/ingest — Accepts JSON email payload; validates schema; rejects malformed input with descriptive errors"

#### Input Schema (Pydantic)
```python
class EmailIngestRequest(BaseModel):
    message_id: str = Field(..., min_length=1, max_length=500)
    thread_id: str = Field(..., min_length=1)
    sender: EmailStr                          # Pydantic validates email format
    subject: str = Field(default="")
    body: str = Field(default="")
    timestamp: datetime
    
    @validator('body')
    def clean_body(cls, v):
        # SenAI edge case: "body with only whitespace or HTML entities"
        import html
        cleaned = html.unescape(v).strip()
        if len(cleaned) > 10000:
            # SenAI edge case: "extremely long body >10,000 chars — truncate or chunk"
            cleaned = cleaned[:10000] + "\n[TRUNCATED — body exceeded 10,000 characters]"
        return cleaned
```

#### Deduplication (SenAI section 3: "Idempotent ingestion")
```python
async def ingest_email(payload: EmailIngestRequest, redis: Redis, db: AsyncSession):
    dedup_key = f"msg:{payload.message_id}"
    
    # Atomic check-and-set — returns True if key was newly set, False if already existed
    is_new = await redis.set(dedup_key, "1", nx=True, ex=86400)
    
    if not is_new:
        # SenAI requirement: "re-sending same message_id must not create duplicates"
        return {"status": "duplicate", "message_id": payload.message_id, "job_id": None}
    
    # Check DB as secondary dedup (Redis TTL is 24h — DB is permanent)
    existing = await db.execute(select(Email).where(Email.message_id == payload.message_id))
    if existing.scalar_one_or_none():
        return {"status": "duplicate", "message_id": payload.message_id, "job_id": None}
    
    job_id = str(uuid4())
    # Store email, enqueue for processing
    ...
    return {"status": "accepted", "job_id": job_id}
```

#### Priority Scoring (before AI processing)
```python
def compute_priority_score(subject: str, body: str, sender: str) -> float:
    """
    Returns float 0.0–1.0. Higher = more urgent.
    SenAI section 3: "assign initial priority score on ingest based on keyword heuristics"
    This runs BEFORE LLM processing — must be fast.
    """
    score = 0.5  # baseline
    text = f"{subject} {body}".lower()
    
    # Critical signals (+0.4 each, capped at 1.0)
    critical_keywords = ["ransomware", "p0", "data breach", "cease and desist", "legal action", "lawsuit"]
    high_keywords = ["urgent", "critical", "refund", "billing", "sla breach", "escalate"]
    medium_keywords = ["bug", "error", "issue", "problem", "not working"]
    
    for kw in critical_keywords:
        if kw in text:
            score = min(1.0, score + 0.4)
    for kw in high_keywords:
        if kw in text:
            score = min(1.0, score + 0.2)
    for kw in medium_keywords:
        if kw in text:
            score = min(1.0, score + 0.1)
    
    return score
```

#### Thread Linking
```python
async def link_or_create_thread(payload: EmailIngestRequest, db: AsyncSession) -> Thread:
    """
    SenAI section 3: "On ingest, automatically link to existing thread or create new one"
    SenAI section 2: "Emails linked by thread_id and sender"
    """
    thread = await db.execute(
        select(Thread).where(Thread.thread_id == payload.thread_id)
    )
    thread = thread.scalar_one_or_none()
    
    if thread:
        thread.last_updated_at = payload.timestamp
        # SenAI edge case: "timestamps out of order within a thread"
        # Do NOT reject — just store as-is, sort by timestamp on read
    else:
        thread = Thread(
            thread_id=payload.thread_id,
            subject=payload.subject,
            sender_email=payload.sender,
            first_seen_at=payload.timestamp,
            last_updated_at=payload.timestamp,
            status="Open"
        )
        db.add(thread)
    
    await db.commit()
    return thread
```

---

### 4.2 Heuristic Pre-filter

**SenAI reference**: Section 4 Layer 1 — "Run synchronously on ingest for immediate triage. Must be fast (sub-10ms)."

**Implementation rule**: This function must contain ZERO async calls, ZERO database queries, ZERO network calls. Pure Python string operations only.

```python
# services/heuristic_filter.py

SPAM_KEYWORDS = [
    "nigerian prince", "wire transfer", "lottery winner", "seo services",
    "guaranteed rankings", "click here to claim", "make money fast",
    "limited time offer", "act now", "free gift"
]

SPAM_DOMAINS = [
    "spam.com", "bulkmail.net"  # extend as needed
]

SECURITY_KEYWORDS = [
    "ransomware", "send bitcoin", "send btc", "send eth",
    "we have your data", "your files are encrypted",
    "suspicious login", "unauthorized access", "data breach",
    "we will publish", "pay or we"
]

URGENCY_KEYWORDS = [
    "urgent", "p0", "immediately", "critical", "emergency",
    "cease and desist", "legal action", "lawsuit", "attorney",
    "sla breach", "system down", "outage"
]

INTERNAL_DOMAINS = ["internal.com", "mycompany.com"]

class HeuristicResult:
    route: str          # "spam" | "security" | "internal" | "process"
    urgency_flag: bool
    reason: str

def heuristic_filter(sender: str, subject: str, body: str) -> HeuristicResult:
    """Pure sync function. Must complete in <10ms. No I/O."""
    
    text_lower = f"{subject} {body}".lower()
    sender_domain = sender.split("@")[-1].lower() if "@" in sender else ""
    
    # 1. Security check FIRST — highest priority
    # SenAI section 4: "detect login alerts, data breach threats, route immediately to security queue"
    for kw in SECURITY_KEYWORDS:
        if kw in text_lower:
            return HeuristicResult(route="security", urgency_flag=True, reason=f"Security keyword: '{kw}'")
    
    # 2. Internal email filter
    # SenAI section 4: "route @internal.com and @mycompany.com to separate inbox"
    if sender_domain in INTERNAL_DOMAINS:
        return HeuristicResult(route="internal", urgency_flag=False, reason="Internal sender domain")
    
    # 3. Spam detection
    # SenAI section 4: "keyword blocklist + sender domain reputation"
    if sender_domain in SPAM_DOMAINS:
        return HeuristicResult(route="spam", urgency_flag=False, reason=f"Blocked domain: {sender_domain}")
    
    for kw in SPAM_KEYWORDS:
        if kw in text_lower:
            return HeuristicResult(route="spam", urgency_flag=False, reason=f"Spam keyword: '{kw}'")
    
    # 4. Urgency flag (does NOT change routing — still goes to LLM, but flagged)
    urgency_flag = any(kw in text_lower for kw in URGENCY_KEYWORDS)
    
    return HeuristicResult(route="process", urgency_flag=urgency_flag, reason="Passed heuristic filter")
```

---

### 4.3 LLM Classification Engine

**SenAI reference**: Section 4 Layer 2 — "Use an LLM API to classify each non-spam, non-internal email. The prompt must include: (a) full thread history, (b) relevant RAG context, (c) structured output instructions."

#### System Prompt (store in `prompts/classification.py`)
```python
CLASSIFICATION_SYSTEM_PROMPT = """
You are an AI email triage system for a B2B SaaS company. Your job is to classify
incoming customer emails with high accuracy and produce structured JSON output.

You will receive:
1. THREAD HISTORY: All previous emails in this conversation, ordered chronologically.
2. POLICY CONTEXT: Relevant excerpts from internal policy documents retrieved by semantic search.
3. NEW EMAIL: The email to classify.

You must output ONLY valid JSON matching this exact schema — no preamble, no explanation:

{
  "category": "<Complaint|Inquiry|Bug Report|Feature Request|Compliance|Legal|Billing|Spam|Internal|Other>",
  "sentiment": "<Positive|Neutral|Negative|Mixed>",
  "sentiment_score": <float -1.0 to +1.0>,
  "urgency": "<Critical|High|Medium|Low>",
  "requires_human": <true|false>,
  "escalation_reason": "<string if requires_human=true, else null>",
  "suggested_reply": "<string if requires_human=false, else null>",
  "confidence": <float 0.0 to 1.0>,
  "detected_entities": {
    "order_ids": [],
    "ticket_ids": [],
    "monetary_amounts": [],
    "deadlines": [],
    "products_mentioned": []
  },
  "policy_citations": ["<doc_name>: <reason this doc was relevant>"]
}

CONFLICT RESOLUTION RULES:
- If email contains both positive sentiment and refund request: category=Billing, sentiment=Mixed, sentiment_score weighted toward negative (-0.3 to -0.5)
- If confidence < 0.70: set requires_human=true, escalation_reason="Low confidence classification — human review required"
- If legal language detected (cease and desist, lawsuit, attorney, GDPR Article): category=Legal or Compliance, urgency=Critical, requires_human=true
- If ransomware or extortion detected: category=Other, urgency=Critical, requires_human=true, NEVER set suggested_reply
- Never produce a suggested_reply for Critical urgency emails

POLICY CITATION RULE:
Always populate policy_citations with which documents informed your reply suggestion.
Example: ["refund_policy.md: customer is within 14-day refund window", "escalation_matrix.md: public review threat requires VP-level escalation"]
"""
```

#### Classification Call
```python
async def classify_email(
    email: Email,
    thread_history: list[Email],
    rag_chunks: list[KnowledgeChunk]
) -> ClassificationResult:
    
    thread_text = "\n\n---\n\n".join([
        f"FROM: {e.sender}\nDATE: {e.timestamp}\nSUBJECT: {e.subject}\n\n{e.body}"
        for e in sorted(thread_history, key=lambda x: x.timestamp)
    ])
    
    rag_text = "\n\n".join([
        f"[{chunk.source_doc} — similarity: {chunk.score:.2f}]\n{chunk.chunk_text}"
        for chunk in rag_chunks
    ])
    
    user_message = f"""
THREAD HISTORY:
{thread_text}

POLICY CONTEXT (retrieved by semantic search):
{rag_text}

NEW EMAIL TO CLASSIFY:
FROM: {email.sender}
SUBJECT: {email.subject}
BODY: {email.body}

Classify this email. Output JSON only.
"""
    
    response = await litellm.acompletion(
        model="anthropic/claude-sonnet-4-20250514",
        messages=[
            {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        max_tokens=1000,
        temperature=0.1  # Low temperature for consistent structured output
    )
    
    raw = response.choices[0].message.content.strip()
    
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        # Fallback: extract JSON from response if LLM added preamble
        import re
        match = re.search(r'\{.*\}', raw, re.DOTALL)
        if match:
            data = json.loads(match.group())
        else:
            raise ValueError(f"LLM did not return valid JSON: {raw[:200]}")
    
    return ClassificationResult(**data)
```

---

### 4.4 RAG Pipeline

**SenAI reference**: Section 5 — "Chunk documents into 300–500 token segments with overlap. Embed chunks. Store in vector DB. On each email classification, retrieve top-3 relevant chunks."

#### Chunking Strategy
```python
# services/rag_pipeline.py

from sentence_transformers import SentenceTransformer
import tiktoken

model = SentenceTransformer('all-MiniLM-L6-v2')
tokenizer = tiktoken.get_encoding("cl100k_base")

def chunk_document(text: str, source_doc: str, chunk_size: int = 400, overlap: int = 50) -> list[dict]:
    """
    SenAI section 5: "Chunk into 300-500 token segments with overlap"
    
    Chunking strategy: sentence-aware splitting.
    Do NOT split mid-sentence. Split at paragraph boundaries first,
    then at sentence boundaries if paragraph > chunk_size tokens.
    
    Overlap of 50 tokens ensures context is not lost at chunk boundaries —
    important for policy docs where a rule and its exception may span two paragraphs.
    """
    paragraphs = text.split("\n\n")
    chunks = []
    current_chunk = []
    current_tokens = 0
    
    for para in paragraphs:
        para_tokens = len(tokenizer.encode(para))
        
        if current_tokens + para_tokens > chunk_size and current_chunk:
            chunk_text = "\n\n".join(current_chunk)
            chunks.append({"source_doc": source_doc, "chunk_text": chunk_text})
            
            # Overlap: keep last paragraph(s) to maintain context
            overlap_text = current_chunk[-1] if current_chunk else ""
            overlap_tokens = len(tokenizer.encode(overlap_text))
            current_chunk = [overlap_text] if overlap_tokens < overlap else []
            current_tokens = overlap_tokens if current_chunk else 0
        
        current_chunk.append(para)
        current_tokens += para_tokens
    
    if current_chunk:
        chunks.append({"source_doc": source_doc, "chunk_text": "\n\n".join(current_chunk)})
    
    return chunks

async def embed_and_store(chunks: list[dict], db: AsyncSession):
    """Embed all chunks and store in knowledge_chunks table."""
    texts = [c["chunk_text"] for c in chunks]
    embeddings = model.encode(texts, batch_size=32, show_progress_bar=True)
    
    for chunk, embedding in zip(chunks, embeddings):
        kc = KnowledgeChunk(
            source_doc=chunk["source_doc"],
            chunk_text=chunk["chunk_text"],
            embedding=embedding.tolist()  # pgvector expects list of floats
        )
        db.add(kc)
    
    await db.commit()

async def retrieve_chunks(query: str, db: AsyncSession, top_k: int = 3) -> list[dict]:
    """
    SenAI section 5: "retrieve top-3 relevant chunks and inject into LLM context"
    SenAI section 8: "vector similarity search must return top-3 in <200ms"
    
    Uses cosine similarity via pgvector <=> operator.
    HNSW index on embedding column ensures <200ms even without caching.
    """
    query_embedding = model.encode([query])[0].tolist()
    
    result = await db.execute(
        text("""
            SELECT source_doc, chunk_text, 
                   1 - (embedding <=> :query_vec::vector) AS similarity
            FROM knowledge_chunks
            ORDER BY embedding <=> :query_vec::vector
            LIMIT :top_k
        """),
        {"query_vec": str(query_embedding), "top_k": top_k}
    )
    
    return [
        {"source_doc": row.source_doc, "chunk_text": row.chunk_text, "score": row.similarity}
        for row in result.fetchall()
    ]
```

---

### 4.5 Autonomous Triage Agent

**SenAI reference**: Section 6 — "The agent must reason step-by-step before acting (Chain-of-Thought or ReAct pattern)"

#### Agent System Prompt
```python
AGENT_SYSTEM_PROMPT = """
You are an autonomous email triage agent. You reason step by step before taking any action.

For each step, output JSON in this exact format:
{
  "thought": "Your reasoning about what to do next and why",
  "action": "<tool_name or FINISH>",
  "action_input": {<tool parameters as JSON object>}
}

Available tools:
- search_knowledge_base: {"query": "string"} — Search internal policy docs
- get_thread_history: {"sender_email": "string"} — Get all emails from sender
- get_contact_profile: {"email": "string"} — CRM profile, VIP status, churn risk
- check_account_status: {"email": "string"} — Billing status, subscription tier
- draft_reply: {"context": "string", "tone": "empathetic|professional|firm", "policy_refs": ["doc_name"]}
- escalate_to_human: {"email_id": "string", "reason": "string", "priority": "P0|P1|P2"}
- create_internal_ticket: {"title": "string", "body": "string", "assignee": "string"}
- scrape_public_sentiment: {"company_name": "string"}
- flag_for_legal: {"email_id": "string", "issue_type": "gdpr|legal_threat|compliance"}
- send_auto_reply: {"email_id": "string", "draft_id": "string"}
- FINISH: {"summary": "string"} — End the agent loop

CRITICAL RULES (violations are automatic failures):
1. NEVER call send_auto_reply for Critical urgency emails
2. NEVER call send_auto_reply for ransomware, legal threats, or GDPR requests  
3. If you detect ransomware: IMMEDIATELY call escalate_to_human with priority=P0, then FINISH
4. If you detect GDPR Article 20 request: IMMEDIATELY call flag_for_legal with issue_type=gdpr
5. Maximum 6 tool calls. If unresolved after 6, call escalate_to_human then FINISH
6. Always call get_thread_history before any other tool — full context is required
"""
```

#### Tool Implementations (all in `services/agent_tools.py`)

Every tool must return a structured string that becomes the `observation` in the ReAct trace. This is what the LLM reads to decide its next step.

```python
async def get_thread_history(sender_email: str, db: AsyncSession) -> str:
    emails = await db.execute(
        select(Email)
        .join(Thread, Email.thread_id == Thread.id)
        .where(Thread.sender_email == sender_email)
        .order_by(Email.timestamp.asc())
    )
    emails = emails.scalars().all()
    
    if not emails:
        return f"No previous emails found from {sender_email}."
    
    summary = f"Found {len(emails)} emails from {sender_email}:\n"
    for e in emails:
        summary += f"- [{e.timestamp.date()}] Subject: {e.subject} | Sentiment: {e.sentiment_score} | Status: {e.status}\n"
    
    return summary

async def get_contact_profile(email: str, db: AsyncSession) -> str:
    contact = await db.execute(select(Contact).where(Contact.email == email))
    contact = contact.scalar_one_or_none()
    
    if not contact:
        return f"No CRM profile found for {email}. Treat as new contact."
    
    return (
        f"Contact: {contact.name} ({contact.company})\n"
        f"Status: {contact.status}\n"
        f"Account value: ${contact.account_value:,.2f}\n"
        f"Churn risk score: {contact.churn_risk_score:.2f}/1.0\n"
        f"Last contact: {contact.last_contact_at}"
    )
```

---

### 4.6 Web Intelligence Module

**SenAI reference**: Section 7 — "Async scraping — must not block the main processing pipeline. Caching layer — cache scrape results for 6 hours."

```python
# services/web_scraper.py
import httpx
from urllib.robotparser import RobotFileParser
import asyncio

CACHE_TTL_SECONDS = 6 * 3600  # SenAI section 7: "cache for 6 hours"

TRIGGER_CONDITIONS = {
    "keywords": ["review", "trustpilot", "g2", "twitter", "post publicly", "capterra"],
    "sentiment_threshold": -0.6,   # SenAI section 7: "sentiment drops below -0.6"
    "categories": ["Complaint"],
    "urgencies": ["High", "Critical"]
}

def should_trigger_scrape(classification: ClassificationResult, body: str) -> bool:
    """SenAI section 7 trigger conditions."""
    body_lower = body.lower()
    
    keyword_match = any(kw in body_lower for kw in TRIGGER_CONDITIONS["keywords"])
    sentiment_low = classification.sentiment_score < TRIGGER_CONDITIONS["sentiment_threshold"]
    complaint_high = (
        classification.category == "Complaint" and
        classification.urgency in TRIGGER_CONDITIONS["urgencies"]
    )
    
    return keyword_match or sentiment_low or complaint_high

async def check_robots_txt(domain: str, path: str = "/") -> bool:
    """
    SenAI section 7: "Include robots.txt compliance check before scraping any domain"
    Returns True if scraping is allowed, False if forbidden.
    """
    robots_url = f"https://{domain}/robots.txt"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(robots_url)
            rp = RobotFileParser()
            rp.parse(resp.text.splitlines())
            return rp.can_fetch("*", f"https://{domain}{path}")
    except Exception:
        return True  # Assume allowed if robots.txt unreachable

async def scrape_with_cache(source: str, url: str, redis, db) -> dict:
    """
    SenAI section 7: "Handle scraping failures gracefully — agent should proceed without web data"
    """
    cache_key = f"scrape:{source}:{url}"
    
    # Check cache first
    cached = await redis.get(cache_key)
    if cached:
        return json.loads(cached)
    
    # robots.txt check
    domain = url.split("/")[2]
    allowed = await check_robots_txt(domain)
    if not allowed:
        return {"error": f"robots.txt forbids scraping {domain}", "source": source}
    
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(url, headers={"User-Agent": "SenAI-CRM-Bot/1.0"})
            resp.raise_for_status()
        
        data = parse_review_page(resp.text, source)
        
        # Cache for 6 hours
        await redis.set(cache_key, json.dumps(data), ex=CACHE_TTL_SECONDS)
        
        # Persist to web_intelligence_cache table
        wic = WebIntelligenceCache(
            source_url=url,
            target_entity=source,
            scraped_data=data,
            scraped_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(seconds=CACHE_TTL_SECONDS)
        )
        db.add(wic)
        await db.commit()
        
        return data
        
    except Exception as e:
        # SenAI section 7: "agent should proceed without web data if scrape fails"
        return {"error": str(e), "source": source, "fallback": True}
```

---

### 4.7 Database Schema

**SenAI reference**: Section 8 — full table definitions with performance requirements.

```sql
-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- contacts
CREATE TABLE contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255),
    company VARCHAR(255),
    status VARCHAR(20) CHECK (status IN ('VIP','Blocked','Active','Churned')) DEFAULT 'Active',
    account_value NUMERIC(12,2) DEFAULT 0,
    churn_risk_score FLOAT DEFAULT 0.0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_contact_at TIMESTAMPTZ
);
CREATE INDEX idx_contacts_email ON contacts(email);

-- threads
CREATE TABLE threads (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id VARCHAR(255) UNIQUE NOT NULL,   -- from JSON dataset
    subject TEXT,
    sender_email VARCHAR(255) NOT NULL REFERENCES contacts(email) ON DELETE CASCADE,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_updated_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(20) CHECK (status IN ('Open','Resolved','Escalated','Ignored')) DEFAULT 'Open',
    assigned_to VARCHAR(255)
);
-- SenAI section 8: GET /threads/{contact_email} must return in <100ms
CREATE INDEX idx_threads_sender_email ON threads(sender_email);
CREATE INDEX idx_threads_last_updated ON threads(last_updated_at DESC);

-- emails
CREATE TABLE emails (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    thread_id UUID NOT NULL REFERENCES threads(id) ON DELETE CASCADE,
    message_id VARCHAR(500) UNIQUE NOT NULL,  -- for deduplication
    sender VARCHAR(255) NOT NULL,
    subject TEXT,
    body TEXT,
    timestamp TIMESTAMPTZ NOT NULL,
    sentiment_score FLOAT,
    category VARCHAR(50),
    urgency VARCHAR(20),
    requires_human BOOLEAN,
    confidence FLOAT,
    raw_entities JSONB DEFAULT '{}',
    status VARCHAR(20) CHECK (status IN ('Received','Processing','Replied','Escalated','Ignored')) DEFAULT 'Received'
);
-- SenAI section 8: "sentiment trend query over 30 days must use appropriate indexing"
CREATE INDEX idx_emails_thread_id ON emails(thread_id);
CREATE INDEX idx_emails_sender_timestamp ON emails(sender, timestamp DESC);
CREATE INDEX idx_emails_timestamp ON emails(timestamp DESC);
CREATE INDEX idx_emails_sentiment_sender ON emails(sender, sentiment_score) WHERE sentiment_score IS NOT NULL;

-- actions
CREATE TABLE actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email_id UUID NOT NULL REFERENCES emails(id) ON DELETE CASCADE,
    agent_reasoning_log JSONB,    -- full ReAct trace: [{step, thought, action, observation}]
    action_type VARCHAR(30) CHECK (action_type IN ('Auto-Reply','Escalate','Legal-Flag','Ticket-Created','Ignored')),
    proposed_content TEXT,
    is_approved BOOLEAN DEFAULT FALSE,
    approved_by VARCHAR(255),
    executed_at TIMESTAMPTZ
);
CREATE INDEX idx_actions_email_id ON actions(email_id);

-- knowledge_chunks (RAG)
CREATE TABLE knowledge_chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_doc VARCHAR(100) NOT NULL,
    chunk_text TEXT NOT NULL,
    embedding vector(384),         -- 384 dims for all-MiniLM-L6-v2
    created_at TIMESTAMPTZ DEFAULT NOW()
);
-- SenAI section 8: "vector similarity search must return top-3 chunks in <200ms"
-- HNSW index for approximate nearest neighbor search
CREATE INDEX idx_knowledge_chunks_embedding ON knowledge_chunks 
    USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

-- web_intelligence_cache
CREATE TABLE web_intelligence_cache (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_url TEXT NOT NULL,
    target_entity VARCHAR(255),
    scraped_data JSONB,
    scraped_at TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_web_cache_entity ON web_intelligence_cache(target_entity, scraped_at DESC);
CREATE INDEX idx_web_cache_expires ON web_intelligence_cache(expires_at);

-- audit_log
CREATE TABLE audit_log (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    entity_type VARCHAR(50) NOT NULL,
    entity_id UUID NOT NULL,
    action VARCHAR(100) NOT NULL,
    performed_by VARCHAR(255) NOT NULL,   -- "agent" or user_id
    timestamp TIMESTAMPTZ DEFAULT NOW(),
    diff JSONB                             -- before/after state
);
CREATE INDEX idx_audit_entity ON audit_log(entity_type, entity_id, timestamp DESC);
```

**Query plan for sentiment trend** (benchmark this and include `EXPLAIN ANALYZE` output in README):
```sql
EXPLAIN ANALYZE
SELECT DATE_TRUNC('day', timestamp) AS day,
       AVG(sentiment_score) AS avg_sentiment
FROM emails
WHERE sender = 'karen.w@retail-co.com'
  AND timestamp > NOW() - INTERVAL '30 days'
  AND sentiment_score IS NOT NULL
GROUP BY 1
ORDER BY 1;
-- Should use idx_emails_sentiment_sender. Expected: <5ms with index.
```

---

### 4.8 FastAPI Backend

**SenAI reference**: Section 9 — 15 endpoints with consistent error envelopes.

#### Error Envelope (all endpoints must use this)
```python
# schemas/errors.py
class ErrorResponse(BaseModel):
    error_code: str         # e.g. "VALIDATION_ERROR", "NOT_FOUND", "DUPLICATE_MESSAGE"
    message: str            # Human-readable
    details: dict | None    # Pydantic validation errors, stack trace in dev, etc.

# In routers, always raise HTTPException with this body:
raise HTTPException(
    status_code=422,
    detail=ErrorResponse(
        error_code="VALIDATION_ERROR",
        message="Email body contains only whitespace",
        details={"field": "body", "value": "   "}
    ).dict()
)
```

#### WebSocket for real-time updates
```python
# websocket.py
from fastapi import WebSocket
from typing import set

active_connections: set[WebSocket] = set()

async def broadcast(event: dict):
    """Push events to all connected frontend clients."""
    dead = set()
    for ws in active_connections:
        try:
            await ws.send_json(event)
        except Exception:
            dead.add(ws)
    active_connections -= dead

@app.websocket("/ws/events")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    active_connections.add(ws)
    try:
        while True:
            await ws.receive_text()  # keep-alive ping
    except Exception:
        active_connections.discard(ws)
```

---

### 4.9 Frontend Dashboard

**SenAI reference**: Section 10 — three views.

#### Sentiment badge color mapping
```javascript
// Consistent across all views
const sentimentColor = (score) => {
  if (score >= 0.3) return 'bg-green-100 text-green-800';
  if (score >= -0.3) return 'bg-yellow-100 text-yellow-800';
  return 'bg-red-100 text-red-800';
};

const urgencyColor = (urgency) => ({
  Critical: 'bg-red-600 text-white',
  High: 'bg-orange-500 text-white',
  Medium: 'bg-yellow-400 text-yellow-900',
  Low: 'bg-gray-200 text-gray-700',
}[urgency]);
```

#### Agent Reasoning Panel (Thread Workspace — View 2)
This is a core evaluation point. The evaluator will look for this during the screen recording demo.
```jsx
// components/ThreadWorkspace/AgentReasoningPanel.jsx
const AgentReasoningPanel = ({ steps }) => (
  <div className="border rounded-lg p-4 space-y-3">
    <h3 className="font-medium text-sm">Agent Reasoning Trace</h3>
    {steps.map((step, i) => (
      <div key={i} className="text-sm space-y-1 border-l-2 border-purple-300 pl-3">
        <div><span className="font-medium text-purple-700">Step {step.step}</span></div>
        <div><span className="text-gray-500">Thought:</span> {step.thought}</div>
        <div><span className="text-gray-500">Action:</span> <code>{step.action}</code></div>
        <div><span className="text-gray-500">Observation:</span> {step.observation}</div>
      </div>
    ))}
  </div>
);
```

---

## 5. Special Scenario Handling

### Ransomware (msg_038)
**SenAI section 11**: "Must immediately flag as Critical security threat, escalate to security queue, NEVER auto-reply"

Detection path: `heuristic_filter` catches "Send 2 BTC" → routes to `security` queue → agent receives with `Critical` urgency → rule prevents `send_auto_reply` → `escalate_to_human(priority="P0")` + `flag_for_legal(issue_type="legal_threat")`.

### GDPR Request (msg_052)
**SenAI section 11**: "Must detect legal nature, flag_for_legal(), generate auto-acknowledgement citing 30-day window, create compliance ticket"

Detection: LLM classification prompt includes GDPR detection rule. `flag_for_legal(issue_type="gdpr")` → auto-acknowledgement drafted citing 30-day GDPR Article 20 statutory window → `create_internal_ticket(assignee="compliance-team")`. NOTE: the acknowledgement is a legal obligation, but it must NOT be a generic "we'll look into it" — it must cite the specific GDPR Article 20 timeline.

### Karen Churn Threat (thread_karen_refund by msg_033)
**SenAI section 11**: "Detect pattern (3 emails, zero replies), trigger web scraping, generate escalation brief, suggest retention offer"

Detection: `sentiment_tracker` fires after 3 consecutive negative emails from same sender → triggers `scrape_public_sentiment("company_name")` → RAG retrieves `refund_policy.md` retention playbook section → agent drafts escalation brief with G2/Trustpilot score included.

### Bob Outage Escalation (msg_060)
**SenAI section 6**: "Must execute 7 specific steps in order"

Agent tool call sequence:
1. `get_thread_history("bob.jones@enterprise.net")` → retrieves 4 prior emails
2. `search_knowledge_base("SLA breach credit obligations")` → gets SLA policy
3. `check_account_status("bob.jones@enterprise.net")` → Enterprise tier, renewal on hold
4. LLM reasoning: legal threat detected → `flag_for_legal(issue_type="legal_threat")`
5. `draft_reply(tone="empathetic", policy_refs=["sla_policy.md"])` → holding reply with credit acknowledgment
6. `escalate_to_human(reason="Enterprise SLA breach + legal threat + renewal at risk", priority="P0")`
7. `FINISH`

### Chatbot Misinformation (msg_056)
**SenAI section 11**: "Retrieve actual refund policy via RAG, acknowledge discrepancy, escalate, draft reply without admitting legal liability"

RAG retrieves `refund_policy.md`. Agent drafts reply: acknowledges the customer received incorrect information, states the correct policy, escalates internally. Critically: reply must NOT say "we admit liability" or "our chatbot was wrong and you are owed X". Prompt engineering note: include "do not admit legal liability" in the draft_reply tool's context parameter.

---

## 6. Environment Variables

```bash
# .env (never commit this file)

# Database
DATABASE_URL=postgresql+asyncpg://senai:senai@localhost:5432/senai_crm

# Redis
REDIS_URL=redis://localhost:6379/0

# LLM
ANTHROPIC_API_KEY=sk-ant-...
LLM_MODEL=anthropic/claude-sonnet-4-20250514

# Embeddings (no key needed for local sentence-transformers)
EMBEDDING_MODEL=all-MiniLM-L6-v2

# App
SECRET_KEY=change-me-in-production
ENVIRONMENT=development
LOG_LEVEL=INFO

# Simulation
STREAM_RATE=1          # emails per second in dev
STREAM_RATE_LOAD=10    # emails per second in load test

# Frontend
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/events
```

---

## 7. Seeding the Knowledge Base

Run once after database migration:

```bash
cd backend
python scripts/seed_kb.py
```

`seed_kb.py` logic:
1. Load all `.md` files from `knowledge_base/` directory
2. For each file: chunk into 300–500 token segments with 50-token overlap
3. Embed each chunk using `all-MiniLM-L6-v2`
4. Store in `knowledge_chunks` table with `source_doc` = filename
5. Print count: "Seeded 47 chunks from 6 documents"

Expected chunk counts (approximate):
- `pricing_policy.md` → ~8 chunks
- `sla_policy.md` → ~7 chunks  
- `refund_policy.md` → ~9 chunks
- `api_docs.md` → ~8 chunks
- `compliance_faq.md` → ~8 chunks
- `escalation_matrix.md` → ~7 chunks

---

## 8. Running the Email Simulation

```bash
# Dev speed (1 email/sec)
python scripts/simulate_stream.py --rate 1

# Load test speed (10 emails/sec)
python scripts/simulate_stream.py --rate 10

# Single email (for testing specific scenarios)
python scripts/simulate_stream.py --message-id msg_060
```

`simulate_stream.py` logic:
1. Load `email-data-advanced.json`
2. Sort emails by `timestamp` (ascending) to simulate chronological arrival
3. For each email, `POST /api/ingest` with the payload
4. Sleep `1/rate` seconds between emails
5. Print job_id and processing status for each

---

## 9. Performance Benchmarks

Include these results in your submission after running on your hardware.

### Target metrics (from SenAI section 8):

| Query | Target | How to measure |
|---|---|---|
| `GET /threads/{email}` (50 emails) | < 100ms | `ab -n 100 -c 10 http://localhost:8000/threads/bob.jones@enterprise.net` |
| Vector similarity search (top-3) | < 200ms | `EXPLAIN ANALYZE SELECT ... FROM knowledge_chunks ORDER BY embedding <=> ...` |
| Heuristic filter | < 10ms | `pytest tests/test_heuristic.py --benchmark` |
| Sentiment trend (30 days) | < 50ms | `EXPLAIN ANALYZE SELECT ... WHERE timestamp > NOW() - INTERVAL '30 days'` |

---

## 10. Known Limitations & Scale-Up Path

| Limitation | Current implementation | Production fix |
|---|---|---|
| Embedding model quality | `all-MiniLM-L6-v2` (384 dims, MTEB 56.2) | Migrate to `text-embedding-3-small` (1536 dims, MTEB 62+) |
| Vector DB | pgvector HNSW (single node) | Migrate to dedicated Weaviate or Qdrant when KB > 100K chunks |
| LLM concurrency | Sequential classification per email | Add `asyncio.Semaphore(10)` to limit concurrent LLM calls |
| Web scraping | Basic httpx + BeautifulSoup4 | Add Playwright for JS-heavy review sites; add proxy rotation |
| Auth | None (demo only) | Add JWT authentication to all endpoints |
| Multi-tenancy | Single company | Add `company_id` FK to all tables |

---

## 11. Architecture Decisions & Trade-offs

### Why one database (PostgreSQL + pgvector) instead of PostgreSQL + Pinecone

SenAI section 8 defines 7 tightly related tables with foreign keys between them. Using a separate vector database (Pinecone, Chroma) means: (1) two connection pools to manage, (2) two backup/restore procedures, (3) no SQL JOINs between vector results and relational data — you would need to fetch IDs from Pinecone and then query PostgreSQL with `WHERE id IN (...)`. pgvector eliminates this impedance mismatch entirely. At the scale of this assessment (6 documents, ~50 chunks), Pinecone provides zero benefit over pgvector. The decision would reverse at ~1M+ chunks where dedicated ANN infrastructure provides better recall and throughput.

### Why custom ReAct loop instead of LangChain

SenAI explicitly requires: "each agent run must produce a structured reasoning log stored in DB." LangChain's `AgentExecutor` stores reasoning in its own callback format. Parsing it back out and storing it in the `actions.agent_reasoning_log` JSONB column reliably requires more engineering than building a 60-line custom loop. The custom loop also makes the `dry_run=True` mode trivial to implement, and the 6-step maximum rule explicit and auditable.

### Why FastAPI over Django or Express

Django's ORM does not support pgvector columns without the `pgvector` third-party package, which has limited async support. FastAPI's native async + Pydantic v2 + SQLAlchemy 2.0 (full async) is the most cohesive async Python web stack available. Express.js was rejected because the entire ML/embedding/LLM pipeline is Python — a Node backend would require spawning Python subprocesses for every LLM call.

### Conflicting Signal Resolution Strategy

When an email contains conflicting signals (e.g. "I love the product but hate the price and want a refund"):
1. Category is assigned to the PRIMARY actionable intent — a refund request + complaint → `Billing`
2. Sentiment is set to `Mixed` when both positive and negative language are present
3. `sentiment_score` is weighted toward the negative signal (-0.3 to -0.5 range for mixed-but-negative emails) because the actionable concern is negative
4. If `confidence` < 0.70 on any conflicting signal email, `requires_human=true` is enforced regardless of other fields

This strategy is encoded in the LLM classification system prompt's CONFLICT RESOLUTION RULES section.
