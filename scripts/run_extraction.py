#!/usr/bin/env python3
"""
Run extraction pipeline on all artifacts in the database.

This script:
1. Fetches all unprocessed artifacts
2. Runs LLM extraction on each
3. Stores entities, claims, and evidence
4. Reports statistics
"""
import asyncio
import sys
from pathlib import Path

# Fix Windows console encoding issue
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy import select, func
from datetime import datetime

from backend.core.database import async_session_maker
from backend.core.models import Artifact, Evidence
from backend.extraction.pipeline import ExtractionPipeline
from backend.core.observability import ObservabilityLogger


async def main():
    """Main extraction runner."""
    print("=" * 70)
    print("LAYER10 EXTRACTION PIPELINE")
    print("=" * 70)
    print(f"Started: {datetime.utcnow().isoformat()}")
    print()

    # Statistics
    stats = {
        "total": 0,
        "success": 0,
        "failed": 0,
        "entities": 0,
        "claims": 0,
        "errors": []
    }

    async with async_session_maker() as session:
        # Initialize logger
        logger = ObservabilityLogger("extraction_runner", session)

        # Get only artifacts that haven't been extracted yet (no evidence records)
        # and have actual content
        from sqlalchemy.orm import selectinload
        result = await session.execute(
            select(Artifact)
            .outerjoin(Evidence, Artifact.artifact_id == Evidence.artifact_id)
            .where(Evidence.evidence_id.is_(None))
            .where(Artifact.content != None)
            .where(Artifact.content != '')
            .where(func.length(Artifact.content) > 50)  # Only artifacts with substantial content
        )
        artifacts = result.scalars().all()

        # Limit to 10 artifacts for quick testing
        artifacts = artifacts[:10]

        stats["total"] = len(artifacts)

        if stats["total"] == 0:
            print("No unprocessed artifacts found in database.")
            print("All artifacts have been extracted!")
            return 0

        print(f"Found {stats['total']} unprocessed artifacts to process")
        print()

        # Process each artifact
        pipeline = ExtractionPipeline(session)

        for i, artifact in enumerate(artifacts, 1):
            # Save artifact info before processing (in case of errors)
            artifact_source_id = artifact.source_id
            artifact_id_uuid = artifact.artifact_id  # Keep as UUID object

            print(f"[{i}/{stats['total']}] Processing: {artifact_source_id}")

            try:
                result = await pipeline.extract_from_artifact(artifact)

                stats["success"] += 1
                stats["entities"] += result.get("entities_count", 0)
                stats["claims"] += result.get("claims_count", 0)

                print(f"  ✓ Extracted {result.get('entities_count', 0)} entities, "
                      f"{result.get('claims_count', 0)} claims")

            except Exception as e:
                # Rollback the session to clear the failed transaction
                await session.rollback()
                # Clear session state to avoid issues with stale objects
                session.expire_all()

                stats["failed"] += 1
                error_msg = f"{artifact_source_id}: {str(e)}"
                stats["errors"].append(error_msg)

                # Log error using the logger's error method (not async)
                logger.error(
                    f"Extraction failed: {str(e)}",
                    details={
                        "artifact_source_id": artifact_source_id,
                        "artifact_id": str(artifact_id_uuid),
                        "error": str(e)
                    }
                )

                print(f"  ✗ Failed: {e}")

            print()

        # Print summary
        print("=" * 70)
        print("EXTRACTION SUMMARY")
        print("=" * 70)
        print(f"Total artifacts:     {stats['total']}")
        print(f"Successful:          {stats['success']}")
        print(f"Failed:              {stats['failed']}")
        print(f"Total entities:      {stats['entities']}")
        print(f"Total claims:        {stats['claims']}")

        if stats["errors"]:
            print()
            print("Errors:")
            for error in stats["errors"][:10]:  # Show first 10 errors
                print(f"  - {error}")
            if len(stats["errors"]) > 10:
                print(f"  ... and {len(stats['errors']) - 10} more")

        print()
        print(f"Completed: {datetime.utcnow().isoformat()}")
        print("=" * 70)

        return 0 if stats["failed"] == 0 else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
