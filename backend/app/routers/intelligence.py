from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.web_intelligence import WebIntelligenceCache
from app.schemas.email import ErrorResponse

router = APIRouter(prefix="/api/intelligence", tags=["Intelligence"])


@router.get("/reputation")
async def get_reputation(company_name: str = Query(..., min_length=1), db: AsyncSession = Depends(get_db)):
    stmt = select(WebIntelligenceCache).where(
        WebIntelligenceCache.target_entity == company_name,
        WebIntelligenceCache.expires_at.isnot(None),
    ).order_by(
        WebIntelligenceCache.scraped_at.desc(),
    ).limit(1)
    result = await db.execute(stmt)
    cache = result.scalar_one_or_none()
    if not cache:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error_code="INTELLIGENCE_NOT_FOUND",
                message=f"No cached intelligence data for company '{company_name}'",
                details={"company_name": company_name},
            ).model_dump(),
        )
    return {
        "company_name": company_name,
        "source_url": cache.source_url,
        "scraped_data": cache.scraped_data,
        "scraped_at": cache.scraped_at.isoformat() if cache.scraped_at else None,
        "expires_at": cache.expires_at.isoformat() if cache.expires_at else None,
    }
