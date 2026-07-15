from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional
import keyring

SETTINGS_PATH = Path.home() / ".logwork.settings"

_SKIP_KEYS = {"jira_api_token"}  # never serialised to disk


@dataclass
class Settings:
    todo_file: Optional[str] = None
    mapping_mode: str = "key"
    show_all_entries: bool = False
    days_back: int = 30
    auto_write_description: str = "ask"
    jira_url: Optional[str] = None
    jira_email: Optional[str] = None
    key_mappings: dict[str, str] = field(default_factory=dict)
    tag_mappings: dict[str, str] = field(default_factory=dict)
    skip_keys: list[str] = field(default_factory=list)
    sort_mode: str = "date"
    date_format: str = "yyyy-mm-dd"
    new_file_root_keys: list[str] = field(default_factory=list)
    extra_todo_files: list[str] = field(default_factory=list)
    confirm_mode: str = "checkbox"    # "checkbox" | "logged_tag"
    time_format: str = "bracketed"    # "bracketed" | "at" | "plain"
    normalize_time_format: bool = False  # rewrite token to time_format on successful log


def load_settings(path: Path = None) -> Settings:
    if path is None:
        path = SETTINGS_PATH
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Settings()
    data.pop("jira_api_token", None)
    return Settings(
        todo_file=data.get("todo_file"),
        mapping_mode=data.get("mapping_mode", "key"),
        show_all_entries=data.get("show_all_entries", False),
        days_back=data.get("days_back", 30),
        auto_write_description=data.get("auto_write_description", "ask"),
        jira_url=data.get("jira_url"),
        jira_email=data.get("jira_email"),
        key_mappings=data.get("key_mappings", {}),
        tag_mappings=data.get("tag_mappings", {}),
        skip_keys=data.get("skip_keys", []),
        sort_mode=data.get("sort_mode", "date"),
        date_format=data.get("date_format", "yyyy-mm-dd"),
        new_file_root_keys=data.get("new_file_root_keys", []),
        extra_todo_files=data.get("extra_todo_files", []),
        confirm_mode=data.get("confirm_mode", "checkbox"),
        time_format=data.get("time_format", "bracketed"),
        normalize_time_format=data.get("normalize_time_format", False),
    )


def save_settings(s: Settings, path: Path = None) -> None:
    if path is None:
        path = SETTINGS_PATH
    data = {k: v for k, v in asdict(s).items() if k not in _SKIP_KEYS}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def get_jira_token(email: str) -> Optional[str]:
    return keyring.get_password("logwork", email)


def set_jira_token(email: str, token: str) -> None:
    keyring.set_password("logwork", email, token)
