from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database import get_db
from app.services.rag_pipeline import retrieve_chunks

router = APIRouter(prefix="/api/rag", tags=["RAG"])


@router.get("/search")
async def search_rag(q: str = Query(..., min_length=1), db: AsyncSession = Depends(get_db)):
    settings = get_settings()
    chunks = await retrieve_chunks(q, db, top_k=settings.top_k_rag)
    return chunks
