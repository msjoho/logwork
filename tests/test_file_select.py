from datetime import date

from logwork.parser import parse_todo_file
from logwork.screens.file_select import (
    _build_template,
    _default_path,
    _parse_keys_input,
    _picker_rows,
)


def test_default_path_month():
    assert _default_path(2026, 4).endswith("logwork-2026-04.todo")


def test_default_path_month_pads_single_digit():
    assert _default_path(2026, 1).endswith("logwork-2026-01.todo")


def test_default_path_year():
    assert _default_path(2026, None).endswith("logwork-2026.todo")


def test_default_path_uses_home_directory():
    from pathlib import Path
    result = _default_path(2026, 4)
    assert result.startswith(str(Path.home()))


def test_parse_keys_input_basic():
    assert _parse_keys_input("Ax, Ye") == ["Ax", "Ye"]


def test_parse_keys_input_strips_whitespace():
    assert _parse_keys_input("  Ax  ,   Ye   ") == ["Ax", "Ye"]


def test_parse_keys_input_drops_empty_pieces():
    assert _parse_keys_input("Ax,, ,Ye,") == ["Ax", "Ye"]


def test_parse_keys_input_empty_string():
    assert _parse_keys_input("") == []


def test_parse_keys_input_only_whitespace_and_commas():
    assert _parse_keys_input(" , , ,  ") == []


def test_parse_keys_input_preserves_order():
    assert _parse_keys_input("Z, A, M") == ["Z", "A", "M"]


def test_parse_keys_input_single_key_no_comma():
    assert _parse_keys_input("Ax") == ["Ax"]




def test_picker_rows_april():
    today = date(2026, 4, 15)
    rows = _picker_rows(today)
    assert rows == [
        ("Month  (April 2026)", 2026, 4),
        ("Month  (May 2026)",   2026, 5),
        ("Year   (2026)",       2026, None),
        ("Year   (2027)",       2027, None),
    ]


def test_picker_rows_december_rolls_year_for_next_month():
    today = date(2026, 12, 1)
    rows = _picker_rows(today)
    assert rows[0] == ("Month  (December 2026)", 2026, 12)
    assert rows[1] == ("Month  (January 2027)",  2027, 1)
    assert rows[2] == ("Year   (2026)",          2026, None)
    assert rows[3] == ("Year   (2027)",          2027, None)


def test_picker_rows_january():
    today = date(2027, 1, 1)
    rows = _picker_rows(today)
    assert rows[0] == ("Month  (January 2027)",  2027, 1)
    assert rows[1] == ("Month  (February 2027)", 2027, 2)
    assert rows[2] == ("Year   (2027)",          2027, None)
    assert rows[3] == ("Year   (2028)",          2028, None)


def test_picker_rows_returns_four_rows():
    rows = _picker_rows(date(2026, 6, 1))
    assert len(rows) == 4




def test_build_template_month_no_keys_april_2026():
    out = _build_template(2026, 4, [])
    lines = out.splitlines()
    # Month header on first line
    assert lines[0] == "April 2026:"
    # Day headers present for all 30 days of April
    for day in range(1, 31):
        assert f"    {day:02d} " in out, f"day {day:02d} missing"
    # No day past 30
    assert "    31 " not in out
    # Day-1 line includes weekday and trailing colon
    assert "    01 Wed:" in out


def test_build_template_month_no_keys_blank_line_between_days():
    out = _build_template(2026, 4, [])
    # Locate "    01 Wed:" and "    02 Thu:" — they should be separated by a blank line
    lines = out.splitlines()
    i = lines.index("    01 Wed:")
    j = lines.index("    02 Thu:")
    assert j - i >= 2
    # Between them, at least one fully-blank line
    assert "" in lines[i + 1:j]


def test_build_template_february_leap_year():
    out = _build_template(2024, 2, [])
    assert "    29 " in out
    assert "    30 " not in out


def test_build_template_february_non_leap_year():
    out = _build_template(2026, 2, [])
    assert "    28 " in out
    assert "    29 " not in out


def test_build_template_month_with_keys_inserts_per_day():
    out = _build_template(2026, 4, ["Ax", "Ye"])
    # Each day's block should have the keys at 8-space indent right after the day header
    assert "    01 Wed:\n        Ax:\n        Ye:\n" in out
    assert "    15 Wed:\n        Ax:\n        Ye:\n" in out
    assert "    30 Thu:\n        Ax:\n        Ye:\n" in out


def test_build_template_month_with_keys_preserves_order():
    out = _build_template(2026, 4, ["Z", "A", "M"])
    # First day should show Z, A, M in that order
    assert "    01 Wed:\n        Z:\n        A:\n        M:\n" in out


def test_build_template_month_with_single_key():
    out = _build_template(2026, 4, ["Ax"])
    assert "    01 Wed:\n        Ax:\n" in out
    # No "Ye:" should appear since we only passed Ax
    assert "        Ye:" not in out


def test_build_template_month_keys_not_under_month_header():
    out = _build_template(2026, 4, ["Ax"])
    # Keys should NOT appear before the first day header
    head = out.split("    01 Wed:")[0]
    assert "Ax:" not in head


def test_build_template_year_no_keys_has_all_twelve_months():
    out = _build_template(2026, None, [])
    for month_name in ["January", "February", "March", "April", "May", "June",
                       "July", "August", "September", "October", "November", "December"]:
        assert f"{month_name} 2026:" in out


def test_build_template_year_months_in_order():
    out = _build_template(2026, None, [])
    months_in_order = ["January 2026:", "February 2026:", "March 2026:",
                       "April 2026:", "May 2026:", "June 2026:",
                       "July 2026:", "August 2026:", "September 2026:",
                       "October 2026:", "November 2026:", "December 2026:"]
    positions = [out.index(m) for m in months_in_order]
    assert positions == sorted(positions)


def test_build_template_year_has_leap_day_in_2024():
    out = _build_template(2024, None, [])
    # In 2024, February has 29 days
    feb_section = out.split("February 2024:")[1].split("March 2024:")[0]
    assert "    29 " in feb_section
    assert "    30 " not in feb_section


def test_build_template_year_with_keys_under_every_day():
    out = _build_template(2026, None, ["Ax"])
    # Sample one day in each of three months
    assert "    01 Thu:\n        Ax:\n" in out  # Jan 1 2026 is Thu
    assert "    01 Wed:\n        Ax:\n" in out  # Apr 1 2026 is Wed
    assert "    01 Tue:\n        Ax:\n" in out  # Dec 1 2026 is Tue


def test_build_template_year_blank_line_between_months():
    out = _build_template(2026, None, [])
    # Find Jan 31 line and Feb header — should have at least one blank line between
    lines = out.splitlines()
    jan_31_idx = lines.index("    31 Sat:")
    feb_idx    = lines.index("February 2026:")
    assert feb_idx > jan_31_idx
    # At least one blank line in between
    assert "" in lines[jan_31_idx + 1:feb_idx]


def test_generated_month_template_parses_with_no_entries(tmp_path):
    path = tmp_path / "x.todo"
    path.write_text(_build_template(2026, 4, ["Ax", "Ye"]), encoding="utf-8")
    entries = parse_todo_file(str(path), days_back=365)
    assert entries == []


def test_generated_year_template_parses_with_no_entries(tmp_path):
    path = tmp_path / "x.todo"
    path.write_text(_build_template(2026, None, []), encoding="utf-8")
    entries = parse_todo_file(str(path), days_back=365)
    assert entries == []


def test_generated_year_template_with_keys_parses(tmp_path):
    path = tmp_path / "x.todo"
    path.write_text(_build_template(2026, None, ["Ax", "Ye"]), encoding="utf-8")
    entries = parse_todo_file(str(path), days_back=365)
    assert entries == []
