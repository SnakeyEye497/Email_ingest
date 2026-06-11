import asyncio
import json
import os
import sys
from pathlib import Path

# Add parent directory to path so we can import app
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.services.rag_pipeline import chunk_document, embed_and_store
from app.database import AsyncSessionLocal
from sqlalchemy.ext.asyncio import AsyncSession


async def main():
    kb_dir = Path(__file__).parent.parent / "knowledge_base"

    if not kb_dir.is_dir():
        print(f"Directory '{kb_dir}' not found.")
        return

    print(f"Seeding knowledge base from {kb_dir}")
    
    # Create database session
    async with AsyncSessionLocal() as db:
        total_chunks = 0
        
        for fpath in kb_dir.glob("*.md"):
            print(f"\nProcessing: {fpath.name}")
            try:
                with open(fpath, "r", encoding="utf-8") as fh:
                    content = fh.read()
                
                chunks = chunk_document(content, source_doc=fpath.name)
                print(f"  → Generated {len(chunks)} chunks")
                
                await embed_and_store(chunks, db)
                total_chunks += len(chunks)
                print(f"  ✓ Embedded and stored successfully")
            except Exception as e:
                print(f"  ✗ Error processing {fpath.name}: {e}")
                continue

        print(f"\n✓ Knowledge base seeding complete!")
        print(f"  Total chunks embedded: {total_chunks}")
        
        # Verify chunks were stored
        from sqlalchemy import select, func
        from app.models.knowledge_chunk import KnowledgeChunk
        
        stmt = select(func.count()).select_from(KnowledgeChunk)
        result = await db.execute(stmt)
        count = result.scalar()
        print(f"  Verified: {count} chunks in database")


if __name__ == "__main__":
    asyncio.run(main())
