"""Add missing fields for agent tools and RAG

Revision ID: 002
Revises: 001
Create Date: 2026-06-12

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add missing columns to actions table
    op.add_column('actions', sa.Column('escalation_priority', sa.String(10), server_default='High'))
    op.add_column('actions', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('NOW()')))
    
    # Change knowledge_chunks embedding from Text to JSONB for proper vector support
    op.alter_column('knowledge_chunks', 'embedding',
                    existing_type=sa.Text,
                    type_=sa.dialects.postgresql.JSONB,
                    existing_nullable=True)
    
    # Add index to knowledge_chunks source_doc
    op.create_index('ix_knowledge_chunks_source_doc', 'knowledge_chunks', ['source_doc'])


def downgrade() -> None:
    op.drop_index('ix_knowledge_chunks_source_doc', 'knowledge_chunks')
    op.alter_column('knowledge_chunks', 'embedding',
                    existing_type=sa.dialects.postgresql.JSONB,
                    type_=sa.Text,
                    existing_nullable=True)
    op.drop_column('actions', 'created_at')
    op.drop_column('actions', 'escalation_priority')
