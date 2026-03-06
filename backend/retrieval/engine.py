"""
Retrieval engine - queries memory graph and returns grounded context packs.
"""
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func

from backend.core.models import Entity, Claim, Evidence, Artifact


class RetrievalEngine:
    """
    Query the memory system and return grounded context packs.
    """

    def __init__(self, db: AsyncSession):
        self.db = db

    async def query(self, query_text: str) -> Dict[str, Any]:
        """
        Query current state of memory with ambiguity handling.

        Returns all claims including conflicting ones, allowing users to
        see when there are multiple perspectives or contradictory facts.
        """
        # Extract entities mentioned in query
        entities = await self._find_entities(query_text)

        if not entities:
            return {
                "entities": [],
                "claims": [],
                "evidence": [],
                "conflicts": [],
                "ambiguous_groups": [],
                "provenance": []
            }

        # Get ALL claims for these entities (including conflicting)
        claims = await self._get_claims_for_entities([e["entity_id"] for e in entities])

        # Get evidence for claims
        evidence = await self._get_evidence_for_claims([c["record_id"] for c in claims])

        # Check for conflicts and group ambiguous claims
        conflicts, ambiguous_groups = await self._analyze_conflicts_and_ambiguity(claims)

        # Get provenance
        provenance = list(set([e["source_id"] for e in evidence]))

        return {
            "entities": entities,
            "claims": claims,
            "evidence": evidence,
            "conflicts": conflicts,
            "ambiguous_groups": ambiguous_groups,
            "provenance": provenance
        }

    async def query_historical(
        self,
        query_text: str,
        as_of: datetime
    ) -> Dict[str, Any]:
        """
        Query memory as it was at a specific point in time.
        """
        # Find entities as of that time
        entities = await self._find_entities_historical(query_text, as_of)

        # Get claims as of that time
        claims = await self._get_claims_historical(
            [e["entity_id"] for e in entities],
            as_of
        )

        # Get evidence as of that time
        evidence = await self._get_evidence_historical(
            [c["record_id"] for c in claims],
            as_of
        )

        # Get provenance
        provenance = list(set([e["source_id"] for e in evidence]))

        return {
            "entities": entities,
            "claims": claims,
            "evidence": evidence,
            "conflicts": [],  # Historical conflicts not computed for now
            "provenance": provenance
        }

    async def _find_entities(self, query: str) -> List[Dict]:
        """
        Find entities matching query keywords.
        """
        # Simple keyword matching on entity names
        keywords = query.lower().split()

        # Build OR conditions for each keyword
        conditions = []
        for keyword in keywords:
            conditions.append(Entity.name.ilike(f"%{keyword}%"))

        if not conditions:
            return []

        result = await self.db.execute(
            select(Entity)
            .where(or_(*conditions))
            .where(Entity.valid_to.is_(None))
            .where(Entity.system_to.is_(None))
            .limit(10)
        )

        entities = result.scalars().all()

        return [
            {
                "entity_id": e.entity_id,
                "name": e.name,
                "entity_type": e.entity_type,
                "attributes": {}  # Empty attributes for query results
            }
            for e in entities
        ]

    async def _find_entities_historical(
        self,
        query: str,
        as_of: datetime
    ) -> List[Dict]:
        """
        Find entities as of historical timestamp.
        """
        keywords = query.lower().split()

        conditions = []
        for keyword in keywords:
            conditions.append(Entity.name.ilike(f"%{keyword}%"))

        if not conditions:
            return []

        result = await self.db.execute(
            select(Entity)
            .where(or_(*conditions))
            .where(Entity.valid_from <= as_of)
            .where(or_(Entity.valid_to > as_of, Entity.valid_to.is_(None)))
            .where(Entity.system_from <= as_of)
            .where(or_(Entity.system_to > as_of, Entity.system_to.is_(None)))
            .limit(10)
        )

        entities = result.scalars().all()

        return [
            {
                "entity_id": e.entity_id,
                "name": e.name,
                "entity_type": e.entity_type,
                "attributes": {}  # Empty attributes for query results
            }
            for e in entities
        ]

    async def _get_claims_for_entities(self, entity_ids: List[uuid.UUID]) -> List[Dict]:
        """
        Get current claims for entities.
        """
        if not entity_ids:
            return []

        result = await self.db.execute(
            select(Claim)
            .where(Claim.entity_id.in_(entity_ids))
            .where(Claim.valid_to.is_(None))
            .where(Claim.system_to.is_(None))
        )

        claims = result.scalars().all()

        return [
            {
                "record_id": str(c.record_id),
                "claim_id": str(c.claim_id),
                "entity_id": str(c.entity_id),
                "attribute": c.attribute,
                "value": c.value,
                "confidence": c.confidence,
                "statement": c.statement
            }
            for c in claims
        ]

    async def _get_claims_historical(
        self,
        entity_ids: List[uuid.UUID],
        as_of: datetime
    ) -> List[Dict]:
        """
        Get claims as of historical timestamp.
        """
        if not entity_ids:
            return []

        result = await self.db.execute(
            select(Claim)
            .where(Claim.entity_id.in_(entity_ids))
            .where(Claim.valid_from <= as_of)
            .where(or_(Claim.valid_to > as_of, Claim.valid_to.is_(None)))
            .where(Claim.system_from <= as_of)
            .where(or_(Claim.system_to > as_of, Claim.system_to.is_(None)))
        )

        claims = result.scalars().all()

        return [
            {
                "record_id": str(c.record_id),
                "claim_id": str(c.claim_id),
                "entity_id": str(c.entity_id),
                "attribute": c.attribute,
                "value": c.value,
                "confidence": c.confidence,
                "statement": c.statement
            }
            for c in claims
        ]

    async def _get_evidence_for_claims(self, claim_record_ids: List[str]) -> List[Dict]:
        """
        Get evidence for claims.
        """
        if not claim_record_ids:
            return []

        # Convert string IDs to UUIDs
        claim_uuids = [uuid.UUID(id) for id in claim_record_ids]

        result = await self.db.execute(
            select(Evidence, Artifact.content, Artifact.source_id)
            .join(Artifact, Evidence.artifact_id == Artifact.artifact_id)
            .where(Evidence.claim_record_id.in_(claim_uuids))
            .where(Evidence.system_to.is_(None))
        )

        rows = result.all()

        return [
            {
                "claim_id": str(row[0].claim_record_id),
                "excerpt": row[0].quote,
                "char_start": row[0].char_start,
                "char_end": row[0].char_end,
                "source_id": row[2]
            }
            for row in rows
        ]

    async def _get_evidence_historical(
        self,
        claim_record_ids: List[str],
        as_of: datetime
    ) -> List[Dict]:
        """
        Get evidence as of historical timestamp.
        """
        if not claim_record_ids:
            return []

        claim_uuids = [uuid.UUID(id) for id in claim_record_ids]

        result = await self.db.execute(
            select(Evidence, Artifact.content, Artifact.source_id)
            .join(Artifact, Evidence.artifact_id == Artifact.artifact_id)
            .where(Evidence.claim_record_id.in_(claim_uuids))
            .where(Evidence.system_from <= as_of)
            .where(or_(Evidence.system_to > as_of, Evidence.system_to.is_(None)))
        )

        rows = result.all()

        return [
            {
                "claim_id": str(row[0].claim_record_id),
                "excerpt": row[0].quote,
                "char_start": row[0].char_start,
                "char_end": row[0].char_end,
                "source_id": row[2]
            }
            for row in rows
        ]

    async def _find_conflicts(self, claim_record_ids: List[str]) -> List[Dict]:
        """
        Find conflicting claims (same entity/attribute, different values).
        """
        if len(claim_record_ids) < 2:
            return []

        claim_uuids = [uuid.UUID(id) for id in claim_record_ids]

        # Find claims with same entity_id and attribute but different values
        result = await self.db.execute(
            select(Claim)
            .where(Claim.record_id.in_(claim_uuids))
            .where(Claim.valid_to.is_(None))
        )

        claims = result.scalars().all()

        # Group by entity_id and attribute
        groups = {}
        for c in claims:
            key = (c.entity_id, c.attribute)
            if key not in groups:
                groups[key] = []
            groups[key].append(c)

        # Find groups with multiple different values
        conflicts = []
        for (entity_id, attribute), claim_list in groups.items():
            values = set([str(c.value) for c in claim_list])
            if len(values) > 1:
                conflicts.append({
                    "entity_id": str(entity_id),
                    "attribute": attribute,
                    "conflicting_values": list(values),
                    "claim_count": len(claim_list)
                })

        return conflicts

    async def _analyze_conflicts_and_ambiguity(
        self,
        claims: List[Dict]
    ) -> Tuple[List[Dict], List[Dict]]:
        """
        Analyze claims for conflicts and group ambiguous claims.

        Returns:
            (conflicts, ambiguous_groups) where:
            - conflicts: Simple list of conflicting attribute values
            - ambiguous_groups: Detailed grouping showing all options with evidence
        """
        # Group claims by (entity_id, attribute)
        claim_groups = {}
        for claim in claims:
            key = (claim["entity_id"], claim["attribute"])
            if key not in claim_groups:
                claim_groups[key] = []
            claim_groups[key].append(claim)

        conflicts = []
        ambiguous_groups = []

        for (entity_id, attribute), claim_list in claim_groups.items():
            # Get unique values
            unique_values = {}
            for claim in claim_list:
                value_str = str(claim["value"])
                if value_str not in unique_values:
                    unique_values[value_str] = {
                        "value": claim["value"],
                        "claims": [],
                        "evidence_count": 0
                    }
                unique_values[value_str]["claims"].append(claim)

            # If we have multiple conflicting values
            if len(unique_values) > 1:
                # Add to simple conflicts list
                conflicts.append({
                    "entity_id": entity_id,
                    "attribute": attribute,
                    "conflicting_values": list(unique_values.keys()),
                    "claim_count": len(claim_list)
                })

                # Create detailed ambiguous group
                ambiguous_group = {
                    "entity_id": entity_id,
                    "attribute": attribute,
                    "options": []
                }

                for value_str, value_data in unique_values.items():
                    # Calculate combined confidence for this value
                    confidences = [c["confidence"] for c in value_data["claims"]]
                    avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

                    # Count total evidence (would need evidence query, using claim count as proxy)
                    evidence_count = len(value_data["claims"])

                    ambiguous_group["options"].append({
                        "value": value_data["value"],
                        "claim_ids": [c["claim_id"] for c in value_data["claims"]],
                        "confidence": avg_confidence,
                        "supporting_claims": len(value_data["claims"]),
                        "statement": value_data["claims"][0].get("statement", "")
                    })

                # Sort by confidence (highest first)
                ambiguous_group["options"].sort(key=lambda x: x["confidence"], reverse=True)
                ambiguous_groups.append(ambiguous_group)

        return conflicts, ambiguous_groups
