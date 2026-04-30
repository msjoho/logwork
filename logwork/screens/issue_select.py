from __future__ import annotations
import shutil
from rich.console import Console
from rich.text import Text
from logwork.parser import WorkEntry
from logwork.settings import Settings, get_jira_token
from logwork.input_loop import render_overlay, read_key

GREEN  = "#93C572"
GRAY   = "#555555"
TEXT   = "#aca6a3"
GOLD   = "#d4a84b"
RED    = "#cc4444"
BG_SEL = "#1e2d1e"


def run_issue_select_overlay(
    entry: WorkEntry,
    settings: Settings,
    main_lines: list[Text],
    console: Console,
) -> tuple[str, str] | None:
    """Show issue select overlay. Returns (key_val, issue_key) or None."""
    s = settings
    token = get_jira_token(s.jira_email or "")
    if not s.jira_url or not s.jira_email or not token:
        _show_error(console, main_lines, "Jira not configured. Open [S]ettings first.")
        return None

    key_val = entry.tag if s.mapping_mode == "tag" else entry.key_path

    try:
        from logwork.jira import JiraClient
        client = JiraClient(s.jira_url, s.jira_email, token)
        all_issues = client.search_assigned_issues(key_path=key_val)
    except Exception as exc:
        _show_error(console, main_lines, f"Jira error: {exc}")
        return None

    filter_text = ""
    cursor = 0

    while True:
        filtered = _filter_issues(all_issues, filter_text)
        _render(console, main_lines, key_val, filtered, filter_text, cursor)
        key = read_key()

        if key == "escape":
            return None
        elif key == "up" and cursor > 0:
            cursor -= 1
        elif key == "down" and cursor < len(filtered) - 1:
            cursor += 1
        elif key == "enter":
            if filter_text and not filtered:
                return (key_val, filter_text.strip().upper())
            if filtered:
                return (key_val, filtered[cursor]["key"])
            return None
        elif key == "backspace" and filter_text:
            filter_text = filter_text[:-1]
            cursor = 0
        elif len(key) == 1 and key.isprintable():
            filter_text += key
            cursor = 0


def _filter_issues(issues: list[dict], text: str) -> list[dict]:
    if not text:
        return issues
    t = text.lower()
    return [i for i in issues if t in i["key"].lower() or t in i["summary"].lower()]


_PAGE = 10


def _render(
    console: Console,
    main_lines: list[Text],
    key_val: str,
    filtered: list[dict],
    filter_text: str,
    cursor: int,
) -> None:
    term_cols, _ = shutil.get_terminal_size()
    overlay_width = min(60, term_cols - 4)
    iw = overlay_width - 16

    # Scrolling viewport: keep cursor centred, clamp to list bounds
    total = len(filtered)
    scroll = max(0, cursor - _PAGE // 2)
    if scroll + _PAGE > total:
        scroll = max(0, total - _PAGE)
    visible = filtered[scroll:scroll + _PAGE]

    rows: list[Text] = [
        Text.assemble(Text(" Map Issue", style=f"bold {GREEN}"),
                      Text(f"  ·  {key_val}", style=TEXT)),
        Text("─" * overlay_width, style=GRAY),
        Text(f"  {filter_text:<{overlay_width - 4}}▌", style=f"on #1e2a1e {TEXT}"),
        Text("─" * overlay_width, style=GRAY),
    ]

    # Scroll indicator above
    if scroll > 0:
        rows.append(Text(f"  ↑ {scroll} more above", style=GRAY))

    for i, issue in enumerate(visible):
        abs_i = scroll + i
        star = "★ " if issue["score"] > 0 else "  "
        line_text = f"{star}{issue['key']:<12}{issue['summary'][:iw]}"
        if abs_i == cursor:
            rows.append(Text(line_text, style=f"bold {GREEN} on {BG_SEL}"))
        elif issue["score"] > 0:
            rows.append(Text.assemble(
                Text(star, style=GOLD),
                Text(f"{issue['key']:<12}", style=TEXT),
                Text(issue["summary"][:iw], style=TEXT),
            ))
        else:
            rows.append(Text(line_text, style=GRAY))

    # Scroll indicator below
    remaining = total - scroll - len(visible)
    if remaining > 0:
        rows.append(Text(f"  ↓ {remaining} more below", style=GRAY))

    rows.append(Text(""))
    rows.append(Text("  ↑↓ navigate  [↵] select  [esc] cancel  ★=suggested", style=GRAY))

    render_overlay(console, main_lines, rows)


def _show_error(console: Console, main_lines: list[Text], msg: str) -> None:
    rows = [
        Text(f"  {msg}", style=RED),
        Text(""),
        Text("  Press any key to continue.", style=GRAY),
    ]
    render_overlay(console, main_lines, rows)
    read_key()
