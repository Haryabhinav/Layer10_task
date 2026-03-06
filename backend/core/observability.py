"""
Observability and event logging for the Layer10 Memory System.

Logs all critical events as required by spec:
- Extraction failures
- Validation failures
- Dedup merges
- Redactions
- Conflict creation
- Revision events
"""
import logging
import json
from datetime import datetime
from typing import Any, Dict, Optional
from enum import Enum
from sqlalchemy.ext.asyncio import AsyncSession
import uuid

from backend.core.models import SystemEvent


class EventType(str, Enum):
    """Types of events to log."""
    EXTRACTION_FAILURE = "extraction_failure"
    VALIDATION_FAILURE = "validation_failure"
    DEDUP_MERGE = "dedup_merge"
    REDACTION = "redaction"
    CONFLICT_CREATION = "conflict_creation"
    REVISION_EVENT = "revision_event"
    MERGE_REVERSAL = "merge_reversal"
    CLAIM_SUPERSESSION = "claim_supersession"


class ObservabilityLogger:
    """
    Centralized logging for all system events.
    """

    def __init__(self, component: str, db: Optional[AsyncSession] = None):
        """
        Initialize logger for a component.

        Args:
            component: Name of the component (e.g., "extraction", "deduplicator")
            db: Optional database session for persistent logging
        """
        self.component = component
        self.db = db
        self.logger = logging.getLogger(f"layer10.{component}")

        # Configure standard logging
        if not self.logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            self.logger.addHandler(handler)
            self.logger.setLevel(logging.INFO)

    def _log_to_db(
        self,
        event_type: EventType,
        severity: str,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        related_entity_id: Optional[uuid.UUID] = None,
        related_claim_id: Optional[uuid.UUID] = None,
        related_artifact_id: Optional[uuid.UUID] = None
    ):
        """Log event to database if session available."""
        if not self.db:
            return

        event = SystemEvent(
            event_type=event_type.value,
            component=self.component,
            severity=severity,
            message=message,
            details=details or {},
            related_entity_id=related_entity_id,
            related_claim_id=related_claim_id,
            related_artifact_id=related_artifact_id
        )

        self.db.add(event)

    def log_extraction_failure(
        self,
        artifact_id: uuid.UUID,
        error: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log extraction failure."""
        self.logger.error(f"Extraction failed for artifact {artifact_id}: {error}")
        self._log_to_db(
            EventType.EXTRACTION_FAILURE,
            "error",
            f"Extraction failed: {error}",
            {**(details or {}), "artifact_id": str(artifact_id), "error": error},
            related_artifact_id=artifact_id
        )

    def log_validation_failure(
        self,
        entity_type: str,
        errors: list,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log validation failure."""
        self.logger.warning(f"Validation failed for {entity_type}: {errors}")
        self._log_to_db(
            EventType.VALIDATION_FAILURE,
            "warning",
            f"Validation failed for {entity_type}",
            {**(details or {}), "entity_type": entity_type, "errors": errors}
        )

    def log_dedup_merge(
        self,
        source_entity_id: uuid.UUID,
        target_entity_id: uuid.UUID,
        reason: str,
        score: float,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log entity deduplication merge."""
        self.logger.info(
            f"Merged entity {source_entity_id} -> {target_entity_id} "
            f"(score: {score}, reason: {reason})"
        )
        self._log_to_db(
            EventType.DEDUP_MERGE,
            "info",
            f"Entity merge: {source_entity_id} -> {target_entity_id}",
            {**(details or {}), "source": str(source_entity_id), "target": str(target_entity_id),
             "reason": reason, "score": score},
            related_entity_id=target_entity_id
        )

    def log_redaction(
        self,
        artifact_id: uuid.UUID,
        reason: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log artifact redaction."""
        self.logger.warning(f"Artifact redacted: {artifact_id} - {reason}")
        self._log_to_db(
            EventType.REDACTION,
            "warning",
            f"Artifact redacted: {reason}",
            {**(details or {}), "artifact_id": str(artifact_id), "reason": reason},
            related_artifact_id=artifact_id
        )

    def log_conflict_creation(
        self,
        claim_id_1: uuid.UUID,
        claim_id_2: uuid.UUID,
        conflict_details: Dict[str, Any],
        details: Optional[Dict[str, Any]] = None
    ):
        """Log conflict detection."""
        self.logger.info(f"Conflict detected between claims {claim_id_1} and {claim_id_2}")
        self._log_to_db(
            EventType.CONFLICT_CREATION,
            "info",
            f"Conflict detected between claims",
            {**(details or {}), "claim_id_1": str(claim_id_1),
             "claim_id_2": str(claim_id_2), **conflict_details},
            related_claim_id=claim_id_1
        )

    def log_revision_event(
        self,
        claim_id: uuid.UUID,
        event_type: str,
        old_value: Any,
        new_value: Any,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log claim revision/supersession event."""
        self.logger.info(f"Revision event for claim {claim_id}: {event_type}")
        self._log_to_db(
            EventType.REVISION_EVENT,
            "info",
            f"Claim revision: {event_type}",
            {**(details or {}), "claim_id": str(claim_id), "event_type": event_type,
             "old_value": str(old_value), "new_value": str(new_value)},
            related_claim_id=claim_id
        )

    def log_merge_reversal(
        self,
        merge_id: uuid.UUID,
        source_entity_id: uuid.UUID,
        reason: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log merge reversal."""
        self.logger.info(f"Merge reversed: {merge_id} - entity {source_entity_id}")
        self._log_to_db(
            EventType.MERGE_REVERSAL,
            "info",
            f"Merge reversal: {reason}",
            {**(details or {}), "merge_id": str(merge_id),
             "source_entity_id": str(source_entity_id), "reason": reason},
            related_entity_id=source_entity_id
        )

    def log_claim_supersession(
        self,
        old_claim_id: uuid.UUID,
        new_claim_id: uuid.UUID,
        reason: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Log claim supersession."""
        self.logger.info(f"Claim superseded: {old_claim_id} -> {new_claim_id}")
        self._log_to_db(
            EventType.CLAIM_SUPERSESSION,
            "info",
            f"Claim superseded: {reason}",
            {**(details or {}), "old_claim_id": str(old_claim_id),
             "new_claim_id": str(new_claim_id), "reason": reason},
            related_claim_id=new_claim_id
        )

    def info(self, message: str, details: Optional[Dict[str, Any]] = None):
        """Log generic info message."""
        self.logger.info(message)
        self._log_to_db(
            EventType.REVISION_EVENT,
            "info",
            message,
            details
        )

    def warning(self, message: str, details: Optional[Dict[str, Any]] = None):
        """Log generic warning message."""
        self.logger.warning(message)
        self._log_to_db(
            EventType.REVISION_EVENT,
            "warning",
            message,
            details
        )

    def error(self, message: str, details: Optional[Dict[str, Any]] = None):
        """Log generic error message."""
        self.logger.error(message)
        self._log_to_db(
            EventType.EXTRACTION_FAILURE,
            "error",
            message,
            details
        )
