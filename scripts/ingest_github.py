#!/usr/bin/env python3
"""
GitHub Issues Ingestion Script for Layer10 Take-Home Project

Fetches closed issues with comments from a GitHub repository and saves them locally.
This provides a real public corpus for the memory system.

Usage:
    export GITHUB_TOKEN=your_token_here
    python scripts/ingest_github.py

Requirements:
    - requests: pip install requests
"""
import os
import sys
import time
import json
from datetime import datetime
from typing import List, Dict, Any, Optional
from pathlib import Path

import requests

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()


# Configuration
REPO_OWNER = "kubernetes"
REPO_NAME = "kubernetes"
ISSUE_STATE = "closed"
# Changed to 10 for quick testing - was 100
ISSUE_LIMIT = 10
OUTPUT_FILE = "data/corpus/kubernetes_issues.json"
REQUEST_TIMEOUT = 30


class GitHubAPIError(Exception):
    """Base exception for GitHub API errors."""
    pass


class RateLimitError(GitHubAPIError):
    """Raised when rate limit is hit."""
    pass


class GitHubIssuesFetcher:
    """
    Fetches issues and comments from GitHub API with robust error handling.

    Features:
    - Pagination via Link header
    - Rate limit handling with automatic retry
    - Progress monitoring
    - Token-based authentication
    """

    def __init__(self, token: Optional[str] = None, owner: str = REPO_OWNER, repo: str = REPO_NAME):
        """
        Initialize the GitHub API fetcher.

        Args:
            token: GitHub personal access token (reads from GITHUB_TOKEN env var if None)
            owner: Repository owner
            repo: Repository name
        """
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.owner = owner
        self.repo = repo
        self.base_url = f"https://api.github.com/repos/{owner}/{repo}"

        # Setup session with authentication
        self.session = requests.Session()
        if self.token:
            self.session.headers.update({
                "Authorization": f"token {self.token}",
                "Accept": "application/vnd.github.v3+json"
            })

        # Statistics
        self.issues_fetched = 0
        self.comments_fetched = 0
        self.api_calls = 0
        self.rate_limit_hits = 0

    def _make_request(self, url: str, params: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Make a GET request to GitHub API with rate limit handling.

        Args:
            url: The API endpoint URL
            params: Query parameters

        Returns:
            JSON response as a dictionary

        Raises:
            RateLimitError: When rate limit is hit
            GitHubAPIError: For other API errors
        """
        self.api_calls += 1

        try:
            response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)

            # Handle rate limiting
            if response.status_code in (403, 429):
                reset_timestamp = int(response.headers.get("X-RateLimit-Reset", time.time() + 60))
                wait_time = max(reset_timestamp - time.time(), 1)

                self.rate_limit_hits += 1
                print(f"\n[WAIT] Rate limit hit. Waiting {wait_time:.0f} seconds until reset...")

                time.sleep(wait_time)

                # Retry the request after waiting
                response = self.session.get(url, params=params, timeout=REQUEST_TIMEOUT)

            response.raise_for_status()
            return response.json()

        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 403:
                raise RateLimitError(f"Rate limit exceeded: {e}")
            raise GitHubAPIError(f"HTTP error {e.response.status_code}: {e}")

        except requests.exceptions.RequestException as e:
            raise GitHubAPIError(f"Request failed: {e}")

    def _get_rate_limit_status(self) -> Dict[str, int]:
        """
        Get current rate limit status.

        Returns:
            Dictionary with remaining requests and reset time
        """
        try:
            response = self.session.get("https://api.github.com/rate_limit", timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            data = response.json()

            core = data.get("resources", {}).get("core", {})
            return {
                "remaining": core.get("remaining", 0),
                "limit": core.get("limit", 5000),
                "reset": core.get("reset", 0)
            }
        except Exception:
            return {"remaining": 0, "limit": 5000, "reset": 0}

    def _print_rate_limit(self):
        """Print current rate limit status."""
        status = self._get_rate_limit_status()
        remaining = status["remaining"]
        reset_time = datetime.fromtimestamp(status["reset"])

        print(f"   [STAT] Rate limit: {remaining}/{status['limit']} remaining | Resets at {reset_time.strftime('%H:%M:%S')}")

    def fetch_paginated(self, url: str, params: Optional[Dict] = None) -> List[Dict[str, Any]]:
        """
        Fetch all pages from a paginated GitHub API endpoint.

        Args:
            url: The API endpoint URL
            params: Query parameters for the first request

        Returns:
            List of all items across all pages
        """
        items = []
        page = 1

        while url:
            if params:
                params = {**params, "page": page}
            else:
                params = {"page": page}

            print(f"   [PAGE] Fetching page {page}...")
            data = self._make_request(url, params)

            # Handle both list responses and wrapped responses
            if isinstance(data, list):
                items.extend(data)
                if len(data) == 0:
                    break
            else:
                # Some endpoints wrap the array
                if "items" in data:
                    items.extend(data["items"])
                    if len(data["items"]) == 0:
                        break
                else:
                    items.append(data)

            # Check for Link header pagination
            # Note: The session doesn't expose headers easily, so we'll track via count
            if len(items) >= ISSUE_LIMIT:
                print(f"   [OK] Reached limit of {ISSUE_LIMIT} issues")
                items = items[:ISSUE_LIMIT]
                break

            page += 1

        return items

    def fetch_issues(self, state: str = ISSUE_STATE, limit: int = ISSUE_LIMIT) -> List[Dict[str, Any]]:
        """
        Fetch issues from the repository.

        Args:
            state: Issue state ('open', 'closed', 'all')
            limit: Maximum number of issues to fetch

        Returns:
            List of issue objects
        """
        print(f"\n[SEARCH] Fetching {state} issues from {self.owner}/{self.repo}...")
        print(f"   Target: {limit} issues")

        url = f"{self.base_url}/issues"
        params = {
            "state": state,
            "sort": "updated",
            "direction": "desc",
            "per_page": min(100, limit)  # Max per_page is 100
        }

        issues = self._fetch_paginated_with_limit(url, params, limit)

        print(f"   [OK] Fetched {len(issues)} issues")

        return issues

    def _fetch_paginated_with_limit(self, url: str, params: Dict, limit: int) -> List[Dict[str, Any]]:
        """
        Fetch paginated results with a hard limit.

        Args:
            url: API endpoint URL
            params: Query parameters
            limit: Maximum items to fetch

        Returns:
            List of items up to the limit
        """
        items = []
        page = 1
        per_page = min(100, limit)

        print(f"   [STAT] Rate limit before fetching:")
        self._print_rate_limit()

        while len(items) < limit:
            current_params = {**params, "page": page, "per_page": per_page}
            print(f"   [PAGE] Fetching page {page}...")

            data = self._make_request(url, current_params)

            if not isinstance(data, list) or len(data) == 0:
                break

            items.extend(data)
            print(f"      -> Got {len(data)} issues (total: {len(items)})")

            # Check if we got fewer items than requested (last page)
            if len(data) < per_page:
                break

            page += 1

            # Print rate limit after each page
            if page % 2 == 0:
                self._print_rate_limit()

        return items[:limit]

    def fetch_comments(self, issue_number: int) -> List[Dict[str, Any]]:
        """
        Fetch all comments for an issue.

        Args:
            issue_number: The issue number

        Returns:
            List of comment objects
        """
        url = f"{self.base_url}/issues/{issue_number}/comments"

        try:
            comments = self._fetch_paginated_with_limit(url, {}, 1000)
            self.comments_fetched += len(comments)
            return comments
        except GitHubAPIError as e:
            print(f"   [WARNING]  Warning: Failed to fetch comments for issue #{issue_number}: {e}")
            return []

    def enrich_issue(self, issue: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich an issue with its comments and additional metadata.

        Args:
            issue: Raw issue object from API

        Returns:
            Enriched issue with comments and metadata
        """
        issue_number = issue["number"]
        print(f"\n   [COMMENT] Processing issue #{issue_number}: {issue['title'][:60]}...")

        # Fetch comments
        comments = self.fetch_comments(issue_number)

        # Build enriched issue object
        enriched = {
            "id": str(issue["id"]),
            "number": issue["number"],
            "title": issue["title"],
            "state": issue["state"],
            "created_at": issue["created_at"],
            "updated_at": issue["updated_at"],
            "closed_at": issue.get("closed_at"),
            "author": issue["user"]["login"],
            "body": issue.get("body", ""),
            "comments": [
                {
                    "id": str(comment["id"]),
                    "author": comment["user"]["login"],
                    "created_at": comment["created_at"],
                    "updated_at": comment["updated_at"],
                    "body": comment["body"]
                }
                for comment in comments
            ],
            "comments_count": len(comments),
            "labels": [label["name"] for label in issue.get("labels", [])],
            "assignees": [a["login"] for a in issue.get("assignees", [])],
            "url": issue["html_url"]
        }

        self.issues_fetched += 1

        return enriched

    def fetch_and_enrich_issues(self, limit: int = ISSUE_LIMIT) -> List[Dict[str, Any]]:
        """
        Fetch issues and enrich them with comments.

        Args:
            limit: Maximum number of issues to fetch

        Returns:
            List of enriched issue objects
        """
        print(f"\n{'='*70}")
        print(f"[START] Starting GitHub Issues Ingestion")
        print(f"{'='*70}")
        print(f"Repository: {self.owner}/{self.repo}")
        print(f"Issues to fetch: {limit}")
        print(f"Output file: {OUTPUT_FILE}")
        print(f"{'='*70}")

        # Check authentication
        if not self.token:
            print("\n[WARNING]  Warning: No GITHUB_TOKEN found. Using unauthenticated requests.")
            print("   Rate limit: 60 requests/hour")
            print("   For higher limits, set GITHUB_TOKEN environment variable:")
            print("   export GITHUB_TOKEN=your_token_here\n")

        # Fetch issues
        issues = self.fetch_issues(state=ISSUE_STATE, limit=limit)

        print(f"\n[DOWNLOAD] Downloaded {len(issues)} issue metadata objects")
        print(f"[COMMENT] Now fetching comments for each issue...\n")

        # Enrich with comments
        enriched_issues = []
        for i, issue in enumerate(issues, 1):
            print(f"[{i}/{len(issues)}]", end="")
            enriched = self.enrich_issue(issue)
            enriched_issues.append(enriched)

        return enriched_issues

    def save_to_file(self, issues: List[Dict[str, Any]], output_path: str = OUTPUT_FILE):
        """
        Save issues to a JSON file.

        Args:
            issues: List of enriched issue objects
            output_path: Path to output file
        """
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        # Create output object with metadata
        output_data = {
            "metadata": {
                "source": f"github.com/{self.owner}/{self.repo}",
                "fetched_at": datetime.utcnow().isoformat(),
                "total_issues": len(issues),
                "total_comments": sum(issue["comments_count"] for issue in issues),
                "issue_state": ISSUE_STATE
            },
            "issues": issues
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(output_data, f, indent=2, ensure_ascii=False)

        print(f"\n{'='*70}")
        print(f"[OK] Successfully saved {len(issues)} issues to {output_path}")
        print(f"{'='*70}")

    def print_summary(self):
        """Print ingestion summary statistics."""
        print(f"\n[STAT] Ingestion Summary:")
        print(f"   Issues fetched: {self.issues_fetched}")
        print(f"   Comments fetched: {self.comments_fetched}")
        print(f"   Total API calls: {self.api_calls}")
        print(f"   Rate limit hits: {self.rate_limit_hits}")
        print(f"   Data ready for Layer10 memory system!")
        print(f"{'='*70}\n")


def main():
    """Main entry point."""
    # Check for GitHub token
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        print("WARNING: No GITHUB_TOKEN found in environment.")
        print("   To get a token: https://github.com/settings/tokens")
        print("   Set it with: set GITHUB_TOKEN=your_token_here (Windows)")
        print("             or: export GITHUB_TOKEN=your_token_here (Linux/Mac)\n")

        response = input("Continue without authentication? (y/N): ").strip().lower()
        if response != 'y':
            print("Exiting. Please set GITHUB_TOKEN and try again.")
            sys.exit(1)

    # Create fetcher and run ingestion
    fetcher = GitHubIssuesFetcher(token=token)

    try:
        # Fetch and enrich issues
        issues = fetcher.fetch_and_enrich_issues(limit=ISSUE_LIMIT)

        # Save to file
        fetcher.save_to_file(issues, OUTPUT_FILE)

        # Print summary
        fetcher.print_summary()

    except KeyboardInterrupt:
        print("\n\n[WARNING]  Ingestion interrupted by user")
        sys.exit(1)

    except RateLimitError as e:
        print(f"\n[ERROR] Rate limit error: {e}")
        print("   Please wait for the rate limit to reset and try again.")
        sys.exit(1)

    except GitHubAPIError as e:
        print(f"\n[ERROR] GitHub API error: {e}")
        sys.exit(1)

    except Exception as e:
        print(f"\n[ERROR] Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
