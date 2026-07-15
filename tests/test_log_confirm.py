import pytest
from logwork.parser import WorkEntry
from logwork.settings import Settings
from logwork.screens.log_progress import _confirm_in_todo


def _entry(line_number=1, hours=2.0, hours_str="[2h]", issue="IIAT-9"):
    return WorkEntry(
        line_number=line_number, date="2026-07-08", key_path="Ops", tag="",
        hours=hours, hours_str=hours_str, description="fix vault",
        comment="fix vault", mapped_issue=issue, needs_mapping=False,
    )


def test_confirm_checkbox_mode_marks_done(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    result = _confirm_in_todo(str(f), _entry(), Settings(confirm_mode="checkbox"))
    assert result["success"] is True
    line = f.read_text(encoding="utf-8")
    assert "✔" in line and "@done(" in line


def test_confirm_logged_tag_mode_appends_tag(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    result = _confirm_in_todo(str(f), _entry(), Settings(confirm_mode="logged_tag"))
    assert result["success"] is True
    line = f.read_text(encoding="utf-8")
    assert "☐" in line                       # checkbox untouched
    assert "@logged(2h, IIAT-9, " in line    # duration without wrapper
    assert "@done(" not in line


def test_confirm_logged_tag_duration_from_at_token(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault @1h30m\n", encoding="utf-8")
    e = _entry(hours=1.5, hours_str="@1h30m")
    result = _confirm_in_todo(str(f), e, Settings(confirm_mode="logged_tag"))
    assert result["success"] is True
    assert "@logged(1h30m, IIAT-9, " in f.read_text(encoding="utf-8")


def test_build_rows_hours_shown_plain():
    from logwork.screens.log_progress import _build_rows, _PENDING
    rows = _build_rows([_entry()], [_PENDING])
    joined = "\n".join(r.plain for r in rows)
    assert "2h" in joined
    assert "[2h]" not in joined


def test_normalize_rewrites_token_to_at_format(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    s = Settings(confirm_mode="logged_tag", time_format="at", normalize_time_format=True)
    result = _confirm_in_todo(str(f), _entry(), s)
    assert result["success"] is True
    line = f.read_text(encoding="utf-8")
    assert "@2h" in line
    assert "[2h]" not in line
    assert "@logged(2h, IIAT-9, " in line


def test_normalize_plain_checkbox_mode(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    s = Settings(confirm_mode="checkbox", time_format="plain", normalize_time_format=True)
    result = _confirm_in_todo(str(f), _entry(), s)
    assert result["success"] is True
    line = f.read_text(encoding="utf-8")
    assert line.startswith("    ✔ 2h fix vault @done(")


def test_normalize_noop_when_format_already_matches(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    s = Settings(confirm_mode="logged_tag", time_format="bracketed", normalize_time_format=True)
    _confirm_in_todo(str(f), _entry(), s)
    assert "[2h]" in f.read_text(encoding="utf-8")


def test_normalize_disabled_leaves_token(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n", encoding="utf-8")
    s = Settings(confirm_mode="logged_tag", time_format="at", normalize_time_format=False)
    _confirm_in_todo(str(f), _entry(), s)
    assert "[2h]" in f.read_text(encoding="utf-8")


def test_normalize_at_to_bracketed_keeps_duration(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault @1h30m\n", encoding="utf-8")
    e = _entry(hours=1.5, hours_str="@1h30m")
    s = Settings(confirm_mode="logged_tag", time_format="bracketed", normalize_time_format=True)
    result = _confirm_in_todo(str(f), e, s)
    assert result["success"] is True
    line = f.read_text(encoding="utf-8")
    assert "[1h30m]" in line
    assert "@logged(1h30m, IIAT-9, " in line


def test_normalize_consecutive_entries_one_file(tmp_path):
    f = tmp_path / "c.todo"
    f.write_text("    ☐ fix vault [2h]\n    ☐ review PR @1h\n", encoding="utf-8")
    s = Settings(confirm_mode="logged_tag", time_format="at", normalize_time_format=True)
    r1 = _confirm_in_todo(str(f), _entry(line_number=1), s)
    e2 = _entry(line_number=2, hours=1.0, hours_str="@1h")
    r2 = _confirm_in_todo(str(f), e2, s)
    assert r1["success"] is True and r2["success"] is True
    lines = f.read_text(encoding="utf-8").splitlines()
    assert "@2h" in lines[0] and "@logged(2h, IIAT-9, " in lines[0]
    assert "@1h" in lines[1] and "@logged(1h, IIAT-9, " in lines[1]


def test_confirm_oserror_not_masked_by_normalize(tmp_path):
    missing = tmp_path / "does-not-exist.todo"
    s = Settings(confirm_mode="logged_tag", time_format="at", normalize_time_format=True)
    with pytest.raises(OSError):
        _confirm_in_todo(str(missing), _entry(), s)
