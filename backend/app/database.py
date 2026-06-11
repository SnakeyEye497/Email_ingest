from collections.abc import AsyncGenerator
from functools import lru_cache
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings


class Base(DeclarativeBase):
    pass


@lru_cache(maxsize=1)
def get_engine():
    settings = get_settings()
    return create_async_engine(settings.database_url, echo=False, pool_size=10, max_overflow=20)


@lru_cache(maxsize=1)
def get_session_factory():
    return async_sessionmaker(get_engine(), class_=AsyncSession, expire_on_commit=False)


# Context manager wrapper for sessions
class _AsyncSessionContextManager:
    def __init__(self, session):
        self.session = session
    
    async def __aenter__(self):
        return self.session
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.session.close()
        return False


# Lazy proxy for AsyncSessionLocal - avoids module-level initialization issues
class _AsyncSessionLocalProxy:
    def __init__(self):
        self._factory = None
    
    def _get_factory(self):
        if self._factory is None:
            self._factory = get_session_factory()
        return self._factory
    
    def __call__(self):
        """Return a context manager for a database session"""
        factory = self._get_factory()
        session = factory()
        return _AsyncSessionContextManager(session)


# Export AsyncSessionLocal as a callable proxy
AsyncSessionLocal = _AsyncSessionLocalProxy()


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    finally:
        await session.close()


async def init_db():
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def init_db():
    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
