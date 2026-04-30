import pytest
from pathlib import Path
from unittest.mock import patch
from logwork.app import LogworkApp
from logwork.__main__ import CliArgs, parse_args

DEFAULT_ARGS = CliArgs(date=None, days=None, depth=None, show_all=False, file=None)


def test_parse_args_defaults():
    args = parse_args([])
    assert args.date is None
    assert args.days is None
    assert args.depth is None
    assert args.show_all is False
    assert args.file is None


def test_parse_args_date():
    args = parse_args(["2026-04-01"])
    assert args.date == "2026-04-01"


def test_parse_args_flags():
    args = parse_args(["--days", "7", "--depth", "2", "--all", "--file", "my.todo"])
    assert args.days == 7
    assert args.depth == 2
    assert args.show_all is True
    assert args.file == "my.todo"


def test_app_loads_settings_on_init(tmp_path):
    settings_path = tmp_path / ".logwork.settings"
    with patch("logwork.settings.SETTINGS_PATH", settings_path):
        app = LogworkApp(cli_args=DEFAULT_ARGS)
        assert app.settings.todo_file is None


def test_app_todo_file_none_when_no_settings(tmp_path):
    settings_path = tmp_path / ".logwork.settings"
    with patch("logwork.settings.SETTINGS_PATH", settings_path):
        app = LogworkApp(cli_args=DEFAULT_ARGS)
        # No settings file → todo_file is None → file_select would be shown
        assert app.settings.todo_file is None
