import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, DateTime, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import declarative_base
from app.database import Base


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    source_doc = Column(String(100), nullable=False)
    chunk_text = Column(Text, nullable=False)
    embedding = Column(JSONB, nullable=True)  # Store as JSON array for pgvector compatibility
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Index for faster lookups
    __table_args__ = (
        Index('ix_knowledge_chunks_source_doc', 'source_doc'),
    )
