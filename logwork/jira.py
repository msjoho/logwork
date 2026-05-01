from __future__ import annotations
import base64
import re
from typing import Optional
from urllib.parse import urlparse
import requests
from requests.exceptions import HTTPError, RequestException


class JiraAuthError(Exception):
    pass


class JiraAPIError(Exception):
    pass


def hours_to_jira_time(hours: float) -> str:
    total_minutes = round(hours * 60)
    h, m = divmod(total_minutes, 60)
    if h and m:
        return f"{h}h {m}m"
    elif h:
        return f"{h}h"
    return f"{m}m"


def _score_match(key_path: str, issue: dict) -> float:
    segments = {s.lower() for s in re.split(r"[.\s_-]", key_path) if s}
    haystack = (
        issue.get("summary", "") + " " + " ".join(issue.get("components", []))
    ).lower()
    if not segments:
        return 0.0
    return sum(1 for s in segments if s in haystack) / len(segments)


class JiraClient:
    def __init__(self, jira_url: str, jira_email: str, api_token: str):
        parsed = urlparse(jira_url)
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"
        credentials = base64.b64encode(
            f"{jira_email}:{api_token}".encode()
        ).decode()
        self.headers = {
            "Authorization": f"Basic {credentials}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    def _get(self, url: str) -> dict:
        try:
            r = requests.get(url, headers=self.headers, timeout=15)
            r.raise_for_status()
            return r.json()
        except HTTPError as e:
            if e.response is not None and e.response.status_code == 401:
                raise JiraAuthError("401 Unauthorized") from e
            raise JiraAPIError(str(e)) from e
        except RequestException as e:
            raise JiraAPIError(str(e)) from e

    def _post(self, url: str, body: dict) -> dict:
        try:
            r = requests.post(url, headers=self.headers, json=body, timeout=15)
            r.raise_for_status()
            return r.json()
        except HTTPError as e:
            if e.response is not None and e.response.status_code == 401:
                raise JiraAuthError("401 Unauthorized") from e
            raise JiraAPIError(str(e)) from e
        except RequestException as e:
            raise JiraAPIError(str(e)) from e

    def check_credentials(self) -> dict:
        data = self._get(f"{self.base_url}/rest/api/3/myself")
        return {
            "account_id": data.get("accountId"),
            "display_name": data.get("displayName"),
        }

    def search_assigned_issues(
        self, key_path: str = "", max_results: int = 50
    ) -> list[dict]:
        jql = "assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC"
        data = self._post(
            f"{self.base_url}/rest/api/3/search/jql",
            {
                "jql": jql,
                "maxResults": max_results,
                "fields": ["summary", "components", "status"],
            },
        )
        issues = []
        for item in data.get("issues", []):
            fields = item.get("fields", {})
            issue = {
                "key": item["key"],
                "summary": fields.get("summary", ""),
                "components": [c["name"] for c in fields.get("components", [])],
                "status": fields.get("status", {}).get("name", ""),
                "score": 0.0,
            }
            issue["score"] = _score_match(key_path, issue)
            issues.append(issue)
        issues.sort(key=lambda i: i["score"], reverse=True)
        return issues

    def log_work(
        self,
        issue_key: str,
        hours: float,
        work_date: str,
        comment: str,
    ) -> dict:
        url = f"{self.base_url}/rest/api/3/issue/{issue_key}/worklog"
        body = {
            "timeSpent": hours_to_jira_time(hours),
            "started": f"{work_date}T08:00:00.000+0000",
            "comment": {
                "type": "doc",
                "version": 1,
                "content": [
                    {
                        "type": "paragraph",
                        "content": [{"type": "text", "text": comment}],
                    }
                ],
            },
        }
        data = self._post(url, body)
        return {
            "worklog_id": data.get("id"),
            "issue": issue_key,
            "hours": hours,
        }
