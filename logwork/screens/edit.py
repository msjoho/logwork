from __future__ import annotations
import shutil
import sys
from copy import deepcopy
from rich.console import Console
from rich.text import Text
from logwork.parser import WorkEntry, parse_time_token, update_hours_in_file, update_description_in_file
from logwork.settings import Settings
from logwork.input_loop import render_overlay, move_cursor, read_text_field

GREEN = "#93C572"
GRAY  = "#555555"
TEXT  = "#aca6a3"
WHITE = "#fdfbf2"

# Offset of the input value within each overlay row (after "  Field     ▸ ")
# "  " (2) + field label padded to 8 (8) + "  " (2) + "▸ " (2) = 14 chars prefix
_INPUT_COL_OFFSET = 14


def run_edit_overlay(
    entry: WorkEntry,
    settings: Settings,
    main_lines: list[Text],
    console: Console,
) -> WorkEntry | None:
    """Show edit overlay. Returns updated WorkEntry or None if cancelled."""
    hours_val = _prompt_field(
        entry=entry, settings=settings, main_lines=main_lines, console=console,
        active_field="hours", current_hours=entry.hours_str or "", current_desc=entry.description,
    )
    if hours_val is None:
        return None

    desc_val = _prompt_field(
        entry=entry, settings=settings, main_lines=main_lines, console=console,
        active_field="desc", current_hours=hours_val, current_desc=entry.description,
    )
    if desc_val is None:
        return None

    return _apply_edit(entry, settings, hours_val, desc_val)


def _prompt_field(
    entry: WorkEntry,
    settings: Settings,
    main_lines: list[Text],
    console: Console,
    active_field: str,
    current_hours: str,
    current_desc: str,
) -> str | None:
    """Render the edit overlay with the active field marked, collect input.

    Returns the entered value, or None if ESC pressed.
    """
    term_cols, _ = shutil.get_terminal_size()
    overlay_width = min(56, term_cols - 4)

    issue = entry.mapped_issue or "?"
    key   = entry.tag if entry.tag else entry.key_path
    context = f"{key} → {issue}  ·  {entry.date}"

    inner = overlay_width - 2  # usable width inside leading/trailing spaces

    def _row(label: str, marker: bool, value: str) -> Text:
        prefix = f"  {label:8}  {'▸' if marker else ' '} "
        val = value[: overlay_width - len(prefix)]
        return Text(f"{prefix}{val}", style=TEXT)

    overlay_lines = [
        Text(f"{'Edit Entry':^{overlay_width}}", style=f"bold {GREEN}"),
        Text("─" * overlay_width, style=GRAY),
        Text(f"  {'Entry':8}  {context:<{inner - 12}}", style=TEXT),
        Text("─" * overlay_width, style=GRAY),
        _row("Hours", active_field == "hours", current_hours),
        Text(""),
        _row("Desc",  active_field == "desc",  current_desc),
        Text(""),
        Text(f"  {'[↵] confirm   [esc] cancel':<{inner}}", style=f"bold {GREEN}"),
    ]

    ol_row, ol_col = render_overlay(console, main_lines, overlay_lines)

    # Move cursor to the active input field inside the overlay (1-based coords).
    # Row offsets (0-indexed within overlay): hours=4, desc=6
    field_row_offset = 4 if active_field == "hours" else 6
    input_row = ol_row + field_row_offset
    input_col = ol_col + _INPUT_COL_OFFSET

    sys.stdout.flush()
    move_cursor(input_row, input_col)

    default = current_hours if active_field == "hours" else current_desc
    value = read_text_field("", default=default)
    if value is None:
        return None                    # ESC
    return value if value != "" else default  # empty → keep existing


def _apply_edit(
    entry: WorkEntry,
    settings: Settings,
    new_hours_str: str,
    new_desc: str,
) -> WorkEntry | None:
    updated = deepcopy(entry)
    todo_path = settings.todo_file

    if new_hours_str:
        hours, parsed_str, _ = parse_time_token(new_hours_str)
        if hours is None:
            return None
        updated.hours = hours
        updated.hours_str = parsed_str or new_hours_str
        if hours == 0.0:
            updated.skipped = True
    else:
        updated.hours = None
        updated.hours_str = ""

    if todo_path and updated.hours_str != entry.hours_str and entry.hours_str:
        update_hours_in_file(todo_path, entry.line_number, entry.hours_str, updated.hours_str)

    updated.description = new_desc
    updated.comment = new_desc
    if new_desc != entry.description and todo_path:
        mode = settings.auto_write_description
        if mode in ("always", "ask"):
            update_description_in_file(todo_path, entry.line_number, entry.description, new_desc)

    return updated
