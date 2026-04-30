import pytest
from logwork.parser import parse_time_token

# parse_time_token returns (hours: float | None, hours_str: str, description: str)
# hours_str is the original matched string (e.g. "[2h]", "[2.5h]", "[30m]", "[2h30m]")
# description is the text with the token removed

def test_hours_at_start():
    assert parse_time_token("[2h] create deployment") == (2.0, "[2h]", "create deployment")

def test_decimal_hours_at_start():
    assert parse_time_token("[2.5h] create deployment") == (2.5, "[2.5h]", "create deployment")

def test_hours_at_end():
    assert parse_time_token("create deployment [2h]") == (2.0, "[2h]", "create deployment")

def test_decimal_hours_at_end():
    assert parse_time_token("create deployment [2.5h]") == (2.5, "[2.5h]", "create deployment")

def test_minutes_at_start():
    h, s, d = parse_time_token("[30m] review PR")
    assert abs(h - 0.5) < 0.001
    assert s == "[30m]"
    assert d == "review PR"

def test_minutes_at_end():
    h, s, d = parse_time_token("review PR [45m]")
    assert abs(h - 0.75) < 0.001
    assert s == "[45m]"

def test_hours_and_minutes_at_start():
    h, s, d = parse_time_token("[2h30m] create deployment")
    assert abs(h - 2.5) < 0.001
    assert s == "[2h30m]"
    assert d == "create deployment"

def test_hours_and_minutes_at_end():
    h, s, d = parse_time_token("create deployment [1h15m]")
    assert abs(h - 1.25) < 0.001
    assert s == "[1h15m]"

def test_token_in_middle():
    # Brackets are unambiguous — token anywhere is valid
    h, s, d = parse_time_token("create [2h] deployment")
    assert h == 2.0
    assert s == "[2h]"
    assert d == "create deployment"

def test_token_with_tags():
    h, s, d = parse_time_token("[2h] deploy stuff @high")
    assert h == 2.0
    assert s == "[2h]"

def test_token_before_tags():
    h, s, d = parse_time_token("deploy stuff [2h] @keyvault")
    assert h == 2.0
    assert s == "[2h]"

def test_token_not_present():
    assert parse_time_token("create deployment") == (None, "", "create deployment")

def test_zero_hours():
    h, s, d = parse_time_token("[0h] create deployment")
    assert h == 0.0
    assert s == "[0h]"

def test_zero_minutes():
    h, s, d = parse_time_token("create deployment [0m]")
    assert abs(h - 0.0) < 0.001
    assert s == "[0m]"

def test_half_hour_decimal():
    h, s, d = parse_time_token("[0.5h] some task")
    assert abs(h - 0.5) < 0.001
    assert s == "[0.5h]"


from datetime import date
from logwork.parser import parse_todo_file

TODO_CONTENT = """\
April 2026:

  03 Thu:
    Work:
      ProjectA:
        ☐ deploy to staging [2h]
        ☐ review docs
      ProjectB:
        ☐ implement search [1h30m]

  02 Wed:
    Work:
      ProjectA:
        ✔ old task [1h] @done(26-04-01 09:00)
"""

def test_parse_basic_entries(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    # Only open checkboxes with time tokens: "deploy to staging [2h]" and "implement search [1h30m]"
    assert len(entries) == 2
    assert entries[0].hours == 2.0
    assert entries[0].hours_str == "[2h]"
    assert entries[0].description == "deploy to staging"
    assert abs(entries[1].hours - 1.5) < 0.001

def test_parse_key_path(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    # First level (Work) is stripped; remaining levels joined with dot
    assert entries[0].key_path == "ProjectA"
    assert entries[1].key_path == "ProjectB"

def test_done_tasks_excluded(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    # The ✔ entry on Apr 02 must not appear
    assert all(e.date != "2026-04-02" for e in entries)

def test_entries_without_hours_excluded_by_default(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    # "review docs" has no time token — excluded
    assert all(e.description != "review docs" for e in entries)

def test_show_all_entries(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, show_all=True, reference_date=date(2026, 4, 4))
    descriptions = [e.description for e in entries]
    assert "review docs" in descriptions

def test_date_range_filtering(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    # days_back=1 with reference Apr 03 = only Apr 03
    entries = parse_todo_file(str(f), days_back=1, reference_date=date(2026, 4, 3))
    assert all(e.date == "2026-04-03" for e in entries)

def test_key_mapping_resolved(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    mappings = {"ProjectA": "IIAT-100"}
    entries = parse_todo_file(str(f), days_back=30, key_mappings=mappings, reference_date=date(2026, 4, 4))
    pa = [e for e in entries if e.key_path == "ProjectA"]
    assert pa[0].mapped_issue == "IIAT-100"
    assert pa[0].needs_mapping is False

def test_unmapped_key_needs_mapping(tmp_path):
    f = tmp_path / "test.todo"
    f.write_text(TODO_CONTENT, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    assert all(e.needs_mapping is True for e in entries)

def test_tag_mode_mapping(tmp_path):
    content = """\
April 2026:

  03 Thu:
    Work:
      ProjectA:
        ☐ fix login [2h] @keyvault
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    tag_maps = {"keyvault": "IIAT-456"}
    entries = parse_todo_file(
        str(f), days_back=30, mapping_mode="tag",
        tag_mappings=tag_maps, reference_date=date(2026, 4, 4)
    )
    assert len(entries) == 1
    assert entries[0].tag == "keyvault"
    assert entries[0].mapped_issue == "IIAT-456"
    assert entries[0].needs_mapping is False

def test_tag_mode_skips_system_tags(tmp_path):
    content = """\
April 2026:

  03 Thu:
    Work:
      ProjectA:
        ☐ fix login [2h] @high @keyvault
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    entries = parse_todo_file(
        str(f), days_back=30, mapping_mode="tag",
        tag_mappings={"keyvault": "IIAT-456"}, reference_date=date(2026, 4, 4)
    )
    # @high is a system tag and must be ignored; @keyvault must be used
    assert entries[0].tag == "keyvault"

def test_depth_parameter(tmp_path):
    content = """\
April 2026:

  03 Thu:
    Work:
      ProjectA:
        Backend:
          ☐ fix api [2h]
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, depth=1, reference_date=date(2026, 4, 4))
    # depth=1 means only first key level after stripping root
    assert entries[0].key_path == "ProjectA"

def test_two_space_indent(tmp_path):
    content = """\
April 2026:

  03 Thu:
    Work:
      ProjectA:
        ☐ task [1h]
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    assert len(entries) == 1
    assert entries[0].hours == 1.0

def test_four_space_indent(tmp_path):
    content = """\
April 2026:

    03 Thu:
        Work:
            ProjectA:
                ☐ task [1h]
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=30, reference_date=date(2026, 4, 4))
    assert len(entries) == 1
    assert entries[0].hours == 1.0

def test_explicit_year_in_header(tmp_path):
    content = """\
March 2025:

  15 Sat:
    Work:
      ProjectA:
        ☐ old entry [2h]
"""
    f = tmp_path / "test.todo"
    f.write_text(content, encoding="utf-8")
    entries = parse_todo_file(str(f), days_back=400, reference_date=date(2026, 4, 4))
    assert entries[0].date == "2025-03-15"


from logwork.parser import mark_task_done, update_hours_in_file, update_description_in_file

TASK_LINE = "        ☐ deploy to staging [2h]\n"

def test_mark_task_done(tmp_path):
    f = tmp_path / "t.todo"
    f.write_text(TASK_LINE, encoding="utf-8")
    result = mark_task_done(str(f), line_number=1)
    assert result["success"] is True
    content = f.read_text(encoding="utf-8")
    assert "✔" in content
    assert "@done(" in content
    assert "☐" not in content

def test_mark_task_done_wrong_line(tmp_path):
    f = tmp_path / "t.todo"
    f.write_text(TASK_LINE, encoding="utf-8")
    result = mark_task_done(str(f), line_number=99)
    assert result["success"] is False

def test_update_hours_in_file(tmp_path):
    f = tmp_path / "t.todo"
    f.write_text(TASK_LINE, encoding="utf-8")
    update_hours_in_file(str(f), line_number=1, old_hours_str="[2h]", new_hours_str="[3h]")
    content = f.read_text(encoding="utf-8")
    assert "[3h]" in content
    assert "[2h]" not in content

def test_update_description_in_file(tmp_path):
    f = tmp_path / "t.todo"
    f.write_text(TASK_LINE, encoding="utf-8")
    update_description_in_file(str(f), line_number=1, old_description="deploy to staging", new_description="deploy to production")
    content = f.read_text(encoding="utf-8")
    assert "deploy to production" in content
    assert "deploy to staging" not in content
