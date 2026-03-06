"""
Memory integrity verification.
"""
from datetime import datetime
from typing import Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, not_, exists
from backend.core.models import Claim, Entity, Evidence, Artifact, EntityMergesLedger


class MemoryIntegrityChecker:
    """
    Run automated integrity checks on the memory graph.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def run_all_checks(self) -> Dict[str, Any]:
        """
        Run all integrity checks and return comprehensive report.
        """
        checks = {
            "no_claim_without_evidence": await self._check_claims_have_evidence(),
            "no_entity_without_source": await self._check_entities_have_source(),
            "no_merge_without_audit_trail": await self._check_merge_audit_trails(),
            "no_overlapping_current_claims": await self._check_overlapping_claims(),
            "all_claims_have_confidence": await self._check_confidence_scores(),
            "all_artifacts_have_hash": await self._check_content_hashes()
        }

        all_passed = all(c["passed"] for c in checks.values())

        return {
            "timestamp": datetime.utcnow().isoformat(),
            "overall_status": "PASS" if all_passed else "FAIL",
            "checks": checks
        }

    async def _check_claims_have_evidence(self) -> Dict:
        """
        CHECK: No claim without evidence
        """
        result = await self.db.execute(
            select(Claim)
            .where(Claim.valid_to.is_(None))
            .where(
                ~exists()
                .where(Evidence.claim_record_id == Claim.record_id)
                .where(Evidence.system_to.is_(None))
            )
        )

        claims_without = result.scalars().all()

        return {
            "check_name": "no_claim_without_evidence",
            "passed": len(claims_without) == 0,
            "violations": len(claims_without),
            "details": [str(c.claim_id) for c in claims_without[:5]]
        }

    async def _check_entities_have_source(self) -> Dict:
        """
        CHECK: No entity without source (via claims -> evidence)
        """
        result = await self.db.execute(
            select(Entity)
            .where(Entity.valid_to.is_(None))
            .where(
                ~exists()
                .where(Claim.entity_id == Entity.entity_id)
                .where(Claim.valid_to.is_(None))
                .where(
                    exists()
                    .where(Evidence.claim_record_id == Claim.record_id)
                    .where(Evidence.system_to.is_(None))
                )
            )
        )

        entities_without = result.scalars().all()

        return {
            "check_name": "no_entity_without_source",
            "passed": len(entities_without) == 0,
            "violations": len(entities_without),
            "details": [e.name for e in entities_without[:5]]
        }

    async def _check_merge_audit_trails(self) -> Dict:
        """
        CHECK: No merge without audit trail
        """
        result = await self.db.execute(
            select(EntityMergesLedger)
            .where(EntityMergesLedger.system_to.is_(None))
            .where(
                and_(
                    EntityMergesLedger.merge_reason.is_(None),
                    EntityMergesLedger.merge_score.is_(None)
                )
            )
        )

        merges_without_audit = result.all()

        return {
            "check_name": "no_merge_without_audit_trail",
            "passed": len(merges_without_audit) == 0,
            "violations": len(merges_without_audit),
            "details": [str(m.merge_id) for m in merges_without_audit[:5]]
        }

    async def _check_overlapping_claims(self) -> Dict:
        """
        CHECK: No current claim overlapping conflicting current claim
        """
        # Find claims with same entity_id, attribute but different values
        result = await self.db.execute(
            select(
                Claim.entity_id,
                Claim.attribute,
                func.count().label("count")
            )
            .where(Claim.valid_to.is_(None))
            .group_by(Claim.entity_id, Claim.attribute)
            .having(func.count() > 1)
        )

        overlapping = result.all()

        # For each group, check if values differ
        conflicts = []
        for row in overlapping:
            # Get actual values for this group
            values_result = await self.db.execute(
                select(Claim.value)
                .where(Claim.entity_id == row.entity_id)
                .where(Claim.attribute == row.attribute)
                .where(Claim.valid_to.is_(None))
                .distinct()
            )

            values = [str(v[0]) for v in values_result.all()]

            if len(values) > 1:
                conflicts.append({
                    "entity_id": str(row.entity_id),
                    "attribute": row.attribute,
                    "conflicting_values": values
                })

        return {
            "check_name": "no_overlapping_current_claims",
            "passed": len(conflicts) == 0,
            "violations": len(conflicts),
            "details": conflicts[:5]
        }

    async def _check_confidence_scores(self) -> Dict:
        """
        CHECK: All claims have confidence score
        """
        result = await self.db.execute(
            select(Claim)
            .where(Claim.valid_to.is_(None))
            .where(
                or_(
                    Claim.confidence.is_(None),
                    Claim.confidence < 0,
                    Claim.confidence > 1
                )
            )
        )

        invalid_confidence = result.all()

        return {
            "check_name": "all_claims_have_confidence",
            "passed": len(invalid_confidence) == 0,
            "violations": len(invalid_confidence),
            "details": [str(c.claim_id) for c in invalid_confidence[:5]]
        }

    async def _check_content_hashes(self) -> Dict:
        """
        CHECK: All artifacts have content_hash
        """
        result = await self.db.execute(
            select(Artifact)
            .where(Artifact.content_hash.is_(None))
        )

        missing_hashes = result.all()

        return {
            "check_name": "all_artifacts_have_content_hash",
            "passed": len(missing_hashes) == 0,
            "violations": len(missing_hashes),
            "details": [str(a.artifact_id) for a in missing_hashes[:5]]
        }
