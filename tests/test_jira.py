import pytest
from unittest.mock import patch, MagicMock
from logwork.jira import JiraClient, JiraAuthError, JiraAPIError, hours_to_jira_time

def make_client():
    return JiraClient(
        jira_url="https://example.atlassian.net",
        jira_email="user@example.com",
        api_token="secret",
    )

def test_check_credentials_success(mocker):
    mock_get = mocker.patch("logwork.jira.requests.get")
    mock_get.return_value.status_code = 200
    mock_get.return_value.raise_for_status = MagicMock()
    mock_get.return_value.json.return_value = {"accountId": "abc", "displayName": "Test User"}
    client = make_client()
    result = client.check_credentials()
    assert result["display_name"] == "Test User"
    assert result["account_id"] == "abc"

def test_check_credentials_401(mocker):
    from requests.exceptions import HTTPError
    mock_get = mocker.patch("logwork.jira.requests.get")
    resp = MagicMock()
    resp.status_code = 401
    mock_get.return_value.raise_for_status.side_effect = HTTPError(response=resp)
    client = make_client()
    with pytest.raises(JiraAuthError):
        client.check_credentials()

def test_search_issues_returns_sorted_by_score(mocker):
    mock_post = mocker.patch("logwork.jira.requests.post")
    mock_post.return_value.raise_for_status = MagicMock()
    mock_post.return_value.json.return_value = {
        "issues": [
            {"key": "IIAT-200", "fields": {"summary": "Review PR feedback", "components": [], "status": {"name": "To Do"}}},
            {"key": "IIAT-100", "fields": {"summary": "Deploy Staging environment", "components": [], "status": {"name": "In Progress"}}},
        ],
        "total": 2,
    }
    client = make_client()
    issues = client.search_assigned_issues(key_path="Deploy")
    # "Deploy" matches "Deploy Staging" better — should be first
    assert issues[0]["key"] == "IIAT-100"
    assert issues[0]["score"] >= issues[1]["score"]

def test_log_work_success(mocker):
    mock_post = mocker.patch("logwork.jira.requests.post")
    mock_post.return_value.raise_for_status = MagicMock()
    mock_post.return_value.json.return_value = {"id": "12345"}
    client = make_client()
    result = client.log_work(
        issue_key="IIAT-100",
        hours=2.5,
        work_date="2026-04-03",
        comment="deploy stuff",
    )
    assert result["worklog_id"] == "12345"
    assert result["issue"] == "IIAT-100"
    assert result["hours"] == 2.5

def test_log_work_api_error(mocker):
    from requests.exceptions import HTTPError
    mock_post = mocker.patch("logwork.jira.requests.post")
    resp = MagicMock()
    resp.status_code = 404
    mock_post.return_value.raise_for_status.side_effect = HTTPError(response=resp)
    client = make_client()
    with pytest.raises(JiraAPIError):
        client.log_work("IIAT-999", 1.0, "2026-04-03", "test")

def test_hours_to_jira_time_whole_hours():
    assert hours_to_jira_time(2.0) == "2h"

def test_hours_to_jira_time_minutes_only():
    assert hours_to_jira_time(0.5) == "30m"

def test_hours_to_jira_time_hours_and_minutes():
    assert hours_to_jira_time(2.5) == "2h 30m"

def test_hours_to_jira_time_fractional():
    assert hours_to_jira_time(1.25) == "1h 15m"
