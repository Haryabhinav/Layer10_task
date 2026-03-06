"""
SQLAlchemy models for the Layer10 Memory System.
"""
from sqlalchemy import Column, String, Text, Boolean, Integer, Float, DateTime, ForeignKey, JSON as JSONB, CheckConstraint
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from .database import Base


class Artifact(Base):
    """Immutable source artifacts."""
    __tablename__ = "artifacts"

    artifact_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    content = Column(Text, nullable=False)
    content_hash = Column(Text, nullable=False, unique=True)
    structural_hash = Column(Text, nullable=False)
    source_id = Column(String, nullable=False)
    source_type = Column(String, nullable=False)
    ingested_at = Column(DateTime(timezone=True), server_default=func.now())
    is_redacted = Column(Boolean, default=False)
    author = Column(Text)
    event_timestamp = Column(DateTime(timezone=True))
    updated_timestamp = Column(DateTime(timezone=True))


class Entity(Base):
    """Bitemporal entity ledger."""
    __tablename__ = "entities"

    record_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    entity_id = Column(UUID, nullable=False, index=True)
    name = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)

    # Validity time
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_to = Column(DateTime(timezone=True))

    # System time
    system_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    system_to = Column(DateTime(timezone=True))

    # Lineage
    superseded_by = Column(UUID, ForeignKey("entities.record_id"))
    created_by_run = Column(UUID)

    __table_args__ = (
        CheckConstraint("valid_from < valid_to OR valid_to IS NULL", name="valid_time_order"),
        CheckConstraint("system_from < system_to OR system_to IS NULL", name="system_time_order"),
    )


class EntityMergesLedger(Base):
    """Immutable merge ledger."""
    __tablename__ = "entity_merges_ledger"

    merge_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    source_entity_id = Column(UUID, nullable=False, index=True)
    target_entity_id = Column(UUID, nullable=False, index=True)
    merge_reason = Column(Text, nullable=False)
    merge_score = Column(Float, nullable=False)

    # System time
    system_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    system_to = Column(DateTime(timezone=True))

    reversed_by = Column(UUID, ForeignKey("entity_merges_ledger.merge_id"))


class Claim(Base):
    """Bitemporal claims/facts."""
    __tablename__ = "claims"

    record_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    claim_id = Column(UUID, nullable=False, index=True)
    entity_id = Column(UUID, nullable=False, index=True)
    attribute = Column(String, nullable=False)
    value = Column(JSONB, nullable=False)
    confidence = Column(Float, nullable=False)
    statement = Column(Text)

    # Bitemporal
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_to = Column(DateTime(timezone=True))
    system_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    system_to = Column(DateTime(timezone=True))

    # Lineage
    superseded_by = Column(UUID, ForeignKey("claims.record_id"))
    extraction_run_id = Column(UUID, nullable=False)

    __table_args__ = (
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
    )


class Evidence(Base):
    """Evidence linking claims to artifacts."""
    __tablename__ = "evidence"

    evidence_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    claim_record_id = Column(UUID, ForeignKey("claims.record_id"), nullable=False, index=True)
    artifact_id = Column(UUID, ForeignKey("artifacts.artifact_id"), nullable=False, index=True)
    quote = Column(Text)
    char_start = Column(Integer)
    char_end = Column(Integer)
    timestamp = Column(DateTime(timezone=True))

    # System time
    system_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    system_to = Column(DateTime(timezone=True))


class ExtractionRun(Base):
    """Extraction pipeline run tracking."""
    __tablename__ = "extraction_runs"

    run_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    prompt_version = Column(String, nullable=False)
    model_version = Column(String, nullable=False)
    started_at = Column(DateTime(timezone=True), server_default=func.now())
    completed_at = Column(DateTime(timezone=True))
    status = Column(String, CheckConstraint("status IN ('RUNNING', 'COMPLETED', 'FAILED')"))


class ClaimDispute(Base):
    """Track conflicting claims."""
    __tablename__ = "claim_disputes"

    dispute_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    claim_id_1 = Column(UUID, nullable=False)
    claim_id_2 = Column(UUID, nullable=False)
    resolved = Column(Boolean, default=False)
    resolution_note = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class EntityAlias(Base):
    """Track entity aliases for deduplication and merging."""
    __tablename__ = "entity_aliases"

    alias_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    entity_id = Column(UUID, nullable=False, index=True)
    alias_name = Column(String, nullable=False)
    source = Column(String)  # Where this alias came from (e.g., 'extraction', 'manual')
    system_from = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    system_to = Column(DateTime(timezone=True))


class SystemEvent(Base):
    """Track system events for observability and audit logging."""
    __tablename__ = "system_events"

    event_id = Column(UUID, primary_key=True, default=uuid.uuid4)
    event_type = Column(String, nullable=False, index=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    component = Column(String, nullable=False, index=True)
    severity = Column(String, nullable=False, index=True)
    message = Column(Text, nullable=False)
    details = Column(JSONB)
    related_entity_id = Column(UUID)
    related_claim_id = Column(UUID)
    related_artifact_id = Column(UUID)
