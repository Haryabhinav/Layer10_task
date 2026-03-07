#!/usr/bin/env python3
"""
Generate example retrieved context packs for various questions.
This demonstrates the retrieval capabilities of the Layer10 memory system.
"""
import asyncio
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.core.database import get_db
from backend.retrieval.engine import RetrievalEngine


# Example questions to demonstrate retrieval
EXAMPLE_QUESTIONS = [
    {
        "question": "What issues are related to CSR (Certificate Signing Request) creation?",
        "description": "Finds entities and claims related to CSR creation problems"
    },
    {
        "question": "What are the known problems with klog and vmodule?",
        "description": "Retrieves information about klog verbosity control issues"
    },
    {
        "question": "What test failures have been reported in Kubernetes integration tests?",
        "description": "Finds information about flaky or failing tests"
    },
    {
        "question": "What is KEP-3926 about?",
        "description": "Retrieves details about the Kubernetes Enhancement Proposal 3926"
    },
    {
        "question": "What issues are related to kubeadm?",
        "description": "Finds kubeadm-related problems and discussions"
    },
    {
        "question": "What DRA (Dynamic Resource Allocation) issues exist?",
        "description": "Retrieves information about DRA-related problems"
    }
]


async def generate_context_packs(output_file: str = "outputs/example_context_packs.json"):
    """Generate context packs for example questions."""
    print("=" * 70)
    print("LAYER10 CONTEXT PACK GENERATION")
    print("=" * 70)
    print(f"Started: {datetime.utcnow().isoformat()}")
    print()

    output_data = {
        "generation_metadata": {
            "generated_at": datetime.utcnow().isoformat(),
            "version": "1.0.0",
            "format": "layer10_context_packs_v1"
        },
        "context_packs": []
    }

    async for db in get_db():
        engine = RetrievalEngine(db)

        for i, example in enumerate(EXAMPLE_QUESTIONS, 1):
            question = example["question"]
            print(f"[{i}/{len(EXAMPLE_QUESTIONS)}] Query: {question}")

            # Perform the query
            result = await engine.query(question)

            # Format the context pack
            context_pack = {
                "question": question,
                "description": example["description"],
                "result_summary": {
                    "entities_found": len(result.get("entities", [])),
                    "claims_found": len(result.get("claims", [])),
                    "evidence_count": len(result.get("evidence", [])),
                    "conflicts_detected": len(result.get("conflicts", [])),
                    "ambiguous_groups": len(result.get("ambiguous_groups", [])),
                    "sources_count": len(result.get("provenance", []))
                },
                "entities": result.get("entities", [])[:5],  # Limit to 5 for readability
                "claims": result.get("claims", [])[:10],  # Limit to 10 for readability
                "evidence": result.get("evidence", [])[:15],  # Limit to 15 for readability
                "conflicts": result.get("conflicts", []),
                "ambiguous_groups": result.get("ambiguous_groups", []),
                "provenance": result.get("provenance", [])
            }

            output_data["context_packs"].append(context_pack)

            # Print summary
            print(f"  Entities:   {context_pack['result_summary']['entities_found']}")
            print(f"  Claims:     {context_pack['result_summary']['claims_found']}")
            print(f"  Evidence:   {context_pack['result_summary']['evidence_count']}")
            print(f"  Conflicts:  {context_pack['result_summary']['conflicts_detected']}")
            print()

        break  # Only need one DB session

    # Write to file
    print(f"Writing to {output_file}...")
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print()
    print("=" * 70)
    print("GENERATION SUMMARY")
    print("=" * 70)
    print(f"Context packs generated: {len(output_data['context_packs'])}")
    print()
    print("Questions processed:")
    for pack in output_data["context_packs"]:
        print(f"  - {pack['question']}")
        print(f"    Entities: {pack['result_summary']['entities_found']}, "
              f"Claims: {pack['result_summary']['claims_found']}, "
              f"Evidence: {pack['result_summary']['evidence_count']}")
    print()
    print(f"Completed: {datetime.utcnow().isoformat()}")
    print("=" * 70)

    return output_data


async def generate_historical_context_packs(output_file: str = "outputs/historical_context_packs.json"):
    """Generate context packs demonstrating historical queries."""
    print("=" * 70)
    print("LAYER10 HISTORICAL CONTEXT PACK GENERATION")
    print("=" * 70)
    print(f"Started: {datetime.utcnow().isoformat()}")
    print()

    output_data = {
        "generation_metadata": {
            "generated_at": datetime.utcnow().isoformat(),
            "version": "1.0.0",
            "format": "layer10_historical_context_packs_v1",
            "note": "Demonstrates bitemporal queries - what we knew at a specific point in time"
        },
        "historical_queries": []
    }

    async for db in get_db():
        engine = RetrievalEngine(db)

        # Example historical query - what did we know about CSR issues in February 2025?
        historical_examples = [
            {
                "question": "CSR certificate template",
                "as_of": "2025-02-26T00:00:00Z",
                "description": "What we knew about CSR certificate template issues on Feb 26, 2025"
            },
            {
                "question": "klog vmodule",
                "as_of": "2025-11-10T00:00:00Z",
                "description": "What we knew about klog vmodule issues on Nov 10, 2025"
            }
        ]

        for i, example in enumerate(historical_examples, 1):
            question = example["question"]
            as_of = datetime.fromisoformat(example["as_of"])
            print(f"[{i}/{len(historical_examples)}] Historical Query: {question}")
            print(f"  As of: {as_of.isoformat()}")

            # Perform the historical query
            result = await engine.query_historical(question, as_of)

            # Format the context pack
            context_pack = {
                "question": question,
                "queried_as_of": example["as_of"],
                "description": example["description"],
                "result_summary": {
                    "entities_found": len(result.get("entities", [])),
                    "claims_found": len(result.get("claims", [])),
                    "evidence_count": len(result.get("evidence", [])),
                    "sources_count": len(result.get("provenance", []))
                },
                "entities": result.get("entities", []),
                "claims": result.get("claims", []),
                "evidence": result.get("evidence", []),
                "provenance": result.get("provenance", [])
            }

            output_data["historical_queries"].append(context_pack)

            print(f"  Entities: {context_pack['result_summary']['entities_found']}")
            print(f"  Claims: {context_pack['result_summary']['claims_found']}")
            print(f"  Evidence: {context_pack['result_summary']['evidence_count']}")
            print()

        break

    # Write to file
    print(f"Writing to {output_file}...")
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    print()
    print("=" * 70)
    print("HISTORICAL GENERATION SUMMARY")
    print("=" * 70)
    print(f"Historical context packs: {len(output_data['historical_queries'])}")
    print()
    print(f"Completed: {datetime.utcnow().isoformat()}")
    print("=" * 70)

    return output_data


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate example context packs")
    parser.add_argument(
        "--output",
        "-o",
        default="outputs/example_context_packs.json",
        help="Output file path"
    )
    parser.add_argument(
        "--historical",
        action="store_true",
        help="Generate historical context packs instead"
    )

    args = parser.parse_args()

    if args.historical:
        asyncio.run(generate_historical_context_packs(args.output))
    else:
        asyncio.run(generate_context_packs(args.output))
