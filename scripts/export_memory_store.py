#!/usr/bin/env python3
"""
Export the Layer10 memory store to a serialized JSON format.
This creates a complete snapshot of the knowledge graph including entities,
claims, evidence, and their relationships.
"""
import asyncio
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import select
from backend.core.database import get_db
from backend.core.models import Artifact, Entity, Claim, Evidence, EntityMergesLedger


async def export_memory_store(output_file: str = "outputs/memory_store.json"):
    """Export the entire memory store to a JSON file."""
    print("=" * 70)
    print("LAYER10 MEMORY STORE EXPORT")
    print("=" * 70)
    print(f"Started: {datetime.utcnow().isoformat()}")
    print()

    output_data = {
        "export_metadata": {
            "exported_at": datetime.utcnow().isoformat(),
            "version": "1.0.0",
            "format": "layer10_memory_store_v1"
        },
        "artifacts": [],
        "entities": [],
        "claims": [],
        "evidence": [],
        "entity_merges": [],
        "statistics": {}
    }

    async for db in get_db():
        # Export artifacts
        print("Exporting artifacts...")
        result = await db.execute(select(Artifact))
        artifacts = result.scalars().all()
        print(f"  Found {len(artifacts)} artifacts")

        for artifact in artifacts:
            output_data["artifacts"].append({
                "artifact_id": str(artifact.artifact_id),
                "content_hash": artifact.content_hash,
                "source_id": artifact.source_id,
                "source_type": artifact.source_type,
                "author": artifact.author,
                "content": artifact.content,
                "event_timestamp": artifact.event_timestamp.isoformat() if artifact.event_timestamp else None,
                "updated_timestamp": artifact.updated_timestamp.isoformat() if artifact.updated_timestamp else None,
                "ingested_at": artifact.ingested_at.isoformat() if artifact.ingested_at else None,
                "is_redacted": artifact.is_redacted
            })

        # Export entities (current active ones)
        print("Exporting entities...")
        result = await db.execute(
            select(Entity)
            .where(Entity.valid_to.is_(None))
            .where(Entity.system_to.is_(None))
        )
        entities = result.scalars().all()
        print(f"  Found {len(entities)} active entities")

        for entity in entities:
            output_data["entities"].append({
                "record_id": str(entity.record_id),
                "entity_id": str(entity.entity_id),
                "name": entity.name,
                "entity_type": entity.entity_type,
                "valid_from": entity.valid_from.isoformat() if entity.valid_from else None,
                "valid_to": entity.valid_to.isoformat() if entity.valid_to else None,
                "system_from": entity.system_from.isoformat() if entity.system_from else None,
                "system_to": entity.system_to.isoformat() if entity.system_to else None,
                "superseded_by": str(entity.superseded_by) if entity.superseded_by else None
            })

        # Export claims (current active ones)
        print("Exporting claims...")
        result = await db.execute(
            select(Claim)
            .where(Claim.valid_to.is_(None))
            .where(Claim.system_to.is_(None))
        )
        claims = result.scalars().all()
        print(f"  Found {len(claims)} active claims")

        for claim in claims:
            output_data["claims"].append({
                "record_id": str(claim.record_id),
                "claim_id": str(claim.claim_id),
                "entity_id": str(claim.entity_id),
                "attribute": claim.attribute,
                "value": claim.value,
                "confidence": claim.confidence,
                "statement": claim.statement,
                "valid_from": claim.valid_from.isoformat() if claim.valid_from else None,
                "valid_to": claim.valid_to.isoformat() if claim.valid_to else None,
                "system_from": claim.system_from.isoformat() if claim.system_from else None,
                "system_to": claim.system_to.isoformat() if claim.system_to else None,
                "superseded_by": str(claim.superseded_by) if claim.superseded_by else None,
                "extraction_run_id": str(claim.extraction_run_id)
            })

        # Export evidence
        print("Exporting evidence...")
        result = await db.execute(
            select(Evidence)
            .where(Evidence.system_to.is_(None))
        )
        evidence_items = result.scalars().all()
        print(f"  Found {len(evidence_items)} evidence items")

        for evidence in evidence_items:
            output_data["evidence"].append({
                "evidence_id": str(evidence.evidence_id),
                "claim_record_id": str(evidence.claim_record_id),
                "artifact_id": str(evidence.artifact_id),
                "quote": evidence.quote,
                "char_start": evidence.char_start,
                "char_end": evidence.char_end,
                "timestamp": evidence.timestamp.isoformat() if evidence.timestamp else None,
                "system_from": evidence.system_from.isoformat() if evidence.system_from else None,
                "system_to": evidence.system_to.isoformat() if evidence.system_to else None
            })

        # Export entity merges
        print("Exporting entity merges...")
        result = await db.execute(
            select(EntityMergesLedger)
            .where(EntityMergesLedger.system_to.is_(None))
        )
        merges = result.scalars().all()
        print(f"  Found {len(merges)} active merges")

        for merge in merges:
            output_data["entity_merges"].append({
                "merge_id": str(merge.merge_id),
                "source_entity_id": str(merge.source_entity_id),
                "target_entity_id": str(merge.target_entity_id),
                "merge_reason": merge.merge_reason,
                "merge_score": merge.merge_score,
                "system_from": merge.system_from.isoformat() if merge.system_from else None,
                "system_to": merge.system_to.isoformat() if merge.system_to else None,
                "reversed_by": str(merge.reversed_by) if merge.reversed_by else None
            })

        # Calculate statistics
        print("Calculating statistics...")
        output_data["statistics"] = {
            "total_artifacts": len(artifacts),
            "active_entities": len(entities),
            "active_claims": len(claims),
            "total_evidence": len(evidence_items),
            "active_merges": len(merges),
            "entities_by_type": {},
            "claims_by_confidence": {
                "high": len([c for c in claims if c.confidence >= 0.9]),
                "medium": len([c for c in claims if 0.7 <= c.confidence < 0.9]),
                "low": len([c for c in claims if c.confidence < 0.7])
            }
        }

        # Count entities by type
        for entity in entities:
            etype = entity.entity_type
            output_data["statistics"]["entities_by_type"][etype] = \
                output_data["statistics"]["entities_by_type"].get(etype, 0) + 1

        break  # Only need one DB session

    # Write to file
    print()
    print(f"Writing to {output_file}...")
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print()
    print("=" * 70)
    print("EXPORT SUMMARY")
    print("=" * 70)
    print(f"Artifacts:     {output_data['statistics']['total_artifacts']}")
    print(f"Entities:      {output_data['statistics']['active_entities']}")
    print(f"Claims:        {output_data['statistics']['active_claims']}")
    print(f"Evidence:      {output_data['statistics']['total_evidence']}")
    print(f"Merges:        {output_data['statistics']['active_merges']}")
    print()
    print(f"Entity Types:")
    for etype, count in output_data['statistics']['entities_by_type'].items():
        print(f"  {etype}: {count}")
    print()
    print(f"Claim Confidence:")
    print(f"  High (>=0.9):   {output_data['statistics']['claims_by_confidence']['high']}")
    print(f"  Medium (0.7-0.9): {output_data['statistics']['claims_by_confidence']['medium']}")
    print(f"  Low (<0.7):     {output_data['statistics']['claims_by_confidence']['low']}")
    print()
    print(f"Completed: {datetime.utcnow().isoformat()}")
    print("=" * 70)

    return output_data


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Export Layer10 memory store to JSON")
    parser.add_argument(
        "--output",
        "-o",
        default="outputs/memory_store.json",
        help="Output file path"
    )

    args = parser.parse_args()
    asyncio.run(export_memory_store(args.output))
