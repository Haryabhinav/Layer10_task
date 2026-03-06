#!/usr/bin/env python3
"""
Convert GitHub issues JSON to Layer10 corpus format.

This script reads the kubernetes_issues.json file and converts it
to the artifact format expected by the ingest_corpus.py script.
"""
import json
import sys
from pathlib import Path
from typing import List, Dict, Any


def convert_github_issues_to_corpus(input_file: str, output_file: str) -> None:
    """
    Convert GitHub issues JSON to corpus artifacts format.

    Args:
        input_file: Path to kubernetes_issues.json
        output_file: Path to output corpus file
    """
    # Load GitHub issues data
    print(f"Reading {input_file}...")
    with open(input_file, 'r', encoding='utf-8') as f:
        github_data = json.load(f)

    issues = github_data.get("issues", [])
    metadata = github_data.get("metadata", {})

    print(f"Converting {len(issues)} issues to artifact format...")

    artifacts = []
    for issue in issues:
        # Create content from issue title and body
        content_parts = [
            f"Issue #{issue['number']}: {issue['title']}",
            f"State: {issue['state']}",
            f"Author: {issue['author']}",
            f"Created: {issue['created_at']}",
        ]

        if issue.get('body'):
            content_parts.append(f"\nDescription:\n{issue['body']}")

        # Add comments
        if issue.get('comments'):
            content_parts.append(f"\n\nComments ({len(issue['comments'])}):")
            for comment in issue['comments']:
                content_parts.append(
                    f"\n- {comment['author']} ({comment['created_at']}):\n{comment['body']}"
                )

        # Add labels if present
        if issue.get('labels'):
            content_parts.append(f"\n\nLabels: {', '.join(issue['labels'])}")

        # Create artifact with author and timestamps
        artifact = {
            "source_id": f"kubernetes-issue-{issue['number']}",
            "source_type": "github_issue",
            "content": "\n".join(content_parts),
            "author": issue.get('author', ''),
            "event_timestamp": issue.get('created_at', ''),
            "updated_timestamp": issue.get('updated_at', issue.get('created_at', ''))
        }
        artifacts.append(artifact)

    # Create corpus output
    corpus_data = {
        "metadata": {
            "source": metadata.get("source", "github.com/kubernetes/kubernetes"),
            "converted_at": metadata.get("fetched_at", ""),
            "total_artifacts": len(artifacts),
            "total_issues": len(issues),
            "total_comments": metadata.get("total_comments", 0)
        },
        "artifacts": artifacts
    }

    # Write output
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(corpus_data, f, indent=2, ensure_ascii=False)

    print(f"\nConversion complete!")
    print(f"  Input:  {len(issues)} issues")
    print(f"  Output: {len(artifacts)} artifacts")
    print(f"  Saved to: {output_path}")


def main():
    """Main entry point."""
    input_file = "data/corpus/kubernetes_issues.json"
    output_file = "data/corpus/kubernetes_corpus.json"

    # Check if input file exists
    if not Path(input_file).exists():
        print(f"Error: Input file not found: {input_file}")
        sys.exit(1)

    # Convert
    convert_github_issues_to_corpus(input_file, output_file)
    print(f"\nYou can now ingest with: python scripts/ingest_corpus.py --file {output_file}")


if __name__ == "__main__":
    main()
