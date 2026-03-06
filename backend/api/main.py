"""
FastAPI application and main endpoints.
"""
from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid


def parse_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse ISO datetime string, handling 'Z' suffix for UTC."""
    if value is None:
        return None
    # Replace 'Z' with '+00:00' for UTC
    if value.endswith('Z'):
        value = value[:-1] + '+00:00'
    return datetime.fromisoformat(value)

from backend.core.database import get_db, AsyncSession
from backend.core.models import Artifact, Entity, Claim, Evidence, ExtractionRun

app = FastAPI(
    title="Layer10 Memory System",
    description="Grounded Long-Term Memory via Structured Extraction",
    version="1.0.0"
)

# Configure CORS for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# Request/Response Models
# ============================================================

class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    version: str


class IngestRequest(BaseModel):
    content: str = Field(..., description="Artifact content to ingest")
    source_id: str = Field(..., description="Unique identifier for the source")
    source_type: str = Field(default="text", description="Type of source")
    author: Optional[str] = Field(None, description="Author of the artifact")
    event_timestamp: Optional[datetime] = Field(None, description="When the artifact event occurred (ISO format)")
    updated_timestamp: Optional[datetime] = Field(None, description="When the artifact was last updated (ISO format)")

    @field_validator('event_timestamp', 'updated_timestamp', mode='before')
    @classmethod
    def validate_datetime(cls, v: Optional[str]) -> Optional[datetime]:
        return parse_datetime(v)


class QueryRequest(BaseModel):
    query: str = Field(..., description="Query string")
    as_of: Optional[datetime] = Field(None, description="Historical query timestamp")


class IngestResponse(BaseModel):
    artifact_id: uuid.UUID
    content_hash: str
    ingested_at: datetime


class ClaimResponse(BaseModel):
    claim_id: uuid.UUID
    attribute: str
    value: Any
    confidence: float
    statement: Optional[str] = None


class EntityResponse(BaseModel):
    entity_id: uuid.UUID
    name: str
    entity_type: str
    attributes: Dict[str, Any]
    claims: List[ClaimResponse] = []


class ContextPack(BaseModel):
    entities: List[EntityResponse]
    claims: List[Dict[str, Any]]
    evidence: List[Dict[str, Any]]
    conflicts: List[Dict[str, Any]]
    provenance: List[str]


# ============================================================
# Endpoints
# ============================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow(),
        version="1.0.0"
    )


@app.get("/")
async def root():
    """API root endpoint."""
    return {
        "message": "Layer10 Memory System API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "health": "/health",
            "ready": "/ready",
            "api_docs": "/docs",
            "ingest": "/api/v1/ingest",
            "query": "/api/v1/query",
            "entities": "/api/v1/entities/{entity_id}",
            "integrity": "/api/v1/integrity"
        }
    }


@app.get("/ready")
async def readiness_check():
    """Readiness check - verify database connection."""
    try:
        # Try to get a session
        async for db in get_db():
            # Execute simple query
            result = await db.execute("SELECT 1")
            if result.scalar() == 1:
                return {"status": "ready", "dependencies": {"database": "ok"}}
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"Not ready: {e}")


@app.post("/api/v1/ingest", response_model=IngestResponse)
async def ingest_artifact(
    request: IngestRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db)
):
    """
    Ingest a new artifact into the memory system.
    Triggers extraction pipeline in background.
    """
    import hashlib
    import json

    # Compute content hash
    content_hash = hashlib.sha256(request.content.encode()).hexdigest()

    # Check for duplicate
    from sqlalchemy import select
    result = await db.execute(
        select(Artifact).where(Artifact.content_hash == content_hash)
    )
    existing = result.scalar_one_or_none()

    if existing:
        return IngestResponse(
            artifact_id=existing.artifact_id,
            content_hash=existing.content_hash,
            ingested_at=existing.ingested_at
        )

    # Create artifact
    artifact = Artifact(
        content=request.content,
        content_hash=content_hash,
        structural_hash=hashlib.sha256(
            json.dumps({"content": request.content}, sort_keys=True).encode()
        ).hexdigest(),
        source_id=request.source_id,
        source_type=request.source_type,
        author=request.author,
        event_timestamp=request.event_timestamp,
        updated_timestamp=request.updated_timestamp
    )

    db.add(artifact)
    await db.flush()  # Get the artifact_id

    # Trigger extraction in background
    from backend.extraction.pipeline import ExtractionPipeline
    pipeline = ExtractionPipeline(db)

    async def run_extraction():
        try:
            await pipeline.extract_from_artifact(artifact)
        except Exception as e:
            print(f"Extraction failed: {e}")

    background_tasks.add_task(run_extraction)

    return IngestResponse(
        artifact_id=artifact.artifact_id,
        content_hash=content_hash,
        ingested_at=artifact.ingested_at
    )


@app.post("/api/v1/query", response_model=ContextPack)
async def query_memory(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db)
):
    """
    Query the memory system and return a grounded context pack.
    """
    from backend.retrieval.engine import RetrievalEngine

    engine = RetrievalEngine(db)

    if request.as_of:
        # Historical query
        result = await engine.query_historical(request.query, request.as_of)
    else:
        # Current query
        result = await engine.query(request.query)

    return result


@app.get("/api/v1/entities/{entity_id}", response_model=EntityResponse)
async def get_entity(
    entity_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Get entity details including all current claims.
    """
    from sqlalchemy import select

    # Get current entity state
    result = await db.execute(
        select(Entity)
        .where(Entity.entity_id == entity_id)
        .where(Entity.valid_to.is_(None))
        .where(Entity.system_to.is_(None))
    )
    entity = result.scalar_one_or_none()

    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")

    # Get claims
    result = await db.execute(
        select(Claim)
        .where(Claim.entity_id == entity_id)
        .where(Claim.valid_to.is_(None))
        .where(Claim.system_to.is_(None))
    )
    claims = result.scalars().all()

    # Build attributes dict
    attributes = {}
    claim_responses = []
    for claim in claims:
        attributes[claim.attribute] = claim.value
        claim_responses.append(ClaimResponse(
            claim_id=claim.claim_id,
            attribute=claim.attribute,
            value=claim.value,
            confidence=claim.confidence,
            statement=claim.statement
        ))

    return EntityResponse(
        entity_id=entity.entity_id,
        name=entity.name,
        entity_type=entity.entity_type,
        attributes=attributes,
        claims=claim_responses
    )


@app.post("/api/v1/merges")
async def create_merge(
    source_entity_id: uuid.UUID,
    target_entity_id: uuid.UUID,
    reason: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Merge one entity into another (canonicalization).
    """
    from backend.graph.deduplicator import EntityCanonicalizer

    canonicalizer = EntityCanonicalizer(db)
    merge_record = await canonicalizer.merge(source_entity_id, target_entity_id, reason)

    return {
        "merge_id": merge_record.merge_id,
        "source_entity_id": source_entity_id,
        "target_entity_id": target_entity_id,
        "status": "merged"
    }


@app.post("/api/v1/merges/{merge_id}/undo")
async def undo_merge(
    merge_id: uuid.UUID,
    db: AsyncSession = Depends(get_db)
):
    """
    Undo a merge operation.
    """
    from backend.graph.deduplicator import EntityCanonicalizer

    canonicalizer = EntityCanonicalizer(db)
    await canonicalizer.undo_merge(merge_id)

    return {
        "merge_id": merge_id,
        "status": "undone"
    }


@app.get("/api/v1/integrity")
async def integrity_check(db: AsyncSession = Depends(get_db)):
    """
    Run memory integrity checks.
    """
    from backend.verification.integrity import MemoryIntegrityChecker

    checker = MemoryIntegrityChecker(db)
    report = await checker.run_all_checks()

    return report
