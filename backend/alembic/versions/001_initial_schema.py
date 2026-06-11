"""initial schema

Revision ID: 001
Revises:
Create Date: 2026-06-10

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "contacts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(255), unique=True, nullable=False),
        sa.Column("name", sa.String(255)),
        sa.Column("company", sa.String(255)),
        sa.Column("status", sa.String(20), server_default="Active"),
        sa.Column("account_value", sa.Numeric(12, 2), server_default=sa.text("0")),
        sa.Column("churn_risk_score", sa.Float, server_default=sa.text("0.0")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("last_contact_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("status IN ('VIP','Blocked','Active','Churned')", name="ck_contact_status"),
    )
    op.create_index("idx_contacts_email", "contacts", ["email"])

    op.create_table(
        "threads",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("thread_id", sa.String(255), unique=True, nullable=False),
        sa.Column("subject", sa.Text),
        sa.Column("sender_email", sa.String(255), sa.ForeignKey("contacts.email", ondelete="CASCADE"), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(20), server_default="Open"),
        sa.Column("assigned_to", sa.String(255)),
        sa.CheckConstraint("status IN ('Open','Resolved','Escalated','Ignored')", name="ck_thread_status"),
    )
    op.create_index("idx_threads_sender_email", "threads", ["sender_email"])
    op.create_index("idx_threads_last_updated", "threads", [sa.text("last_updated_at DESC")])

    op.create_table(
        "emails",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("thread_id", UUID(as_uuid=True), sa.ForeignKey("threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("message_id", sa.String(500), unique=True, nullable=False),
        sa.Column("sender", sa.String(255), nullable=False),
        sa.Column("subject", sa.Text),
        sa.Column("body", sa.Text),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sentiment_score", sa.Float),
        sa.Column("category", sa.String(50)),
        sa.Column("urgency", sa.String(20)),
        sa.Column("requires_human", sa.Boolean),
        sa.Column("confidence", sa.Float),
        sa.Column("raw_entities", JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(20), server_default="Received"),
        sa.CheckConstraint("status IN ('Received','Processing','Replied','Escalated','Ignored')", name="ck_email_status"),
    )
    op.create_index("idx_emails_thread_id", "emails", ["thread_id"])
    op.create_index("idx_emails_sender_timestamp", "emails", ["sender", sa.text("timestamp DESC")])
    op.create_index("idx_emails_timestamp", "emails", [sa.text("timestamp DESC")])
    op.create_index("idx_emails_sentiment_sender", "emails", ["sender", "sentiment_score"],
                    postgresql_where=sa.text("sentiment_score IS NOT NULL"))

    op.create_table(
        "actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email_id", UUID(as_uuid=True), sa.ForeignKey("emails.id", ondelete="CASCADE"), nullable=False),
        sa.Column("agent_reasoning_log", JSONB),
        sa.Column("action_type", sa.String(30)),
        sa.Column("proposed_content", sa.Text),
        sa.Column("is_approved", sa.Boolean, server_default=sa.text("false")),
        sa.Column("approved_by", sa.String(255)),
        sa.Column("executed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("action_type IN ('Auto-Reply','Escalate','Legal-Flag','Ticket-Created','Ignored')",
                           name="ck_action_type"),
    )
    op.create_index("idx_actions_email_id", "actions", ["email_id"])

    op.create_table(
        "knowledge_chunks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_doc", sa.String(100), nullable=False),
        sa.Column("chunk_text", sa.Text, nullable=False),
        sa.Column("embedding", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
    )

    op.create_table(
        "web_intelligence_cache",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_url", sa.Text, nullable=False),
        sa.Column("target_entity", sa.String(255)),
        sa.Column("scraped_data", JSONB),
        sa.Column("scraped_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("idx_web_cache_entity", "web_intelligence_cache", ["target_entity", sa.text("scraped_at DESC")])
    op.create_index("idx_web_cache_expires", "web_intelligence_cache", ["expires_at"])

    op.create_table(
        "audit_log",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("entity_type", sa.String(50), nullable=False),
        sa.Column("entity_id", UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("performed_by", sa.String(255), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.text("NOW()")),
        sa.Column("diff", JSONB),
    )
    op.create_index("idx_audit_entity", "audit_log", ["entity_type", "entity_id", sa.text("timestamp DESC")])


def downgrade() -> None:
    op.drop_table("audit_log")
    op.drop_table("web_intelligence_cache")
    op.drop_table("knowledge_chunks")
    op.drop_table("actions")
    op.drop_table("emails")
    op.drop_table("threads")
    op.drop_table("contacts")
    op.execute("DROP EXTENSION IF EXISTS vector")
