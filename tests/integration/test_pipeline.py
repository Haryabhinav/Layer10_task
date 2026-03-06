"""
Integration tests for end-to-end workflows.
"""
import pytest
from datetime import datetime
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.models import Artifact, Entity, Claim, Evidence


class TestIngestionToExtractionToGraph:
    """Test full pipeline from artifact ingestion to graph storage."""

    async def test_end_to_end_ingestion(self, db_session: AsyncSession):
        """Ingest artifact, extract claims, store in graph."""
        # Note: This would require LLM mocking in real implementation
        # For now, test the database flow

        # Create artifact
        artifact = Artifact(
            content="The PodSecurityPolicy feature will be deprecated in version 1.25.",
            content_hash="test_hash_001",
            structural_hash="test_struct_hash_001",
            source_id="test_issue_123",
            source_type="github_issue"
        )

        db_session.add(artifact)
        await db_session.commit()

        # Create entity
        entity = Entity(
            record_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            name="PodSecurityPolicy",
            entity_type="Component",
            valid_from=datetime.utcnow()
        )

        db_session.add(entity)
        await db_session.flush()

        # Create claim
        claim = Claim(
            record_id=uuid.uuid4(),
            claim_id=uuid.uuid4(),
            entity_id=entity.entity_id,
            attribute="status",
            value="deprecated",
            confidence=0.95,
            valid_from=datetime.utcnow(),
            extraction_run_id=uuid.uuid4()
        )

        db_session.add(claim)
        await db_session.flush()

        # Create evidence
        evidence = Evidence(
            claim_record_id=claim.record_id,
            artifact_id=artifact.artifact_id,
            quote="PodSecurityPolicy feature will be deprecated",
            char_start=4,
            char_end=38
        )

        db_session.add(evidence)
        await db_session.commit()

        # Verify all stored
        assert artifact.artifact_id is not None
        assert entity.entity_id is not None
        assert claim.claim_id is not None
        assert evidence.evidence_id is not None

    async def test_evidence_grounding(self, db_session: AsyncSession):
        """Every claim must have evidence."""
        # Create claim without evidence
        claim = Claim(
            record_id=uuid.uuid4(),
            claim_id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            attribute="test",
            value="test_value",
            confidence=0.9,
            valid_from=datetime.utcnow(),
            extraction_run_id=uuid.uuid4()
        )

        db_session.add(claim)
        await db_session.commit()

        # Verify integrity check fails
        from backend.verification.integrity import MemoryIntegrityChecker

        checker = MemoryIntegrityChecker(db_session)
        result = await checker._check_claims_have_evidence()

        assert result["violations"] >= 1
