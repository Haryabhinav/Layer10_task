"""
Unit tests for deduplication logic.
"""
import pytest
import uuid
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.core.models import Entity, EntityMergesLedger
from backend.graph.deduplicator import EntityCanonicalizer


class TestEntityCanonicalization:
    """Test entity canonicalization and merging."""

    async def test_merge_creates_record(self, db_session: AsyncSession):
        """Merge should create record in ledger."""
        # Create test entities
        entity1 = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="Entity One",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )
        entity2 = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="Entity Two",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )

        db_session.add(entity1)
        db_session.add(entity2)
        await db_session.commit()

        # Merge
        canonicalizer = EntityCanonicalizer(db_session)
        merge = await canonicalizer.merge(
            entity2.entity_id,
            entity1.entity_id,
            "Test merge"
        )

        assert merge.merge_id is not None
        assert merge.source_entity_id == entity2.entity_id
        assert merge.target_entity_id == entity1.entity_id
        assert merge.system_to is None

    async def test_merge_reversal(self, db_session: AsyncSession):
        """Merge should be reversible."""
        # Create test entities
        entity1 = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="Entity One",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )
        entity2 = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="Entity Two",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )

        db_session.add(entity1)
        db_session.add(entity2)
        await db_session.commit()

        # Merge
        canonicalizer = EntityCanonicalizer(db_session)
        merge = await canonicalizer.merge(
            entity2.entity_id,
            entity1.entity_id,
            "Test merge"
        )

        # Undo
        await canonicalizer.undo_merge(merge.merge_id)

        # Verify undo
        result = await db_session.execute(
            select(EntityMergesLedger)
            .where(EntityMergesLedger.merge_id == merge.merge_id)
        )
        undone_merge = result.scalar_one()

        assert undone_merge is not None
        assert undone_merge.system_to is not None

    async def test_get_canonical_follows_chain(self, db_session: AsyncSession):
        """get_canonical should follow merge chain."""
        # Create three entities: A -> B -> C
        entity_a = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="A",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )
        entity_b = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="B",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )
        entity_c = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="C",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )

        db_session.add(entity_a)
        db_session.add(entity_b)
        db_session.add(entity_c)
        await db_session.commit()

        # Merge A -> B
        canonicalizer = EntityCanonicalizer(db_session)
        merge_ab = await canonicalizer.merge(
            entity_a.entity_id,
            entity_b.entity_id,
            "A -> B"
        )

        # Merge B -> C (now A and B both map to C)
        merge_bc = await canonicalizer.merge(
            entity_b.entity_id,
            entity_c.entity_id,
            "B -> C"
        )

        # Get canonical for A should be C
        canonical_for_a = await canonicalizer.get_canonical(entity_a.entity_id)

        assert canonical_for_a == entity_c.entity_id


class TestContentDeduplication:
    """Test content-based deduplication."""

    async def test_identical_content_detection(self, db_session: AsyncSession):
        """Identical content should be detected as duplicate."""
        from backend.core.models import Artifact
        import hashlib

        content = "Test content for deduplication"
        content_hash = hashlib.sha256(content.encode()).hexdigest()

        # Create first artifact
        artifact1 = Artifact(
            content=content,
            content_hash=content_hash,
            structural_hash=content_hash,
            source_id="test_001",
            source_type="text"
        )

        db_session.add(artifact1)
        await db_session.commit()

        # Try to create duplicate
        artifact2 = Artifact(
            content=content,
            content_hash=content_hash,
            structural_hash=content_hash,
            source_id="test_002",
            source_type="text"
        )

        # Should detect duplicate before inserting
        from backend.graph.deduplicator import ContentDeduplicator

        deduper = ContentDeduplicator(db_session)
        existing = await deduper.is_duplicate(content_hash)

        assert existing is not None
        assert existing == artifact1.artifact_id
