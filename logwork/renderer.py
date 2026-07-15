from __future__ import annotations
from datetime import datetime, date as _date
from itertools import groupby
from rich.text import Text
from logwork.parser import WorkEntry, strip_time_wrapper

# ── Colour palette ────────────────────────────────────────────────────────────
GREEN       = "#93C572"
RED         = "#cc4444"
RED_FADED   = "#8a3a3a"
WHITE       = "#fdfbf2"
TEXT        = "#aca6a3"
GRAY        = "#555555"
DIM         = "#4a4a4a"
BG_SEL      = "#1e2d1e"
BG_UNMAP    = "#2d1e1e"
BG_GROUP    = "#181f18"
BG_GROUP_UM = "#1f1515"
DIM_ALL     = "#333333"   # colour used for all text when screen is dimmed

# ── Column widths (chars) ─────────────────────────────────────────────────────
_PFX   = 2   # prefix icon + space  ("  ", "▶ ", "! ")
_NUM   = 3   # index + 2 spaces     ("1  ", "12 ")
_DATE  = 12  # YYYY-MM-DD + 2 spaces
_KEY   = 20  # key_path padded
_SEP   = 3   # " → "
_ISSUE = 12  # Jira key padded
_HOURS = 6   # "2.5h  "
_BULL  = 3   # " · "
# Description fills remaining content width
FIXED_WIDTH = _PFX + _NUM + _DATE + _KEY + _SEP + _ISSUE + _HOURS + _BULL  # = 61


def _format_date(date_str: str, fmt: str) -> str:
    """Format a YYYY-MM-DD string using a user-defined format token string.

    Supported tokens: yyyy, yy, mm, dd.  Returns a string padded/truncated to
    10 chars so fixed-width columns stay aligned regardless of format.
    """
    try:
        d = _date.fromisoformat(date_str)
        py_fmt = fmt.replace("yyyy", "%Y").replace("yy", "%y").replace("mm", "%m").replace("dd", "%d")
        return d.strftime(py_fmt)
    except (ValueError, AttributeError):
        return date_str


def _day_label(date_str: str) -> str:
    """'2026-04-05' → 'Monday, April 5'"""
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return dt.strftime(f"%A, %B {dt.day}")


def format_entry_row(
    entry: WorkEntry,
    index: int,
    selected: bool,
    width: int,
    dimmed: bool = False,
    date_format: str = "yyyy-mm-dd",
) -> Text:
    """Return a Rich Text for one entry row."""
    e = entry
    is_gray     = e.skipped or (e.hours is not None and e.hours == 0.0)
    is_unmapped = e.needs_mapping and not is_gray
    # Hide mapping column for entries that won't be logged (no hours, zero hours,
    # or skipped). Unresolved ranges WILL be logged after resolution — keep it.
    hide_mapping = e.skipped or (e.hours is None and not e.needs_hours) or e.hours == 0.0

    key_display   = (e.tag if e.tag else e.key_path) or "(root)"
    issue_display = e.mapped_issue or "?"
    hours_display = strip_time_wrapper(e.hours_str) if e.hours_str else "—"
    num_str   = f"{index + 1:<{_NUM}}"
    key_str   = f"{key_display:<{_KEY}}"
    issue_str = f"{issue_display:<{_ISSUE}}"
    hours_str = f"{hours_display:<{_HOURS - 2}}"
    date_str  = f"{_format_date(e.date, date_format):<10}"

    # Spacer that preserves column width when the mapping is hidden: 3 (" → ") + _ISSUE.
    blank_map = " " * (3 + _ISSUE)
    sep_plain   = blank_map     if hide_mapping else " → "
    issue_plain = ""            if hide_mapping else issue_str

    desc_width = max(0, width - FIXED_WIDTH)
    desc = e.comment[:desc_width]

    t = Text(no_wrap=True, overflow="ellipsis")

    if dimmed:
        t.append(
            f"  {num_str}{date_str}  {key_str}{sep_plain}{issue_plain}  {hours_str}  · {desc}",
            style=DIM_ALL,
        )
        return t

    # Unresolved ranges show their hours in red — they must be set before logging.
    range_red = e.needs_hours and not is_gray

    def _tail(base_style: str) -> None:
        t.append("  ", style=base_style)
        t.append(hours_str, style=f"bold {RED}" if range_red else base_style)
        t.append(f"  · {desc}", style=base_style)

    if selected and is_gray:
        t.append("▶ ", style=f"bold {GREEN}")
        t.append(num_str, style=GREEN)
        t.append(f"{date_str}  ", style=DIM)
        t.append(f"{key_str}{sep_plain}{issue_plain}", style=DIM)
        _tail(DIM)
    elif is_gray:
        t.append(f"  {num_str}{date_str}  {key_str}{sep_plain}{issue_plain}", style=DIM)
        _tail(DIM)
    elif selected and is_unmapped:
        t.append("▶ ", style=f"bold {GREEN}")
        t.append(num_str, style=GREEN)
        t.append(f"{date_str}  ", style=WHITE)
        t.append(key_str, style=RED)
        if hide_mapping:
            t.append(blank_map, style=TEXT)
        else:
            t.append(" → ", style=TEXT)
            t.append(issue_str, style=f"bold {RED}")
        _tail(TEXT)
    elif selected:
        t.append("▶ ", style=f"bold {GREEN}")
        t.append(num_str, style=GREEN)
        t.append(f"{date_str}  ", style=WHITE)
        t.append(key_str, style=GREEN)
        if hide_mapping:
            t.append(blank_map, style=TEXT)
        else:
            t.append(" → ", style=TEXT)
            t.append(issue_str, style=GREEN)
        _tail(TEXT)
    elif is_unmapped:
        t.append("! ", style=f"bold {RED}")
        t.append(num_str, style=RED)
        t.append(f"{date_str}  ", style=WHITE)
        t.append(key_str, style=RED)
        if hide_mapping:
            t.append(blank_map, style=TEXT)
        else:
            t.append(" → ", style=TEXT)
            t.append(issue_str, style=f"bold {RED}")
        _tail(TEXT)
    else:
        t.append(f"  {num_str}{date_str}  {key_str}{sep_plain}{issue_plain}", style=TEXT)
        _tail(TEXT)

    return t


def format_group_header(
    label: str,
    right: str,
    width: int,
    is_unmapped: bool = False,
    is_skip: bool = False,
    dimmed: bool = False,
) -> Text:
    """Full-width group header. label left-aligned, right right-aligned."""
    padding = width - 2 - len(label) - len(right)
    if padding < 1:
        padding = 1
    plain = f"  {label}{' ' * padding}{right}"
    plain = plain[:width].ljust(width)

    t = Text(no_wrap=True)
    if dimmed:
        t.append(plain, style=DIM_ALL)
    elif is_unmapped:
        t.append(plain, style=f"bold {RED_FADED} on {BG_GROUP_UM}")
    elif is_skip:
        t.append(plain, style=f"{GRAY} on {BG_GROUP}")
    else:
        t.append(plain, style=f"bold {GREEN} on {BG_GROUP}")
    return t


# ── Grouping helpers ──────────────────────────────────────────────────────────

def build_groups_by_date(
    entries: list[WorkEntry],
) -> list[tuple[str, str, list[WorkEntry]]]:
    """Return [(date_str, label, entries)] oldest first (entry #1 = oldest)."""
    sorted_entries = sorted(entries, key=lambda e: e.date)  # ascending = oldest first
    groups: list[tuple[str, str, list[WorkEntry]]] = []
    for date_str, grp in groupby(sorted_entries, key=lambda e: e.date):
        label = _day_label(date_str)
        groups.append((date_str, label, list(grp)))
    return groups


def build_groups_by_issue(
    entries: list[WorkEntry],
) -> list[tuple[str, str, list[WorkEntry]]]:
    """Return [(label, key_path, entries)] grouped by issue/skip/unmapped.

    label values:
      'IIAT-xxx'       — real Jira issue (loggable)
      'skip:Key.Path'  — auto-skipped via skip_keys setting
      'skip:manual'    — manually toggled skipped
      '?'              — unmapped (needs_mapping=True)
    """
    loggable:       list[WorkEntry] = []
    auto_skipped:   list[WorkEntry] = []
    manual_skipped: list[WorkEntry] = []
    unmapped:       list[WorkEntry] = []

    for e in entries:
        if e.needs_mapping:
            unmapped.append(e)
        elif e.mapped_issue == "skip":
            auto_skipped.append(e)
        elif e.skipped:
            manual_skipped.append(e)
        else:
            loggable.append(e)

    # Real issues — grouped by issue key, sorted alphabetically
    sorted_log = sorted(loggable, key=lambda e: (e.mapped_issue or ""))
    groups: list[tuple[str, str, list[WorkEntry]]] = []
    for issue_key, grp in groupby(sorted_log, key=lambda e: e.mapped_issue or ""):
        group_list = sorted(list(grp), key=lambda e: e.date, reverse=True)
        key_path = group_list[0].key_path if group_list else ""
        groups.append((issue_key, key_path, group_list))

    # Auto-skipped — one group per matched skip_key (subkeys share parent group)
    sorted_auto = sorted(auto_skipped, key=lambda e: e.skip_key or e.key_path)
    for group_key, grp in groupby(sorted_auto, key=lambda e: e.skip_key or e.key_path):
        group_list = sorted(list(grp), key=lambda e: e.date, reverse=True)
        groups.append((f"skip:{group_key}", "", group_list))

    # Manual skipped — one group
    if manual_skipped:
        groups.append(("skip:manual", "", sorted(manual_skipped, key=lambda e: e.date, reverse=True)))

    # Unmapped — bottom
    if unmapped:
        groups.append(("?", "", sorted(unmapped, key=lambda e: e.date, reverse=True)))

    return groups


def get_flat_entries(entries: list[WorkEntry], sort_mode: str) -> list[WorkEntry]:
    """Return entries in the same order they appear on screen (matches cursor index)."""
    if sort_mode == "issue":
        groups = build_groups_by_issue(entries)
    else:
        groups = build_groups_by_date(entries)
    flat: list[WorkEntry] = []
    for *_, group_entries in groups:
        flat.extend(group_entries)
    return flat


def render_main_lines(
    entries: list[WorkEntry],
    sort_mode: str,
    cursor: int,
    width: int,
    dimmed: bool = False,
    date_format: str = "yyyy-mm-dd",
) -> list[Text]:
    """Return list of Rich Text lines for the main entry list body (no header/footer)."""
    lines: list[Text] = []

    if sort_mode == "issue":
        groups = build_groups_by_issue(entries)
        flat_index = 0
        for label, key_path, group_entries in groups:
            total_h = sum(e.hours or 0 for e in group_entries)
            n = len(group_entries)
            right = f"{n} {'entry' if n == 1 else 'entries'} · {total_h:.1f}h"

            is_skip_group  = label.startswith("skip:")
            is_unmap_group = label == "?"

            if is_skip_group:
                skip_key = label[5:]
                header_label = f"{'skip':<12}{skip_key}"
            elif is_unmap_group:
                header_label = f"{'?':<12}unmapped"
            else:
                header_label = f"{label:<12}{key_path}"

            lines.append(Text(""))
            lines.append(format_group_header(
                header_label, right, width,
                is_unmapped=is_unmap_group,
                is_skip=is_skip_group,
                dimmed=dimmed,
            ))
            for e in group_entries:
                sel = (flat_index == cursor) and not dimmed
                lines.append(format_entry_row(e, flat_index, sel, width, dimmed=dimmed, date_format=date_format))
                flat_index += 1
    else:
        groups_date = build_groups_by_date(entries)
        flat_index = 0
        for date_str, label, group_entries in groups_date:
            total_h = sum(e.hours or 0 for e in group_entries if not e.skipped)
            lines.append(Text(""))
            lines.append(format_group_header(label, f"{total_h:.1f}h", width, dimmed=dimmed))
            for e in group_entries:
                sel = (flat_index == cursor) and not dimmed
                lines.append(format_entry_row(e, flat_index, sel, width, dimmed=dimmed, date_format=date_format))
                flat_index += 1

    return lines
