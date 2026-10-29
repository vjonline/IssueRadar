import os
import re
import time
import requests
from datetime import datetime, timezone, timedelta

API = "https://api.github.com"

class GitHubAPI:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "IssueRadar/0.1",
        })
        token = os.getenv("GITHUB_TOKEN")
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"

    def get(self, url, params=None):
        # Respect GitHub's primary and secondary rate-limit guidance.
        for attempt in range(5):
            response = self.session.get(url, params=params, timeout=25)
            if response.status_code in (403, 429):
                remaining = response.headers.get("X-RateLimit-Remaining")
                reset = response.headers.get("X-RateLimit-Reset")
                retry_after = response.headers.get("Retry-After")
                if retry_after:
                    delay = int(retry_after) + 1
                elif remaining == "0" and reset:
                    delay = max(1, int(reset) - int(time.time()) + 1)
                else:
                    delay = min(60 * (2 ** attempt), 900)
                if attempt == 4:
                    response.raise_for_status()
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response
        raise RuntimeError("GitHub API retry limit exceeded")

    def list_all(self, url, params=None, max_pages=10):
        params = dict(params or {})
        params.setdefault("per_page", 100)
        results = []
        for page in range(1, max_pages + 1):
            params["page"] = page
            response = self.get(url, params=params)
            batch = response.json()
            if not isinstance(batch, list):
                return batch
            results.extend(batch)
            if len(batch) < params["per_page"]:
                break
        return results

    def open_issues(self, repo):
        # GitHub's issues endpoint also returns pull requests; exclude those.
        items = self.list_all(
            f"{API}/repos/{repo}/issues",
            {"state": "open", "sort": "created", "direction": "desc"},
            max_pages=3,
        )
        return [x for x in items if "pull_request" not in x]

    def open_pulls(self, repo):
        return self.list_all(
            f"{API}/repos/{repo}/pulls",
            {"state": "open", "sort": "created", "direction": "desc"},
            max_pages=3,
        )

    def comments(self, repo, issue_number):
        return self.list_all(
            f"{API}/repos/{repo}/issues/{issue_number}/comments",
            {"per_page": 100},
            max_pages=3,
        )
