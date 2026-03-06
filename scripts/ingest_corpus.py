#!/usr/bin/env python3
"""
Ingest corpus JSON file into the Layer10 memory system.

This script reads a corpus file (like kubernetes_corpus.json) and
ingests all artifacts into the database via the API.
"""
import asyncio
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

import httpx

# Fix Windows console encoding issue
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')


async def ingest_corpus_file(
    corpus_file: str,
    api_url: str = "http://localhost:8000"
) -> Dict[str, Any]:
    """
    Ingest a corpus file into the memory system.

    Args:
        corpus_file: Path to corpus JSON file
        api_url: Base URL of the API

    Returns:
        Statistics about ingestion
    """
    # Load corpus file
    print(f"Reading corpus file: {corpus_file}")
    with open(corpus_file, 'r', encoding='utf-8') as f:
        corpus_data = json.load(f)

    artifacts = corpus_data.get("artifacts", [])
    metadata = corpus_data.get("metadata", {})

    print(f"Found {len(artifacts)} artifacts to ingest")
    print(f"Source: {metadata.get('source', 'unknown')}")
    print()

    # Statistics
    stats = {
        "total": len(artifacts),
        "ingested": 0,
        "skipped": 0,
        "failed": 0,
        "errors": []
    }

    # Ingest each artifact
    async with httpx.AsyncClient(timeout=60.0) as client:
        for i, artifact_data in enumerate(artifacts, 1):
            source_id = artifact_data.get("source_id", f"artifact-{i}")

            try:
                # Parse timestamps if present
                event_timestamp = None
                updated_timestamp = None

                if artifact_data.get("event_timestamp"):
                    try:
                        event_timestamp = datetime.fromisoformat(
                            artifact_data["event_timestamp"].replace('Z', '+00:00')
                        )
                    except Exception:
                        pass

                if artifact_data.get("updated_timestamp"):
                    try:
                        updated_timestamp = datetime.fromisoformat(
                            artifact_data["updated_timestamp"].replace('Z', '+00:00')
                        )
                    except Exception:
                        pass

                # Prepare ingest request
                ingest_data = {
                    "content": artifact_data["content"],
                    "source_id": source_id,
                    "source_type": artifact_data.get("source_type", "corpus"),
                    "author": artifact_data.get("author"),
                    "event_timestamp": event_timestamp.isoformat() if event_timestamp else None,
                    "updated_timestamp": updated_timestamp.isoformat() if updated_timestamp else None
                }

                # Remove None values
                ingest_data = {k: v for k, v in ingest_data.items() if v is not None}

                # Send to API
                response = await client.post(
                    f"{api_url}/api/v1/ingest",
                    json=ingest_data
                )

                if response.status_code == 200:
                    stats["ingested"] += 1
                    print(f"[{i}/{stats['total']}] ✓ {source_id}")
                elif response.status_code == 200 and response.json().get("artifact_id"):
                    # Already exists (duplicate)
                    stats["skipped"] += 1
                    print(f"[{i}/{stats['total']}] ⊘ {source_id} (duplicate)")
                else:
                    stats["failed"] += 1
                    error = f"{source_id}: HTTP {response.status_code}"
                    stats["errors"].append(error)
                    print(f"[{i}/{stats['total']}] ✗ {source_id}: {response.status_code}")

            except Exception as e:
                stats["failed"] += 1
                error = f"{source_id}: {str(e)}"
                stats["errors"].append(error)
                print(f"[{i}/{stats['total']}] ✗ {source_id}: {e}")

    return stats


def main():
    """Main entry point."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Ingest corpus JSON file into Layer10 memory system"
    )
    parser.add_argument(
        "--file",
        default="data/corpus/kubernetes_corpus.json",
        help="Path to corpus JSON file"
    )
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="API base URL"
    )

    args = parser.parse_args()

    # Check if file exists
    if not Path(args.file).exists():
        print(f"Error: File not found: {args.file}")
        sys.exit(1)

    # Run ingestion
    print("=" * 70)
    print("LAYER10 CORPUS INGESTION")
    print("=" * 70)
    print(f"API URL: {args.api_url}")
    print(f"Started: {datetime.utcnow().isoformat()}")
    print()

    stats = asyncio.run(ingest_corpus_file(args.file, args.api_url))

    # Print summary
    print()
    print("=" * 70)
    print("INGESTION SUMMARY")
    print("=" * 70)
    print(f"Total artifacts:   {stats['total']}")
    print(f"Ingested:          {stats['ingested']}")
    print(f"Skipped (dup):     {stats['skipped']}")
    print(f"Failed:            {stats['failed']}")

    if stats["errors"]:
        print()
        print("Errors:")
        for error in stats["errors"][:10]:
            print(f"  - {error}")
        if len(stats["errors"]) > 10:
            print(f"  ... and {len(stats['errors']) - 10} more")

    print()
    print(f"Completed: {datetime.utcnow().isoformat()}")
    print("=" * 70)

    sys.exit(0 if stats["failed"] == 0 else 1)


if __name__ == "__main__":
    main()
