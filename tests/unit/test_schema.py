"""
Unit tests for database schema.
"""
import pytest
from sqlalchemy.ext.asyncio import AsyncSession


class TestDatabaseSchema:
    """Test database schema correctness."""

    async def test_artifacts_table_exists(self, db_session: AsyncSession):
        """Verify artifacts table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'artifacts'
        """)
        assert result.scalar() > 0, "artifacts table does not exist"

    async def test_entities_table_exists(self, db_session: AsyncSession):
        """Verify entities table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'entities'
        """)
        assert result.scalar() > 0, "entities table does not exist"

    async def test_bitemporal_columns_exist(self, db_session: AsyncSession):
        """Verify entities has bitemporal columns."""
        result = await db_session.execute("""
            SELECT column_name
            FROM information_schema.columns
            WHERE table_name = 'entities'
            AND column_name IN ('valid_from', 'valid_to', 'system_from', 'system_to')
        """)
        columns = [row[0] for row in result]

        assert len(columns) == 4, f"Expected 4 bitemporal columns, got {len(columns)}"
        assert "valid_from" in columns
        assert "valid_to" in columns
        assert "system_from" in columns
        assert "system_to" in columns

    async def test_claims_table_exists(self, db_session: AsyncSession):
        """Verify claims table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'claims'
        """)
        assert result.scalar() > 0, "claims table does not exist"

    async def test_evidence_table_exists(self, db_session: AsyncSession):
        """Verify evidence table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'evidence'
        """)
        assert result.scalar() > 0, "evidence table does not exist"

    async def test_entity_merges_ledger_table_exists(self, db_session: AsyncSession):
        """Verify entity_merges_ledger table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'entity_merges_ledger'
        """)
        assert result.scalar() > 0, "entity_merges_ledger table does not exist"

    async def test_entity_aliases_table_exists(self, db_session: AsyncSession):
        """Verify entity_aliases table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'entity_aliases'
        """)
        assert result.scalar() > 0, "entity_aliases table does not exist"

    async def test_system_events_table_exists(self, db_session: AsyncSession):
        """Verify system_events table exists."""
        result = await db_session.execute("""
            SELECT COUNT(*) FROM information_schema.tables
            WHERE table_name = 'system_events'
        """)
        assert result.scalar() > 0, "system_events table does not exist"
