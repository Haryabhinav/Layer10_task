"""
Entity deduplication and canonicalization logic.
"""
import uuid
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from backend.core.models import Entity, EntityMergesLedger


class EntityCanonicalizer:
    """
    Handle entity deduplication through merging.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def merge(
        self,
        source_id: uuid.UUID,
        target_id: uuid.UUID,
        reason: str,
        score: float = 1.0
    ) -> EntityMergesLedger:
        """
        Merge source entity into target entity.
        Creates immutable merge record in ledger.
        """
        merge = EntityMergesLedger(
            merge_id=uuid.uuid4(),
            source_entity_id=source_id,
            target_entity_id=target_id,
            merge_reason=reason,
            merge_score=score,
            system_from=datetime.utcnow()
        )

        self.db.add(merge)
        await self.db.flush()

        return merge

    async def undo_merge(self, merge_id: uuid.UUID):
        """
        Undo a merge by closing its system_to interval.
        """
        await self.db.execute(
            update(EntityMergesLedger)
            .where(EntityMergesLedger.merge_id == merge_id)
            .where(EntityMergesLedger.system_to.is_(None))
            .values(
                system_to=datetime.utcnow(),
                reversed_by=merge_id
            )
        )

    async def get_canonical(self, entity_id: uuid.UUID) -> uuid.UUID:
        """
        Get the canonical entity ID for a given entity.
        Follows the merge chain to find the ultimate target.
        """
        # Start with the entity itself
        current_id = entity_id

        while True:
            # Check if there's an active merge for this entity
            result = await self.db.execute(
                select(EntityMergesLedger)
                .where(EntityMergesLedger.source_entity_id == current_id)
                .where(EntityMergesLedger.system_to.is_(None))
            )

            merge = result.scalar_one_or_none()

            if not merge:
                # No more merges, this is the canonical
                return current_id

            # Move to target
            current_id = merge.target_entity_id

    async def is_merged(self, entity_id: uuid.UUID) -> bool:
        """
        Check if an entity has been merged into another.
        """
        result = await self.db.execute(
            select(EntityMergesLedger)
            .where(EntityMergesLedger.source_entity_id == entity_id)
            .where(EntityMergesLedger.system_to.is_(None))
        )

        return result.scalar_one_or_none() is not None


class ContentDeduplicator:
    """
    Deduplicate artifacts based on content hash.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def is_duplicate(self, content_hash: str) -> Optional[uuid.UUID]:
        """
        Check if artifact with this content_hash already exists.
        Returns artifact_id if duplicate, None otherwise.
        """
        from backend.core.models import Artifact

        result = await self.db.execute(
            select(Artifact.artifact_id)
            .where(Artifact.content_hash == content_hash)
        )

        return result.scalar_one_or_none()


class ClaimDeduplicator:
    """
    Deduplicate claims based on semantic similarity.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_duplicate_claim(
        self,
        entity_id: uuid.UUID,
        attribute: str,
        value
    ) -> Optional[uuid.UUID]:
        """
        Find existing claim with same entity, attribute, and value.
        """
        from backend.core.models import Claim

        result = await self.db.execute(
            select(Claim)
            .where(Claim.entity_id == entity_id)
            .where(Claim.attribute == attribute)
            .where(Claim.value == value)
            .where(Claim.valid_to.is_(None))
            .where(Claim.system_to.is_(None))
        )

        existing = result.scalar_one_or_none()

        if existing:
            return existing.claim_id

        return None
