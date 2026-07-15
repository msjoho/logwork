from logwork.parser import WorkEntry
from logwork.settings import Settings
from logwork.screens.edit import _apply_edit


def _entry(hours=2.0, hours_str="[2h]", desc="fix vault", needs_hours=False,
           hours_min=None, hours_max=None):
    return WorkEntry(
        line_number=1, date="2026-07-08", key_path="Ops", tag="",
        hours=hours, hours_str=hours_str, description=desc, comment=desc,
        mapped_issue="IIAT-9", needs_mapping=False,
        hours_min=hours_min, hours_max=hours_max, needs_hours=needs_hours,
    )


def _settings(tmp_path, time_format="bracketed"):
    f = tmp_path / "e.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    return Settings(todo_file=str(f), time_format=time_format), f


def test_apply_edit_writes_bracketed(tmp_path):
    settings, f = _settings(tmp_path)
    updated = _apply_edit(_entry(), settings, "2.5h", "fix vault")
    assert updated.hours == 2.5
    assert updated.hours_str == "[2.5h]"
    assert f.read_text(encoding="utf-8") == "    ☐ fix vault [2.5h]\n"


def test_apply_edit_writes_at_format(tmp_path):
    settings, f = _settings(tmp_path, time_format="at")
    updated = _apply_edit(_entry(), settings, "2.5h", "fix vault")
    assert updated.hours_str == "@2.5h"
    assert f.read_text(encoding="utf-8") == "    ☐ fix vault @2.5h\n"


def test_apply_edit_plain_moves_token_to_start(tmp_path):
    settings, f = _settings(tmp_path, time_format="plain")
    updated = _apply_edit(_entry(), settings, "2.5h", "fix vault")
    assert updated.hours_str == "2.5h"
    assert f.read_text(encoding="utf-8") == "    ☐ 2.5h fix vault\n"


def test_apply_edit_range_input_stays_unresolved(tmp_path):
    settings, f = _settings(tmp_path)
    updated = _apply_edit(_entry(), settings, "1-2h", "fix vault")
    assert updated.needs_hours is True
    assert updated.hours is None
    assert (updated.hours_min, updated.hours_max) == (1.0, 2.0)
    assert f.read_text(encoding="utf-8") == "    ☐ fix vault [1-2h]\n"


def test_apply_edit_resolves_range(tmp_path):
    settings, f = _settings(tmp_path)
    f.write_text("    ☐ fix vault [1-2h]\n", encoding="utf-8")
    entry = _entry(hours=None, hours_str="[1-2h]", needs_hours=True,
                   hours_min=1.0, hours_max=2.0)
    updated = _apply_edit(entry, settings, "1.5h", "fix vault")
    assert updated.needs_hours is False
    assert updated.hours == 1.5
    assert f.read_text(encoding="utf-8") == "    ☐ fix vault [1.5h]\n"


def test_apply_edit_invalid_hours_returns_none(tmp_path):
    settings, _ = _settings(tmp_path)
    assert _apply_edit(_entry(), settings, "banana", "fix vault") is None


def test_apply_edit_todo_file_override_wins(tmp_path):
    settings, main_file = _settings(tmp_path)
    override = tmp_path / "override.todo"
    override.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    _apply_edit(_entry(), settings, "3h", "fix vault", todo_file=str(override))
    assert "[3h]" in override.read_text(encoding="utf-8")
    assert "[2h]" in main_file.read_text(encoding="utf-8")  # untouched


def test_edit_overlay_prompts_plain_hours(mocker, tmp_path):
    from rich.console import Console
    from logwork.screens import edit as edit_mod
    prompt = mocker.patch.object(edit_mod, "_prompt_field", return_value=None)
    settings, _ = _settings(tmp_path)
    edit_mod.run_edit_overlay(_entry(), settings, [], Console())
    assert prompt.call_args.kwargs["current_hours"] == "2h"


def test_hours_only_overlay_shows_range_hint(mocker, tmp_path):
    from rich.console import Console
    from logwork.screens import edit as edit_mod
    render = mocker.patch.object(edit_mod, "render_overlay", return_value=(1, 1))
    mocker.patch.object(edit_mod, "move_cursor")
    mocker.patch.object(edit_mod, "read_text_field", return_value="1.5h")
    settings, _ = _settings(tmp_path)
    entry = _entry(hours=None, hours_str="[1-2h]", needs_hours=True,
                   hours_min=1.0, hours_max=2.0)
    edit_mod.run_hours_only_overlay(entry, settings, [], Console())
    overlay_lines = render.call_args[0][2]
    assert any("a range will be skipped" in ln.plain for ln in overlay_lines)


def test_edit_overlay_has_no_range_hint(mocker, tmp_path):
    from rich.console import Console
    from logwork.screens import edit as edit_mod
    render = mocker.patch.object(edit_mod, "render_overlay", return_value=(1, 1))
    mocker.patch.object(edit_mod, "move_cursor")
    mocker.patch.object(edit_mod, "read_text_field", return_value=None)  # esc
    settings, _ = _settings(tmp_path)
    edit_mod.run_edit_overlay(_entry(), settings, [], Console())
    overlay_lines = render.call_args[0][2]
    assert not any("will be skipped" in ln.plain for ln in overlay_lines)
