from __future__ import annotations
import calendar
import sys
from datetime import date
from pathlib import Path
from rich.console import Console
from rich.text import Text
from logwork.input_loop import read_key, read_text_field, move_cursor, clear_screen
from logwork.settings import Settings

GREEN = "#93C572"
GRAY  = "#555555"
TEXT  = "#aca6a3"
RED   = "#cc4444"


def run_file_select(settings: Settings, cli_args_file: str | None = None) -> str | None:
    """Full-screen file picker. Returns chosen path or None if user quits.

    The list combines cwd, home, settings.extra_todo_files, and (if given) the
    --file argument from this session.
    """
    console = Console()
    todo_files = _find_todo_files(cli_args_file, settings.extra_todo_files)
    cursor = 0

    while True:
        _render(console, todo_files, cursor)
        key = read_key()

        if key in ("up", "k") and cursor > 0:
            cursor -= 1
        elif key in ("down", "j") and cursor < len(todo_files) - 1:
            cursor += 1
        elif key == "enter" and todo_files:
            return str(todo_files[cursor])
        elif key == "n":
            result = _create_new_file(console, settings)
            if result:
                return result
            todo_files = _find_todo_files(cli_args_file, settings.extra_todo_files)
        elif key in ("q", "escape", "c-c"):
            return None


def _find_todo_files(extra_file: str | None = None, extras: list[str] | None = None) -> list[Path]:
    cwd = Path.cwd()
    home = Path.home()
    candidates: list[Path] = []

    def _add(s: str) -> None:
        try:
            p = Path(s).expanduser().resolve()
        except OSError:
            return
        if p.exists():
            candidates.append(p)

    if extra_file:
        _add(extra_file)
    for s in extras or []:
        _add(s)
    for search_dir in [cwd, home]:
        candidates += sorted(search_dir.glob("*.todo"))
    return list(dict.fromkeys(candidates))


def _create_new_file(console: Console, settings: Settings) -> str | None:
    """Run structure picker → keys prompt → path prompt → write template."""
    picked = _run_structure_picker(console)
    if picked is None:
        return None
    year, month = picked

    keys = _run_root_keys_prompt(console, settings)
    if keys is None:
        return None

    default_path = _default_path(year, month)

    clear_screen()
    console.print(Text("▸ logwork — Create new .todo file", style=f"bold {GREEN}"))
    console.print(Text("─" * 60, style=GRAY))
    console.print()
    console.print(Text("  Enter path for new file (leave empty to cancel):", style=TEXT))
    console.print()
    prompt_text = Text("  Path: ", style=GREEN)
    console.print(prompt_text, end="")
    sys.stdout.flush()

    move_cursor(6, len("  Path: ") + 1)
    path_str = read_text_field("", default=default_path)
    if not path_str:
        return None

    path = Path(path_str).expanduser()
    if path.exists():
        # Commit keys before returning — user expressed intent.
        settings.new_file_root_keys = keys
        console.print()
        console.print(Text(f"  File already exists: {path}", style=GREEN))
        console.print(Text("  Press any key to open it.", style=GRAY))
        read_key()
        return str(path)

    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_build_template(year, month, keys), encoding="utf-8")
    except OSError as e:
        console.print()
        console.print(Text(f"  Error creating file: {e}", style=RED))
        console.print(Text("  Press any key to continue.", style=GRAY))
        read_key()
        return None

    # Commit keys only after successful write.
    settings.new_file_root_keys = keys

    console.print()
    console.print(Text(f"  Created: {path}", style=GREEN))
    console.print(Text("  Press any key to open it.", style=GRAY))
    read_key()
    return str(path)


def _default_path(year: int, month: int | None) -> str:
    """Return the default path for a new .todo file based on the structure choice."""
    if month is None:
        name = f"logwork-{year}.todo"
    else:
        name = f"logwork-{year}-{month:02d}.todo"
    return str(Path.home() / name)


def _parse_keys_input(text: str) -> list[str]:
    """Split a comma-separated key list. Strip whitespace, drop empty pieces, preserve order."""
    return [piece.strip() for piece in text.split(",") if piece.strip()]


def _picker_rows(today: date) -> list[tuple[str, int, int | None]]:
    """Compute the four (label, year, month_or_None) rows for the structure picker.

    Order: Month (current), Month (next), Year (current), Year (next).
    """
    cur_y, cur_m = today.year, today.month
    if cur_m == 12:
        next_y, next_m = cur_y + 1, 1
    else:
        next_y, next_m = cur_y, cur_m + 1

    cur_label  = date(cur_y,  cur_m,  1).strftime("%B %Y")
    next_label = date(next_y, next_m, 1).strftime("%B %Y")

    return [
        (f"Month  ({cur_label})",  cur_y,  cur_m),
        (f"Month  ({next_label})", next_y, next_m),
        (f"Year   ({cur_y})",      cur_y,  None),
        (f"Year   ({cur_y + 1})",  cur_y + 1, None),
    ]


def _build_template(year: int, month: int | None, keys: list[str]) -> str:
    """Build a .todo file template for a month or full year.

    - month=None → year structure (Jan→Dec, every day of every month).
    - month=N    → single-month structure.
    - keys       → category names inserted under each day (4-space indent).
    Day headers use 2 spaces. Blank line between days. Blank line between months.
    """
    if month is None:
        months = list(range(1, 13))
    else:
        months = [month]

    out_parts: list[str] = []
    for i, m in enumerate(months):
        out_parts.append(_render_month(year, m, keys))
        # Blank line between months (not after the last)
        if i < len(months) - 1:
            out_parts.append("\n")
    return "".join(out_parts)


def _render_month(year: int, month: int, keys: list[str]) -> str:
    """Render one month: header + every day of the month + key lines under each day."""
    header = date(year, month, 1).strftime("%B %Y") + ":\n\n"
    _, last_day = calendar.monthrange(year, month)
    day_blocks: list[str] = []
    for d in range(1, last_day + 1):
        day_label = date(year, month, d).strftime("%d %a")
        block = f"    {day_label}:\n"
        for k in keys:
            block += f"        {k}:\n"
        day_blocks.append(block)
    # Blank line between day blocks
    return header + "\n".join(day_blocks) + "\n"


def _run_structure_picker(console: Console) -> tuple[int, int | None] | None:
    """Show the structure picker. Return (year, month_or_None) or None on cancel."""
    rows = _picker_rows(date.today())
    cursor = 2  # default to "Year (current year)"

    while True:
        clear_screen()
        console.print(Text("▸ logwork — Create new .todo file", style=f"bold {GREEN}"))
        console.print(Text("─" * 60, style=GRAY))
        console.print()
        console.print(Text("  Choose structure:", style=TEXT))
        console.print()
        for i, (label, _y, _m) in enumerate(rows):
            if i == cursor:
                line = Text(f"  ▶  {label}", style=f"bold {GREEN} on #1e2d1e")
            else:
                line = Text(f"     {label}", style=TEXT)
            console.print(line)
        console.print()
        console.print(Text("─" * 60, style=GRAY))
        console.print(Text("  ↑↓ navigate  [enter] select  [esc] cancel", style=GRAY))

        key = read_key()
        if key in ("up", "k") and cursor > 0:
            cursor -= 1
        elif key in ("down", "j") and cursor < len(rows) - 1:
            cursor += 1
        elif key == "enter":
            _label, year, month = rows[cursor]
            return (year, month)
        elif key in ("escape", "q", "c-c"):
            return None


def _run_root_keys_prompt(console: Console, settings: Settings) -> list[str] | None:
    """Prompt for root keys, pre-filled with settings.new_file_root_keys.

    Returns parsed list (possibly empty) on enter, or None on cancel.
    Does NOT mutate settings — caller writes the result on commit.
    """
    default_text = ", ".join(settings.new_file_root_keys)

    clear_screen()
    console.print(Text("▸ logwork — Create new .todo file", style=f"bold {GREEN}"))
    console.print(Text("─" * 60, style=GRAY))
    console.print()
    console.print(Text("  Root keys to insert under each day", style=TEXT))
    console.print(Text("  (comma-separated, leave empty for none):", style=TEXT))
    console.print()
    prompt_text = Text("  Keys: ", style=GREEN)
    console.print(prompt_text, end="")
    sys.stdout.flush()

    # Header above the prompt is 7 rows (title, separator, blank, line 1,
    # line 2, blank, "  Keys: " on row 7). Position cursor after "  Keys: ".
    move_cursor(7, len("  Keys: ") + 1)
    raw = read_text_field("", default=default_text)
    if raw is None:
        return None
    return _parse_keys_input(raw)


def _render(console: Console, files: list[Path], cursor: int) -> None:
    clear_screen()
    console.print(Text("▸ logwork — Select a .todo file", style=f"bold {GREEN}"))
    console.print(Text("─" * 60, style=GRAY))
    console.print()
    if not files:
        console.print(Text("  No .todo files found in current directory or home.", style=TEXT))
        console.print()
        console.print(Text("  Press [n] to create one, or [q] to quit.", style=GRAY))
    else:
        for i, f in enumerate(files):
            if i == cursor:
                line = Text(f"  ▶  {f}", style=f"bold {GREEN} on #1e2d1e")
            else:
                line = Text(f"     {f}", style=TEXT)
            console.print(line)
    console.print()
    console.print(Text("─" * 60, style=GRAY))
    console.print(Text("  ↑↓ navigate  [enter] select  [n] new file  [q] quit", style=GRAY))
    console.print(Text("  Tip: file not in list? Run  logwork --file <path>  to load it.", style=GRAY))
