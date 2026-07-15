from __future__ import annotations
import shutil
import sys
from copy import deepcopy
from rich.console import Console
from rich.text import Text
from logwork.settings import Settings, get_jira_token, set_jira_token
from logwork.input_loop import render_overlay, move_cursor, read_text_field, read_key

GREEN = "#93C572"
GRAY  = "#555555"
TEXT  = "#aca6a3"

_FIELDS = [
    ("jira_url",               "URL",               "Jira Connection"),
    ("jira_email",             "Email",             None),
    ("jira_token",             "Token (masked)",    None),
    ("days_back",              "Days back",         "Display"),
    ("show_all_entries",       "Show all",          None),
    ("date_format",            "Date format",       None),
    ("mapping_mode",           "Mode (key/tag)",    "Mapping"),
    ("skip_keys",              "Skip keys",         None),
    ("auto_write_description", "Write desc back",   "Editing"),
    ("confirm_mode",           "Confirm mode",      "Logging"),
    ("time_format",            "Time format",       None),
    ("normalize_time_format",  "Normalize on log",  None),
]

# Cycle fields use a toggle UX (space cycles in place, enter cycles + advances)
# instead of free-form text input.
_CYCLE_FIELDS: dict[str, list[str]] = {
    "show_all_entries":       ["true", "false"],
    "auto_write_description": ["ask", "always", "never"],
    "confirm_mode":           ["checkbox", "logged_tag"],
    "time_format":            ["bracketed", "at", "plain"],
    "normalize_time_format":  ["false", "true"],
}

# "  > Label           " prefix = 2 + 2 + 14 + 2 = 20 chars (ASCII marker keeps it
# exactly 20 cells in every terminal — wide ▸ characters caused cursor offsets).
_INPUT_COL_OFFSET = 20


def run_settings_overlay(
    settings: Settings,
    main_lines: list[Text],
    console: Console,
) -> Settings | None:
    """Collect settings fields with arrow-key navigation. Returns updated Settings or None."""
    s = deepcopy(settings)
    token = get_jira_token(s.jira_email or "") or ""

    values: dict[str, str] = {
        "jira_url":               s.jira_url or "",
        "jira_email":             s.jira_email or "",
        "jira_token":             token,
        "days_back":              str(s.days_back),
        "show_all_entries":       "true" if s.show_all_entries else "false",
        "date_format":            s.date_format,
        "mapping_mode":           s.mapping_mode,
        "skip_keys":              ", ".join(s.skip_keys),
        "auto_write_description": s.auto_write_description,
        "confirm_mode":           s.confirm_mode,
        "time_format":            s.time_format,
        "normalize_time_format":  "true" if s.normalize_time_format else "false",
    }

    field_idx = 0

    while True:
        field_key = _FIELDS[field_idx][0]
        overlay_lines = _build_overlay_lines(values, field_key)
        ol_row, ol_col = render_overlay(console, main_lines, overlay_lines)

        input_row_offset = _field_row_in_overlay(field_key)
        input_row = ol_row + input_row_offset
        input_col = ol_col + _INPUT_COL_OFFSET

        sys.stdout.flush()
        move_cursor(input_row, input_col)

        if field_key in _CYCLE_FIELDS:
            result = _read_cycle_command()
        else:
            result = read_text_field("", default=values[field_key], nav_keys=True)

        if result is None:
            return None  # ESC → cancel

        if result == "up":
            if field_idx > 0:
                field_idx -= 1
        elif result == "down":
            if field_idx < len(_FIELDS) - 1:
                field_idx += 1
        elif result == "c-s":
            return _confirm_and_apply(values, s, main_lines, console, skip_confirm=True)
        elif result in ("cycle_stay", "cycle_advance"):
            options = _CYCLE_FIELDS[field_key]
            try:
                i = options.index(values[field_key])
            except ValueError:
                i = -1
            values[field_key] = options[(i + 1) % len(options)]
            if result == "cycle_advance":
                if field_idx < len(_FIELDS) - 1:
                    field_idx += 1
                else:
                    return _confirm_and_apply(values, s, main_lines, console)
        else:
            # Normal text entry confirmed with Enter
            values[field_key] = result if result != "" else values[field_key]
            if field_idx < len(_FIELDS) - 1:
                field_idx += 1
            else:
                return _confirm_and_apply(values, s, main_lines, console)


def _read_cycle_command() -> str | None:
    """Wait for one key on a cycle field. Returns one of:
    'cycle_stay' (space — toggle in place),
    'cycle_advance' (enter — toggle and advance),
    'up' / 'down' / 'c-s', or None (esc).
    """
    while True:
        key = read_key()
        if key in ("escape", "c-c"):
            return None
        if key in ("up", "k"):
            return "up"
        if key in ("down", "j"):
            return "down"
        if key == "c-s":
            return "c-s"
        if key == "enter":
            return "cycle_advance"
        if key == " ":
            return "cycle_stay"
        # Ignore everything else.


def _confirm_and_apply(
    values: dict[str, str],
    s: Settings,
    main_lines: list[Text],
    console: Console,
    skip_confirm: bool = False,
) -> Settings | None:
    """Show confirmation prompt and apply values."""
    if not skip_confirm:
        overlay_lines = _build_overlay_lines(values, None)
        overlay_lines.append(Text(""))
        overlay_lines.append(Text("  Save? [y] / [n]", style=f"bold {GREEN}"))
        render_overlay(console, main_lines, overlay_lines)

        key = read_key()
        if key != "y":
            return None

    # Apply values back
    s.jira_url  = values["jira_url"] or None
    new_email   = values["jira_email"] or None
    new_token   = values["jira_token"]
    if new_token and not all(c == "•" for c in new_token):
        if new_email:
            set_jira_token(new_email, new_token)
    s.jira_email = new_email
    try:
        s.days_back = int(values["days_back"] or "30")
    except ValueError:
        s.days_back = 30
    s.show_all_entries       = values["show_all_entries"].lower() in ("true", "yes", "1")
    s.mapping_mode           = values["mapping_mode"] if values["mapping_mode"] in ("key", "tag") else "key"
    s.skip_keys              = [k.strip() for k in values["skip_keys"].split(",") if k.strip()]
    s.auto_write_description = (
        values["auto_write_description"]
        if values["auto_write_description"] in ("ask", "always", "never")
        else "ask"
    )
    s.date_format = values["date_format"] or "yyyy-mm-dd"
    s.confirm_mode = (
        values["confirm_mode"] if values["confirm_mode"] in ("checkbox", "logged_tag") else "checkbox"
    )
    s.time_format = (
        values["time_format"] if values["time_format"] in ("bracketed", "at", "plain") else "bracketed"
    )
    s.normalize_time_format = values["normalize_time_format"].lower() in ("true", "yes", "1")

    return s


def _build_overlay_lines(values: dict[str, str], active_field: str | None) -> list[Text]:
    term_cols, _ = shutil.get_terminal_size()
    overlay_width = min(58, term_cols - 4)

    rows: list[Text] = [
        Text(f"{'Settings':^{overlay_width}}", style=f"bold {GREEN}"),
    ]

    for field_key, field_label, section in _FIELDS:
        if section:
            rows.append(Text("─" * overlay_width, style=GRAY))
            rows.append(Text(f"  {section}", style=f"bold {GREEN}"))

        display = values[field_key]
        if field_key == "jira_token" and display and active_field != "jira_token":
            display = "•" * min(len(display), 20)

        marker  = "> " if field_key == active_field else "  "
        val_width = overlay_width - len(field_label) - 8
        style   = TEXT if field_key != active_field else f"bold {GREEN}"
        rows.append(Text(f"  {marker}{field_label:<14}  {display[:val_width]}", style=style))

    rows.append(Text("─" * overlay_width, style=GRAY))
    rows.append(Text("  [↑↓] navigate  [↵] next  [ctrl+s] save  [esc] cancel", style=GRAY))
    return rows


def _field_row_in_overlay(field_key: str) -> int:
    """Return 0-based row index of the given field within the overlay produced by _build_overlay_lines."""
    # Row 0: "Settings" title
    # Then for each field: possibly 2 rows for section header (─ + label), then 1 row for field
    row = 1
    for fk, fl, section in _FIELDS:
        if section:
            row += 2  # separator + section label
        if fk == field_key:
            return row
        row += 1
    return row
