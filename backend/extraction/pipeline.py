"""
Extraction pipeline - extracts entities and claims from artifacts using LLM.
"""
import json
import uuid
import re
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from backend.core.models import Artifact, Entity, Claim, Evidence, ExtractionRun


def parse_llm_response(raw_text: str) -> Dict[str, Any]:
    """
    Robustly parse LLM JSON response, handling common issues.

    Handles:
    - Markdown code blocks (```json ... ```)
    - Truncated JSON by attempting to close brackets
    - Various edge cases

    Args:
        raw_text: Raw text response from LLM

    Returns:
        Parsed JSON dict, or empty dict if parsing fails
    """
    if not raw_text:
        return {}

    text = raw_text.strip()

    # Remove markdown code blocks if present
    if text.startswith("```"):
        # Find the closing ```
        lines = text.split("\n")
        if len(lines) > 1:
            # Remove first line (```json or ```) and last line (```)
            lines = lines[1:-1] if lines[-1].strip() == "```" else lines[1:]
            text = "\n".join(lines)
        else:
            # Single line case
            text = text.strip("`").replace("```json", "").replace("```", "")

    text = text.strip()

    # Try to fix truncated JSON by counting brackets
    open_braces = text.count("{")
    close_braces = text.count("}")
    open_brackets = text.count("[")
    close_brackets = text.count("]")

    # If truncated, add closing brackets
    if open_braces > close_braces:
        text += "}" * (open_braces - close_braces)
    if open_brackets > close_brackets:
        text += "]" * (open_brackets - close_brackets)

    # Attempt to parse
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # If still failing, try to extract JSON portion
        # Look for first { and last }
        first_brace = text.find("{")
        last_brace = text.rfind("}")

        if first_brace >= 0 and last_brace > first_brace:
            try:
                extracted = text[first_brace:last_brace + 1]
                return json.loads(extracted)
            except:
                pass

        # Last resort: try to fix common issues
        # Remove control characters that might break JSON
        text = re.sub(r'[\x00-\x1F\x7F]', '', text)

        try:
            return json.loads(text)
        except:
            # Return empty dict as fallback
            return {"entities": [], "claims": [], "_parse_error": str(e)}


class ExtractionPipeline:
    """
    Extract structured entities and claims from artifacts using LLM.

    Quality Gates:
    - Confidence threshold: Claims below threshold are rejected
    - Evidence requirement: Claims must have supporting evidence
    - Cross-evidence support: Claims with multiple sources get boost
    """

    # Quality gate thresholds (configurable)
    MIN_CONFIDENCE_THRESHOLD = 0.6
    REQUIRE_EVIDENCE = True
    BOOST_MULTI_EVIDENCE = True

    def __init__(self, db: AsyncSession, config: Optional[Dict] = None):
        self.db = db
        self.prompt_version = "v1.0"
        self.model_version = "gemini-2.5-flash"

        # Allow custom configuration
        if config:
            self.MIN_CONFIDENCE_THRESHOLD = config.get("min_confidence", self.MIN_CONFIDENCE_THRESHOLD)
            self.REQUIRE_EVIDENCE = config.get("require_evidence", self.REQUIRE_EVIDENCE)
            self.BOOST_MULTI_EVIDENCE = config.get("boost_multi_evidence", self.BOOST_MULTI_EVIDENCE)

    async def extract_from_artifact(self, artifact: Artifact) -> Dict[str, Any]:
        """
        Run extraction on an artifact.
        """
        # Create extraction run record
        run = ExtractionRun(
            prompt_version=self.prompt_version,
            model_version=self.model_version,
            status="RUNNING"
        )
        self.db.add(run)
        await self.db.flush()

        try:
            # Call LLM
            extracted_data = await self._call_llm(artifact.content)

            # Validate output
            is_valid, errors = self._validate_extraction(extracted_data)

            if not is_valid:
                # Attempt repair
                extracted_data = await self._repair_extraction(extracted_data, errors)

            # Process entities
            entity_ids = {}
            for entity_data in extracted_data.get("entities", []):
                entity = await self._create_or_update_entity(
                    entity_data,
                    artifact,
                    run.run_id
                )
                entity_ids[entity_data["logical_id"]] = entity.entity_id

            # Process claims with quality gates
            claims_created = 0
            claims_rejected = 0

            for claim_data in extracted_data.get("claims", []):
                result = await self._create_claim_with_quality_gates(
                    claim_data,
                    entity_ids,
                    artifact,
                    run.run_id
                )

                if result.get("created"):
                    claims_created += 1
                elif result.get("rejected"):
                    claims_rejected += 1

            # Update run status
            run.status = "COMPLETED"
            run.completed_at = datetime.utcnow()

            await self.db.commit()

            return {
                "success": True,
                "entities_count": len(entity_ids),
                "claims_count": claims_created,
                "claims_rejected": claims_rejected,
                "run_id": str(run.run_id)
            }

        except Exception as e:
            # Rollback first to clear any failed transaction state
            await self.db.rollback()
            # Then try to update the run status in a new transaction
            try:
                run.status = "FAILED"
                run.completed_at = datetime.utcnow()
                await self.db.commit()
            except Exception:
                # If we can't even update the run status, just rollback
                await self.db.rollback()
            raise

    async def _call_llm(self, content: str) -> Dict[str, Any]:
        """
        Call Google Gemini to extract entities and claims.
        """
        import google.generativeai as genai
        from backend.core.config import settings

        # Configure Gemini
        genai.configure(api_key=settings.gemini_api_key)

        # Create model
        model = genai.GenerativeModel(
            model_name=self.model_version,
            generation_config=genai.types.GenerationConfig(
                temperature=0,
                response_mime_type="application/json",
            )
        )

        prompt = self._build_extraction_prompt(content)

        # Call Gemini API
        response = await model.generate_content_async(prompt)

        # Use robust JSON parser
        return parse_llm_response(response.text)

    def _build_extraction_prompt(self, content: str) -> str:
        """
        Build extraction prompt.
        """
        return f"""
Extract entities and claims from the following text.

For each entity, provide:
- logical_id: A deterministic ID based on the entity name
- name: The entity name
- type: One of 'Person', 'Component', or 'Concept'
- attributes: A list of key-value pairs describing the entity

For each claim, provide:
- subject_logical_id: The logical_id of the subject entity
- predicate: The relationship or attribute
- object: The value (can be a string, number, or boolean)
- statement: A natural language statement of the fact
- evidence_quote: An exact quote from the text supporting this claim
- confidence: A number between 0 and 1

Text:
{content}

Respond with valid JSON in this format:
{{
  "entities": [
    {{
      "logical_id": "entity-1",
      "name": "Example Entity",
      "type": "Component",
      "attributes": [
        {{"key": "status", "value": "active"}}
      ]
    }}
  ],
  "claims": [
    {{
      "subject_logical_id": "entity-1",
      "predicate": "status",
      "object": "active",
      "statement": "Example Entity is currently active",
      "evidence_quote": "exact quote from text",
      "confidence": 0.95
    }}
  ]
}}
"""

    def _validate_extraction(self, data: Dict) -> tuple[bool, List[str]]:
        """
        Validate extraction output against schema.
        """
        errors = []

        # Check required top-level keys
        if "entities" not in data:
            errors.append("Missing 'entities' key")
        if "claims" not in data:
            errors.append("Missing 'claims' key")

        # Validate entities
        for i, entity in enumerate(data.get("entities", [])):
            if "logical_id" not in entity:
                errors.append(f"Entity {i}: missing logical_id")
            if "name" not in entity:
                errors.append(f"Entity {i}: missing name")
            if "type" not in entity:
                errors.append(f"Entity {i}: missing type")
            elif entity["type"] not in ["Person", "Component", "Concept"]:
                errors.append(f"Entity {i}: invalid type {entity['type']}")

        # Validate claims
        for i, claim in enumerate(data.get("claims", [])):
            if "subject_logical_id" not in claim:
                errors.append(f"Claim {i}: missing subject_logical_id")
            if "predicate" not in claim:
                errors.append(f"Claim {i}: missing predicate")
            if "object" not in claim:
                errors.append(f"Claim {i}: missing object")
            if "statement" not in claim:
                errors.append(f"Claim {i}: missing statement")
            if "evidence_quote" not in claim:
                errors.append(f"Claim {i}: missing evidence_quote")
            if "confidence" not in claim:
                errors.append(f"Claim {i}: missing confidence")
            elif not (0 <= claim["confidence"] <= 1):
                errors.append(f"Claim {i}: confidence out of range")

        return len(errors) == 0, errors

    async def _repair_extraction(self, data: Dict, errors: List[str]) -> Dict:
        """
        Attempt to repair common extraction errors.
        """
        # Add missing keys with defaults
        if "entities" not in data:
            data["entities"] = []
        if "claims" not in data:
            data["claims"] = []

        # Fix entity types
        for entity in data.get("entities", []):
            if "type" in entity and entity["type"] not in ["Person", "Component", "Concept"]:
                # Default to Concept
                entity["type"] = "Concept"

        # Clamp confidence values
        for claim in data.get("claims", []):
            if "confidence" in claim:
                claim["confidence"] = max(0.0, min(1.0, claim["confidence"]))

        return data

    def _check_quality_gates(
        self,
        claim_data: Dict,
        entity_ids: Dict[str, uuid.UUID]
    ) -> tuple[bool, str]:
        """
        Check if claim passes quality gates.

        Returns:
            (passes, reason) - If passes is False, reason contains explanation
        """
        # Gate 1: Subject entity must exist
        subject_id = entity_ids.get(claim_data["subject_logical_id"])
        if not subject_id:
            return False, "Subject entity not found"

        # Gate 2: Confidence threshold
        confidence = claim_data.get("confidence", 0.85)
        if confidence < self.MIN_CONFIDENCE_THRESHOLD:
            return False, f"Confidence {confidence:.2f} below threshold {self.MIN_CONFIDENCE_THRESHOLD}"

        # Gate 3: Evidence requirement
        if self.REQUIRE_EVIDENCE:
            quote = claim_data.get("evidence_quote", "")
            if not quote or len(quote.strip()) == 0:
                return False, "Missing evidence quote"

        return True, "OK"

    async def _check_cross_evidence_support(
        self,
        entity_id: uuid.UUID,
        attribute: str,
        value: Any
    ) -> int:
        """
        Check if this claim already has support from other artifacts.

        Returns:
            Number of existing evidence sources
        """
        from sqlalchemy import func, select

        # Find claims with same entity, attribute, value
        # Cast string value to JSONB for comparison
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import JSONB
        result = await self.db.execute(
            select(Claim.claim_id)
            .where(Claim.entity_id == entity_id)
            .where(Claim.attribute == attribute)
            .where(Claim.value == cast(str(value), JSONB))
            .where(Claim.valid_to.is_(None))
            .where(Claim.system_to.is_(None))
        )

        existing_claims = result.scalars().all()

        if not existing_claims:
            return 0

        # Count evidence for these claims
        claim_record_ids = [str(cid) for cid in existing_claims]

        result = await self.db.execute(
            select(func.count(func.distinct(Evidence.artifact_id)))
            .where(Evidence.claim_record_id.in_(claim_record_ids))
            .where(Evidence.system_to.is_(None))
        )

        return result.scalar() or 0

    async def _create_claim_with_quality_gates(
        self,
        claim_data: Dict,
        entity_ids: Dict[str, uuid.UUID],
        artifact: Artifact,
        run_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Create a claim with evidence, applying quality gates.

        Returns:
            Dict with 'created', 'rejected', or 'duplicate' status
        """
        # Quality Gate Check
        passes, reason = self._check_quality_gates(claim_data, entity_ids)

        if not passes:
            # Log rejection
            from backend.core.observability import ObservabilityLogger
            logger = ObservabilityLogger(self.db)
            await logger.log_event(
                event_type="quality_gate_rejection",
                component="extraction_pipeline",
                severity="WARNING",
                message=f"Claim rejected by quality gate: {reason}",
                details={
                    "claim_data": {
                        "subject": claim_data.get("subject_logical_id"),
                        "predicate": claim_data.get("predicate"),
                        "object": str(claim_data.get("object", "")),
                        "confidence": claim_data.get("confidence", 0.85)
                    },
                    "reason": reason
                }
            )

            return {"rejected": True, "reason": reason}

        # Check for cross-evidence support (deduplication)
        subject_id = entity_ids[claim_data["subject_logical_id"]]
        existing_evidence_count = await self._check_cross_evidence_support(
            subject_id,
            claim_data["predicate"],
            claim_data["object"]
        )

        if existing_evidence_count > 0:
            # This claim already exists with support from other sources
            # Just add evidence, don't create duplicate claim
            existing_claim = await self._find_existing_claim(
                subject_id,
                claim_data["predicate"],
                claim_data["object"]
            )

            if existing_claim:
                # Verify evidence quote exists in artifact
                quote = claim_data.get("evidence_quote", "")
                char_start = artifact.content.find(quote)
                char_end = char_start + len(quote) if char_start >= 0 else None

                if char_start >= 0:
                    # Add evidence to existing claim
                    evidence = Evidence(
                        claim_record_id=existing_claim.record_id,
                        artifact_id=artifact.artifact_id,
                        quote=quote,
                        char_start=char_start,
                        char_end=char_end,
                        timestamp=artifact.event_timestamp
                    )
                    self.db.add(evidence)
                    await self.db.flush()

                    return {
                        "duplicate": True,
                        "existing_claim_id": str(existing_claim.claim_id),
                        "evidence_added": True,
                        "total_evidence_count": existing_evidence_count + 1
                    }

        # Create new claim with evidence
        return await self._create_claim(
            claim_data,
            entity_ids,
            artifact,
            run_id
        )

    async def _find_existing_claim(
        self,
        entity_id: uuid.UUID,
        attribute: str,
        value: Any
    ) -> Optional[Claim]:
        """Find existing claim with matching entity, attribute, value."""
        # Cast string value to JSONB for comparison
        from sqlalchemy import cast
        from sqlalchemy.dialects.postgresql import JSONB
        result = await self.db.execute(
            select(Claim)
            .where(Claim.entity_id == entity_id)
            .where(Claim.attribute == attribute)
            .where(Claim.value == cast(str(value), JSONB))
            .where(Claim.valid_to.is_(None))
            .where(Claim.system_to.is_(None))
            .order_by(Claim.confidence.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def _create_or_update_entity(
        self,
        entity_data: Dict,
        artifact: Artifact,
        run_id: uuid.UUID
    ) -> Entity:
        """
        Create or update an entity.
        """
        from backend.graph.deduplicator import EntityCanonicalizer

        # Check if entity already exists
        result = await self.db.execute(
            select(Entity)
            .where(Entity.name == entity_data["name"])
            .where(Entity.entity_type == entity_data["type"])
            .where(Entity.valid_to.is_(None))
            .where(Entity.system_to.is_(None))
        )
        existing = result.scalar_one_or_none()

        if existing:
            return existing

        # Create new entity
        entity = Entity(
            entity_id=uuid.uuid4(),
            name=entity_data["name"],
            entity_type=entity_data["type"],
            valid_from=datetime.utcnow(),
            created_by_run=run_id
        )

        self.db.add(entity)
        await self.db.flush()

        return entity

    async def _create_claim(
        self,
        claim_data: Dict,
        entity_ids: Dict[str, uuid.UUID],
        artifact: Artifact,
        run_id: uuid.UUID
    ) -> Dict[str, Any]:
        """
        Create a claim with evidence.

        Returns:
            Dict with 'created': True and claim details
        """
        subject_id = entity_ids.get(claim_data["subject_logical_id"])

        if not subject_id:
            # Entity not found, skip
            return {"created": False, "reason": "Subject entity not found"}

        # Verify evidence quote exists in artifact
        quote = claim_data.get("evidence_quote", "")
        if quote and quote not in artifact.content:
            # Quote not found, skip
            return {"created": False, "reason": "Evidence quote not found in artifact"}

        # Find character offsets
        char_start = artifact.content.find(quote)
        char_end = char_start + len(quote) if char_start >= 0 else None

        if char_start < 0:
            # Quote not found exactly, try substring match
            return {"created": False, "reason": "Could not locate evidence quote in artifact"}

        # Create claim
        claim = Claim(
            claim_id=uuid.uuid4(),
            entity_id=subject_id,
            attribute=claim_data["predicate"],
            value=claim_data["object"],
            confidence=claim_data.get("confidence", 0.85),
            statement=claim_data.get("statement", ""),
            valid_from=datetime.utcnow(),
            extraction_run_id=run_id
        )

        self.db.add(claim)
        await self.db.flush()

        # Create evidence with timestamp from artifact
        evidence = Evidence(
            claim_record_id=claim.record_id,
            artifact_id=artifact.artifact_id,
            quote=quote,
            char_start=char_start,
            char_end=char_end,
            timestamp=artifact.event_timestamp
        )

        self.db.add(evidence)

        return {
            "created": True,
            "claim_id": str(claim.claim_id),
            "confidence": claim.confidence
        }
