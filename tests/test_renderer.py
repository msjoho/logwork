from __future__ import annotations
from logwork.parser import WorkEntry
from logwork.renderer import (
    format_entry_row,
    format_group_header,
    build_groups_by_date,
    build_groups_by_issue,
)


def _entry(date="2026-04-05", key_path="Ax.ARP", mapped_issue="IIAT-456",
           hours=2.5, hours_str="2.5h", comment="do work",
           needs_mapping=False, skipped=False, tag=""):
    return WorkEntry(
        line_number=1, date=date, key_path=key_path, tag=tag,
        hours=hours, hours_str=hours_str, description=comment,
        comment=comment, mapped_issue=mapped_issue,
        needs_mapping=needs_mapping, skipped=skipped,
    )


def test_format_entry_row_normal_contains_key_and_issue():
    e = _entry()
    text = format_entry_row(e, index=0, selected=False, width=80)
    plain = text.plain
    assert "Ax.ARP" in plain
    assert "IIAT-456" in plain
    assert "2.5h" in plain


def test_format_entry_row_arrow_at_fixed_column():
    """→ must appear at the same column regardless of key length."""
    short_key = _entry(key_path="A")
    long_key  = _entry(key_path="Ax.VeryLongKeyPath")
    col_short = format_entry_row(short_key, 0, False, 80).plain.index("→")
    col_long  = format_entry_row(long_key,  0, False, 80).plain.index("→")
    assert col_short == col_long


def test_format_entry_row_selected_prefix():
    e = _entry()
    plain = format_entry_row(e, 0, selected=True, width=80).plain
    assert plain.lstrip().startswith("▶")


def test_format_entry_row_unmapped_prefix():
    e = _entry(mapped_issue=None, needs_mapping=True)
    plain = format_entry_row(e, 0, selected=False, width=80).plain
    assert "!" in plain[:6]


def test_format_entry_row_skipped_shows_dim_color():
    e = _entry(skipped=True)
    row = format_entry_row(e, 0, False, 80)
    # All spans should use dim color
    for span in row._spans:
        assert span.style == "#4a4a4a"


def test_group_by_date_oldest_first():
    entries = [_entry(date="2026-04-03"), _entry(date="2026-04-05"), _entry(date="2026-04-04")]
    groups = build_groups_by_date(entries)
    dates = [g[0] for g in groups]
    assert dates == ["2026-04-03", "2026-04-04", "2026-04-05"]


def test_group_by_issue_unmapped_last():
    mapped = _entry(mapped_issue="IIAT-100", needs_mapping=False)
    unmapped = _entry(mapped_issue=None, needs_mapping=True)
    groups = build_groups_by_issue([unmapped, mapped])
    assert groups[-1][0] == "?"


def test_format_group_header_fills_width():
    text = format_group_header("Monday, April 5", "3.5h", width=80, is_unmapped=False)
    assert len(text.plain) == 80
