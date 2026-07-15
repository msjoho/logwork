from __future__ import annotations
import shutil
from datetime import datetime
from rich.console import Console
from rich.text import Text
from logwork.__main__ import CliArgs
from logwork.parser import WorkEntry, parse_todo_file
from logwork.renderer import render_main_lines, get_flat_entries, GREEN, GRAY, TEXT, WHITE, FIXED_WIDTH
from logwork.settings import Settings, save_settings
from logwork.input_loop import read_key, clear_screen

# ── Layout constants ──────────────────────────────────────────────────────────
MARGIN_LEFT = 2   # extra spaces to the left of all content
MARGIN_TOP  = 1   # blank lines printed before the header
DESC_MAX    = 50  # max description column width


def _get_content_width(entries: list[WorkEntry], term_cols: int) -> int:
    """Calculate display width from actual entry content (not terminal width)."""
    if entries:
        max_desc = max(len(e.comment or "") for e in entries)
        desc_w = min(max(max_desc, 15), DESC_MAX)
    else:
        desc_w = 30
    content = FIXED_WIDTH + desc_w
    # At least 80 chars; at most terminal minus margins
    return max(80, min(content, term_cols - MARGIN_LEFT - 2))


def _margined(text: Text) -> Text:
    """Prepend MARGIN_LEFT spaces to a Text line."""
    return Text.assemble((" " * MARGIN_LEFT, ""), text)


def run_main_screen(settings: Settings, cli_args: CliArgs) -> None:
    """Main event loop. Blocks until user quits."""
    console = Console()
    entries: list[WorkEntry] = []
    cursor = 0
    error_msg: str | None = None
    loaded_file: str | None = None

    def reload():
        nonlocal entries, cursor, error_msg, loaded_file
        target = cli_args.file or settings.todo_file
        previous = entries if target == loaded_file else []
        cursor = 0
        error_msg = None
        entries = _load_entries(settings, cli_args, console)
        _carry_manual_skips(previous, entries)
        loaded_file = target

    reload()

    while True:
        _render(console, settings, entries, cursor, error_msg)
        error_msg = None
        key = read_key()

        if key in ("q", "c-c"):
            break

        elif key == "up" and cursor > 0:
            cursor -= 1

        elif key == "down" and cursor < len(entries) - 1:
            cursor += 1

        elif key == "d":
            settings.sort_mode = "date"
            save_settings(settings)

        elif key == "i":
            settings.sort_mode = "issue"
            save_settings(settings)

        elif key == "s" and entries:
            e = get_flat_entries(entries, settings.sort_mode)[cursor]
            e.skipped = not e.skipped

        elif key == "r":
            reload()

        elif key == "e" and entries:
            from logwork.screens.edit import run_edit_overlay
            flat = get_flat_entries(entries, settings.sort_mode)
            e = flat[cursor]
            main_lines = _capture_main_lines(console, settings, entries, cursor)
            updated = run_edit_overlay(e, settings, main_lines, console,
                                       cli_args.file or settings.todo_file)
            if updated is not None:
                for i, x in enumerate(entries):
                    if x is e:
                        entries[i] = updated
                        break

        elif key == "m" and entries:
            from logwork.screens.issue_select import run_issue_select_overlay
            e = get_flat_entries(entries, settings.sort_mode)[cursor]
            main_lines = _capture_main_lines(console, settings, entries, cursor)
            result = run_issue_select_overlay(e, settings, main_lines, console)
            if result is not None:
                key_val, issue_key = result
                _apply_mapping(entries, key_val, issue_key, settings)
                save_settings(settings)

        elif key == "enter":
            notice = _handle_log_all(console, settings, entries, cursor,
                                     cli_args.file or settings.todo_file)
            reload()
            error_msg = notice

        elif key == "S":
            from logwork.screens.settings_screen import run_settings_overlay
            main_lines = _capture_main_lines(console, settings, entries, cursor)
            updated = run_settings_overlay(settings, main_lines, console)
            if updated is not None:
                settings.__dict__.update(updated.__dict__)
                save_settings(settings)
                reload()

        elif key == "f":
            from logwork.screens.file_select import run_file_select
            chosen = run_file_select(settings, cli_args.file)
            if chosen:
                settings.todo_file = chosen
                save_settings(settings)
                reload()


def _load_entries(settings: Settings, cli_args: CliArgs, console: Console) -> list[WorkEntry]:
    s = settings
    todo_file = cli_args.file or s.todo_file
    if not todo_file:
        return []
    try:
        return parse_todo_file(
            path=todo_file,
            days_back=cli_args.days or s.days_back,
            target_date=cli_args.date,
            depth=cli_args.depth,
            show_all=cli_args.show_all or s.show_all_entries,
            key_mappings=s.key_mappings,
            tag_mappings=s.tag_mappings,
            mapping_mode=s.mapping_mode,
            skip_keys=s.skip_keys or None,
            confirm_mode=s.confirm_mode,
        )
    except FileNotFoundError:
        console.print(Text(f"  File not found: {todo_file}", style="#cc4444"))
        return []


def _apply_mapping(entries: list[WorkEntry], key_val: str, issue_key: str, settings: Settings) -> None:
    mode = settings.mapping_mode
    for e in entries:
        match = e.tag if mode == "tag" else e.key_path
        if match == key_val:
            e.mapped_issue = issue_key
            e.needs_mapping = False
    if mode == "tag":
        settings.tag_mappings[key_val] = issue_key
    else:
        settings.key_mappings[key_val] = issue_key


def _carry_manual_skips(old_entries: list[WorkEntry], new_entries: list[WorkEntry]) -> None:
    """Re-apply session-only manual skips (s key) after a reload re-parsed the file.

    Auto-skips (skip_key set) re-derive on parse and are ignored here. Matching
    on (line_number, description) drops stale skips when a line changed.
    """
    carried = {
        (e.line_number, e.description)
        for e in old_entries
        if e.skipped and not e.skip_key
    }
    if not carried:
        return
    for e in new_entries:
        if not e.skipped and (e.line_number, e.description) in carried:
            e.skipped = True


def _handle_log_all(
    console: Console,
    settings: Settings,
    entries: list[WorkEntry],
    cursor: int,
    todo_file: str | None,
) -> str | None:
    """Run the log-all pass. Returns a notice for the main screen, or None."""
    unmapped = [e for e in entries if e.needs_mapping and not e.skipped]
    for e in unmapped:
        from logwork.screens.issue_select import run_issue_select_overlay
        main_lines = _capture_main_lines(console, settings, entries, cursor)
        result = run_issue_select_overlay(e, settings, main_lines, console)
        if result is None:
            return None
        key_val, issue_key = result
        _apply_mapping(entries, key_val, issue_key, settings)
        save_settings(settings)

    unresolved = [e for e in entries if e.needs_hours and not e.skipped]
    skipped_ranges = 0
    for e in unresolved:
        from logwork.screens.edit import run_hours_only_overlay
        main_lines = _capture_main_lines(console, settings, entries, cursor)
        updated = run_hours_only_overlay(e, settings, main_lines, console, todo_file)
        if updated is None or updated.needs_hours:
            skipped_ranges += 1
            continue  # esc / still a range → excluded from this logging pass
        for i, x in enumerate(entries):
            if x is e:
                entries[i] = updated
                break

    notice = (
        f"{skipped_ranges} {'entry' if skipped_ranges == 1 else 'entries'} skipped (unresolved range)"
        if skipped_ranges else None
    )

    loggable = [
        e for e in entries
        if not e.skipped and e.hours is not None and e.hours > 0 and e.mapped_issue
        and e.mapped_issue not in ("skip", "?")
    ]
    if not loggable:
        return notice

    from logwork.screens.log_progress import run_log_progress_overlay
    main_lines = _capture_main_lines(console, settings, entries, cursor)
    run_log_progress_overlay(loggable, settings, main_lines, console, todo_file)
    return notice


def _build_header(settings: Settings, entries: list[WorkEntry], cli_args: CliArgs, width: int) -> list[Text]:
    todo_name = (settings.todo_file or "").replace("\\", "/").split("/")[-1]
    total_h = sum(e.hours or 0 for e in entries if not e.skipped and (e.hours or 0) > 0)
    n = len(entries)
    if entries:
        dates = sorted(e.date for e in entries)
        s = datetime.strptime(dates[0], "%Y-%m-%d")
        en = datetime.strptime(dates[-1], "%Y-%m-%d")
        date_range = f"{s.strftime('%b')} {s.day} – {en.strftime('%b')} {en.day}"
    else:
        days = cli_args.days or settings.days_back
        date_range = f"last {days} days"
    subtitle = f"{todo_name}  ·  {date_range}  ·  {n} entries  ·  {total_h:.1f}h total"
    return [
        Text.assemble(Text("▸ logwork", style=f"bold {GREEN}"), Text(f"   {subtitle}", style=GRAY)),
        Text("─" * width, style=GRAY),
    ]


def _build_footer(sort_mode: str, width: int) -> list[Text]:
    d_style = f"bold {GREEN}" if sort_mode == "date"  else GRAY
    i_style = f"bold {GREEN}" if sort_mode == "issue" else GRAY
    t = Text()
    t.append("Sort: ", style=GRAY)
    t.append("[d]ate", style=d_style)
    t.append("  ", style=GRAY)
    t.append("[i]ssue", style=i_style)
    t.append("    [e]dit  [s]kip  [m]ap  [r]efresh  [enter] log all  [S]ettings  [f] file  [q]uit", style=GRAY)
    return [Text("─" * width, style=GRAY), t]


def _render(
    console: Console,
    settings: Settings,
    entries: list[WorkEntry],
    cursor: int,
    error_msg: str | None = None,
) -> None:
    clear_screen()
    term_cols, _ = shutil.get_terminal_size()
    width = _get_content_width(entries, term_cols)
    cli_args = getattr(settings, "_cli_args", None) or CliArgs(None, None, None, False, None)

    # Margin top
    for _ in range(MARGIN_TOP):
        console.print()

    for line in _build_header(settings, entries, cli_args, width):
        console.print(_margined(line))

    if not entries:
        console.print()
        console.print(_margined(Text("No entries found for the requested period.", style=TEXT)))
    else:
        for line in render_main_lines(entries, settings.sort_mode, cursor, width, date_format=settings.date_format):
            console.print(_margined(line))

    if error_msg:
        console.print()
        console.print(_margined(Text(error_msg, style="#cc4444")))

    for line in _build_footer(settings.sort_mode, width):
        console.print(_margined(line))


def _capture_main_lines(
    console: Console,
    settings: Settings,
    entries: list[WorkEntry],
    cursor: int,
) -> list[Text]:
    """Return dimmed main screen lines as Rich Text (used as overlay background)."""
    term_cols, _ = shutil.get_terminal_size()
    width = _get_content_width(entries, term_cols)
    cli_args = getattr(settings, "_cli_args", None) or CliArgs(None, None, None, False, None)

    lines: list[Text] = []

    # Margin top
    for _ in range(MARGIN_TOP):
        lines.append(Text(""))

    # Header (dimmed)
    for h in _build_header(settings, entries, cli_args, width):
        lines.append(Text(" " * MARGIN_LEFT + h.plain, style="#333333"))

    # Body (dimmed)
    if not entries:
        lines.append(Text(""))
        lines.append(Text(" " * MARGIN_LEFT + "No entries found.", style="#333333"))
    else:
        for line in render_main_lines(entries, settings.sort_mode, cursor, width, dimmed=True, date_format=settings.date_format):
            lines.append(Text(" " * MARGIN_LEFT + line.plain, style="#333333"))

    # Footer (dimmed)
    for f in _build_footer(settings.sort_mode, width):
        lines.append(Text(" " * MARGIN_LEFT + f.plain, style="#333333"))

    return lines
