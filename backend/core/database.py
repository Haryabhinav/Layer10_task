"""
Core database connection and session management.
"""
import os
from typing import Generator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool

# Default database URL
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/layer10"
)

# SQLAlchemy base
Base = declarative_base()

# Global engine and session maker
engine = None
async_session_maker = None


def init_db(database_url: str = None):
    """Initialize database engine and session maker."""
    global engine, async_session_maker

    url = database_url or DATABASE_URL

    engine = create_async_engine(
        url,
        echo=False,
        pool_pre_ping=True,
        poolclass=NullPool,
    )

    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )


# Initialize with default URL
init_db()


async def get_db() -> Generator[AsyncSession, None, None]:
    """
    Dependency for FastAPI to get database sessions.
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
