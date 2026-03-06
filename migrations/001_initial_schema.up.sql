-- Migration 001: Complete Schema for Layer10 Memory System
-- Consolidated schema with all spec-compliant fields

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ============================================================
-- 1. Artifacts (The Source of Truth)
-- Immutable. Deduplication logic handles identical payloads.
-- ============================================================
CREATE TABLE artifacts (
    artifact_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    content TEXT NOT NULL,
    -- Hashes for multi-layer deduplication
    content_hash TEXT NOT NULL UNIQUE,
    structural_hash TEXT NOT NULL,
    source_id TEXT NOT NULL,
    source_type TEXT NOT NULL,  -- 'github_issue', 'email', 'slack', etc.
    ingested_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    is_redacted BOOLEAN DEFAULT FALSE,
    -- Spec-required fields (added via schema consolidation)
    author TEXT,
    event_timestamp TIMESTAMPTZ,
    updated_timestamp TIMESTAMPTZ
);

CREATE INDEX idx_artifacts_content_hash ON artifacts(content_hash);
CREATE INDEX idx_artifacts_structural_hash ON artifacts(structural_hash);
CREATE INDEX idx_artifacts_source_id ON artifacts(source_id);
CREATE INDEX idx_artifacts_event_timestamp ON artifacts(event_timestamp);
CREATE INDEX idx_artifacts_updated_timestamp ON artifacts(updated_timestamp);

-- ============================================================
-- 2. Entities (Bitemporal Ledger)
-- Never updated. New rows represent state changes over time.
-- ============================================================
CREATE TABLE entities (
    record_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id UUID NOT NULL,  -- Logical ID linking states together
    name TEXT NOT NULL,
    entity_type TEXT NOT NULL,  -- 'person', 'component', 'concept'

    -- Validity Time: When is this fact true in the real world?
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,  -- NULL means currently valid

    -- Transaction Time: When did the system record this belief?
    system_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    system_to TIMESTAMPTZ,  -- NULL means currently active in system

    -- Lineage
    superseded_by UUID REFERENCES entities(record_id),  -- Forward pointer
    created_by_run UUID,

    CONSTRAINT valid_time_order CHECK (valid_from < valid_to OR valid_to IS NULL),
    CONSTRAINT system_time_order CHECK (system_from < system_to OR system_to IS NULL)
);

CREATE INDEX idx_entities_entity_id ON entities(entity_id);
CREATE INDEX idx_entities_bitemporal ON entities (entity_id, valid_from, system_from);
CREATE INDEX idx_entities_active ON entities(entity_id) WHERE valid_to IS NULL AND system_to IS NULL;
CREATE INDEX idx_entities_name ON entities(name);

-- ============================================================
-- 3. Canonical Resolution (Merge Ledger)
-- Immutable record of merges, allowing reversal.
-- ============================================================
CREATE TABLE entity_merges_ledger (
    merge_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    source_entity_id UUID NOT NULL,
    target_entity_id UUID NOT NULL,
    merge_reason TEXT NOT NULL,
    merge_score FLOAT NOT NULL,

    -- Transaction Time (Merges only happen in system time)
    system_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    system_to TIMESTAMPTZ,

    reversed_by UUID REFERENCES entity_merges_ledger(merge_id)
);

CREATE INDEX idx_merges_source ON entity_merges_ledger(source_entity_id);
CREATE INDEX idx_merges_target ON entity_merges_ledger(target_entity_id);
CREATE INDEX idx_merges_active ON entity_merges_ledger(source_entity_id) WHERE system_to IS NULL;

-- ============================================================
-- 4. Claims & Grounding (Bitemporal)
-- Represents extracted facts.
-- ============================================================
CREATE TABLE claims (
    record_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id UUID NOT NULL,
    entity_id UUID NOT NULL,  -- Logical entity ID
    attribute TEXT NOT NULL,
    value JSONB NOT NULL,
    confidence FLOAT NOT NULL CHECK (confidence >= 0 AND confidence <= 1),
    statement TEXT,  -- Natural language representation (spec-required)

    -- Bitemporal
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    system_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    system_to TIMESTAMPTZ,

    superseded_by UUID REFERENCES claims(record_id),
    extraction_run_id UUID NOT NULL,

    CONSTRAINT claims_entity_fkey FOREIGN KEY (entity_id) REFERENCES entities(entity_id)
);

CREATE INDEX idx_claims_claim_id ON claims(claim_id);
CREATE INDEX idx_claims_entity_id ON claims(entity_id);
CREATE INDEX idx_claims_bitemporal ON claims (entity_id, valid_from, system_from);
CREATE INDEX idx_claims_active ON claims(entity_id) WHERE valid_to IS NULL AND system_to IS NULL;
CREATE INDEX idx_claims_statement ON claims(statement TEXT_PATTERN_OPS);

-- ============================================================
-- 5. Evidence & Redaction Cascade
-- Links claims to artifacts. If evidence invalidates, claims decay.
-- ============================================================
CREATE TABLE evidence (
    evidence_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_record_id UUID NOT NULL REFERENCES claims(record_id),
    artifact_id UUID NOT NULL REFERENCES artifacts(artifact_id),
    quote TEXT,

    -- Character offsets for grounding
    char_start INT,
    char_end INT,

    timestamp TIMESTAMPTZ,  -- When evidence was extracted (spec-required)

    -- System time only for evidence linkage
    system_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    system_to TIMESTAMPTZ
);

CREATE INDEX idx_evidence_claim ON evidence(claim_record_id);
CREATE INDEX idx_evidence_artifact ON evidence(artifact_id);
CREATE INDEX idx_evidence_active ON evidence(claim_record_id) WHERE system_to IS NULL;
CREATE INDEX idx_evidence_timestamp ON evidence(timestamp);

-- ============================================================
-- 6. Extraction Pipeline Versioning
-- ============================================================
CREATE TABLE extraction_runs (
    run_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    prompt_version TEXT NOT NULL,
    model_version TEXT NOT NULL,
    started_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ,
    status TEXT CHECK (status IN ('RUNNING', 'COMPLETED', 'FAILED'))
);

-- ============================================================
-- 7. Claim Disputes (for tracking conflicting claims)
-- ============================================================
CREATE TABLE claim_disputes (
    dispute_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    claim_id_1 UUID NOT NULL,
    claim_id_2 UUID NOT NULL,
    resolved BOOLEAN DEFAULT FALSE,
    resolution_note TEXT,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT claim_disputes_unique UNIQUE (claim_id_1, claim_id_2)
);

-- ============================================================
-- 8. Entity Aliases (for tracking alternative names)
-- ============================================================
CREATE TABLE entity_aliases (
    alias_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    entity_id UUID NOT NULL,
    alias_name TEXT NOT NULL,
    source TEXT,
    system_from TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    system_to TIMESTAMPTZ
);

CREATE INDEX idx_entity_aliases_entity_id ON entity_aliases(entity_id);
CREATE INDEX idx_entity_aliases_active ON entity_aliases(entity_id) WHERE system_to IS NULL;

-- ============================================================
-- 9. System Events (for observability and audit logging)
-- ============================================================
CREATE TABLE system_events (
    event_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    event_type TEXT NOT NULL,
    timestamp TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    component TEXT NOT NULL,
    severity TEXT NOT NULL,
    message TEXT NOT NULL,
    details JSONB,
    related_entity_id UUID,
    related_claim_id UUID,
    related_artifact_id UUID
);

CREATE INDEX idx_system_events_type ON system_events(event_type);
CREATE INDEX idx_system_events_timestamp ON system_events(timestamp DESC);
CREATE INDEX idx_system_events_component ON system_events(component);
CREATE INDEX idx_system_events_severity ON system_events(severity);

-- ============================================================
-- View: Active Canonical Entities
-- ============================================================
CREATE OR REPLACE VIEW active_canonical_entities AS
WITH RECURSIVE merge_tree AS (
    -- Base: Entities that haven't been merged away
    SELECT e.entity_id AS original_id, e.entity_id AS canonical_id
    FROM entities e
    WHERE e.system_to IS NULL
      AND NOT EXISTS (
          SELECT 1 FROM entity_merges_ledger ml
          WHERE ml.source_entity_id = e.entity_id AND ml.system_to IS NULL
      )

    UNION ALL

    -- Recursive: Follow the merge chain to the target
    SELECT ml.source_entity_id, mt.canonical_id
    FROM entity_merges_ledger ml
    JOIN merge_tree mt ON ml.target_entity_id = mt.original_id
    WHERE ml.system_to IS NULL
)
SELECT original_id, canonical_id FROM merge_tree;

-- ============================================================
-- Comments for documentation
-- ============================================================
COMMENT ON COLUMN artifacts.author IS 'Author of the artifact (e.g., GitHub username, email sender)';
COMMENT ON COLUMN artifacts.event_timestamp IS 'When the artifact event occurred (e.g., issue created, email sent)';
COMMENT ON COLUMN artifacts.updated_timestamp IS 'When the artifact was last updated (e.g., issue edited, email modified)';
COMMENT ON COLUMN claims.statement IS 'Natural language representation of the claim';
COMMENT ON COLUMN evidence.timestamp IS 'When the evidence was extracted or created';
