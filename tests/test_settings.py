import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from logwork.settings import Settings, load_settings, save_settings, get_jira_token, set_jira_token

def test_load_settings_missing_file(tmp_path):
    path = tmp_path / ".logwork.settings"
    with patch("logwork.settings.SETTINGS_PATH", path):
        s = load_settings()
    assert s.mapping_mode == "key"
    assert s.days_back == 30
    assert s.show_all_entries is False
    assert s.auto_write_description == "ask"
    assert s.todo_file is None

def test_save_and_load_round_trip(tmp_path):
    path = tmp_path / ".logwork.settings"
    s = Settings(
        todo_file="/path/to/file.todo",
        mapping_mode="tag",
        days_back=14,
        show_all_entries=True,
        auto_write_description="always",
        jira_url="https://example.atlassian.net",
        jira_email="user@example.com",
        key_mappings={"AMAP": "IIAT-100"},
        tag_mappings={"keyvault": "IIAT-200"},
    )
    with patch("logwork.settings.SETTINGS_PATH", path):
        save_settings(s)
        loaded = load_settings()
    assert loaded.todo_file == "/path/to/file.todo"
    assert loaded.mapping_mode == "tag"
    assert loaded.days_back == 14
    assert loaded.show_all_entries is True
    assert loaded.auto_write_description == "always"
    assert loaded.jira_url == "https://example.atlassian.net"
    assert loaded.jira_email == "user@example.com"
    assert loaded.key_mappings == {"AMAP": "IIAT-100"}
    assert loaded.tag_mappings == {"keyvault": "IIAT-200"}

def test_api_token_not_in_settings_file(tmp_path):
    path = tmp_path / ".logwork.settings"
    s = Settings(jira_email="user@example.com")
    with patch("logwork.settings.SETTINGS_PATH", path):
        save_settings(s)
        raw = json.loads(path.read_text())
    assert "jira_api_token" not in raw

def test_get_jira_token(mocker):
    mock_keyring = mocker.patch("logwork.settings.keyring")
    mock_keyring.get_password.return_value = "secret-token"
    token = get_jira_token("user@example.com")
    mock_keyring.get_password.assert_called_once_with("logwork", "user@example.com")
    assert token == "secret-token"

def test_set_jira_token(mocker):
    mock_keyring = mocker.patch("logwork.settings.keyring")
    set_jira_token("user@example.com", "my-token")
    mock_keyring.set_password.assert_called_once_with("logwork", "user@example.com", "my-token")

def test_sort_mode_defaults_to_date():
    s = Settings()
    assert s.sort_mode == "date"

def test_sort_mode_round_trips(tmp_path):
    s = Settings(sort_mode="issue")
    path = tmp_path / "settings.json"
    save_settings(s, path)
    loaded = load_settings(path)
    assert loaded.sort_mode == "issue"


def test_new_file_root_keys_defaults_to_empty():
    s = Settings()
    assert s.new_file_root_keys == []


def test_new_file_root_keys_round_trips(tmp_path):
    s = Settings(new_file_root_keys=["Ax", "Ye"])
    path = tmp_path / "settings.json"
    save_settings(s, path)
    loaded = load_settings(path)
    assert loaded.new_file_root_keys == ["Ax", "Ye"]


def test_new_file_root_keys_missing_in_file_loads_as_empty(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"todo_file": "x.todo"}', encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.new_file_root_keys == []


def test_confirm_mode_and_time_format_defaults():
    s = Settings()
    assert s.confirm_mode == "checkbox"
    assert s.time_format == "bracketed"


def test_confirm_mode_and_time_format_round_trip(tmp_path):
    s = Settings(confirm_mode="logged_tag", time_format="at")
    path = tmp_path / "settings.json"
    save_settings(s, path)
    loaded = load_settings(path)
    assert loaded.confirm_mode == "logged_tag"
    assert loaded.time_format == "at"


def test_confirm_mode_missing_in_file_loads_default(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"todo_file": "x.todo"}', encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.confirm_mode == "checkbox"
    assert loaded.time_format == "bracketed"


def test_normalize_time_format_defaults_false():
    s = Settings()
    assert s.normalize_time_format is False


def test_normalize_time_format_round_trips(tmp_path):
    s = Settings(normalize_time_format=True)
    path = tmp_path / "settings.json"
    save_settings(s, path)
    loaded = load_settings(path)
    assert loaded.normalize_time_format is True


def test_normalize_time_format_missing_in_file_loads_false(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"todo_file": "x.todo"}', encoding="utf-8")
    loaded = load_settings(path)
    assert loaded.normalize_time_format is False
