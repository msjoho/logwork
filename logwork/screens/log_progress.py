from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from rich.console import Console
from rich.text import Text
from logwork.parser import (
    WorkEntry, mark_task_done, mark_task_logged, strip_time_wrapper,
    wrap_time_token, write_time_token,
)
from logwork.settings import Settings, get_jira_token
from logwork.jira import JiraClient, JiraAuthError, JiraAPIError
from logwork.input_loop import render_overlay, read_key

# Worklog audit trail — appended on every successful Jira log_work call.
_AUDIT_LOG = Path.home() / ".logwork.worklog.jsonl"

GREEN = "#93C572"
RED   = "#cc4444"
GRAY  = "#555555"
TEXT  = "#aca6a3"

_PENDING  = "·"
_RUNNING  = "⋯"
_DONE     = "✔"
_FAILED   = "✘"
_NO_MARK  = "⚠"    # logged to Jira but todo mark failed


def _confirm_in_todo(source: str, entry: WorkEntry, settings: Settings) -> dict:
    """Write the logging confirmation to the todo file, per confirm_mode."""
    if settings.normalize_time_format and entry.hours_str:
        desired = wrap_time_token(strip_time_wrapper(entry.hours_str), settings.time_format)
        if desired != entry.hours_str:
            try:
                write_time_token(source, entry.line_number, entry.hours_str,
                                 desired, settings.time_format)
            except OSError:
                pass  # the confirm mark below hits the same file and reports the failure
    if settings.confirm_mode == "logged_tag":
        duration = strip_time_wrapper(entry.hours_str) or f"{entry.hours:g}h"
        return mark_task_logged(source, entry.line_number, entry.mapped_issue or "", duration)
    return mark_task_done(source, entry.line_number)


def run_log_progress_overlay(
    entries: list[WorkEntry],
    settings: Settings,
    main_lines: list[Text],
    console: Console,
    todo_file: str | None = None,
) -> None:
    """Log all entries with live progress overlay. Blocks until done or cancelled.

    `todo_file` is the file the entries were parsed from (may differ from
    settings.todo_file when --file is used). Mark-as-done writes go here.
    """
    s = settings
    source = todo_file or s.todo_file
    token = get_jira_token(s.jira_email or "")
    if not s.jira_url or not s.jira_email or not token:
        _show_msg(console, main_lines, "Jira not configured — open [S]ettings.")
        return

    try:
        client = JiraClient(s.jira_url, s.jira_email, token)
    except Exception as exc:
        _show_msg(console, main_lines, f"Connect error: {exc}")
        return

    statuses = [_PENDING] * len(entries)
    mark_errors: list[str] = []  # messages for todo-mark failures
    api_errors:  list[str] = []  # messages for Jira API / network failures

    for idx, entry in enumerate(entries):
        statuses[idx] = _RUNNING
        _render(console, main_lines, entries, statuses)

        try:
            client.log_work(
                issue_key=entry.mapped_issue,
                hours=entry.hours,
                work_date=entry.date,
                comment=entry.comment,
            )
            _append_audit(entry, source)

            mark_ok = True
            if source:
                try:
                    result = _confirm_in_todo(source, entry, s)
                    if not result.get("success"):
                        mark_ok = False
                        mark_errors.append(
                            f"line {entry.line_number}: {result.get('error', 'unknown error')}"
                        )
                except OSError as exc:
                    mark_ok = False
                    mark_errors.append(f"line {entry.line_number}: {exc}")

            statuses[idx] = _DONE if mark_ok else _NO_MARK
        except JiraAuthError:
            statuses[idx] = _FAILED
            _render(console, main_lines, entries, statuses)
            _show_msg(console, main_lines, "Auth failed — check API token in [S]ettings.")
            return
        except JiraAPIError as exc:
            statuses[idx] = _FAILED
            api_errors.append(f"{entry.mapped_issue}: {exc}")
        except Exception as exc:  # noqa: BLE001 — last-resort safety net
            statuses[idx] = _FAILED
            api_errors.append(f"{entry.mapped_issue}: unexpected error: {exc}")

    _render(console, main_lines, entries, statuses, mark_errors=mark_errors)

    logged   = statuses.count(_DONE)
    no_mark  = statuses.count(_NO_MARK)
    failed   = statuses.count(_FAILED)
    pending  = statuses.count(_PENDING)
    parts = [f"Logged: {logged + no_mark}", f"Failed: {failed}", f"Cancelled: {pending}"]
    if no_mark:
        parts.append(f"Todo unmarked: {no_mark}")
    summary = "Done.  " + "  ·  ".join(parts)

    rows = _build_rows(entries, statuses)
    rows.append(Text(""))
    rows.append(Text(f"  {summary}", style=GREEN))
    if api_errors:
        rows.append(Text(""))
        rows.append(Text("  Jira API failures (not logged):", style=RED))
        for err in api_errors[:5]:
            rows.append(Text(f"    {_FAILED} {err}", style=RED))
        if len(api_errors) > 5:
            rows.append(Text(f"    … and {len(api_errors) - 5} more", style=RED))
    if mark_errors:
        rows.append(Text(""))
        rows.append(Text("  Todo mark failures (Jira logged OK):", style=RED))
        for err in mark_errors[:5]:
            rows.append(Text(f"    {_NO_MARK} {err}", style=RED))
        if len(mark_errors) > 5:
            rows.append(Text(f"    … and {len(mark_errors) - 5} more", style=RED))
    rows.append(Text("  Press any key to return.", style=GRAY))
    render_overlay(console, main_lines, rows)
    read_key()


def _build_rows(entries: list[WorkEntry], statuses: list[str]) -> list[Text]:
    import shutil
    term_cols, _ = shutil.get_terminal_size()
    overlay_width = min(60, term_cols - 4)

    rows: list[Text] = [
        Text(f"{'Logging Worklogs':^{overlay_width}}", style=f"bold {GREEN}"),
        Text("─" * overlay_width, style=GRAY),
    ]

    logged  = statuses.count(_DONE)
    pending = statuses.count(_PENDING)

    for entry, status in zip(entries, statuses):
        if status == _DONE:
            st_style = GREEN
        elif status == _RUNNING:
            st_style = f"bold {GREEN}"
        elif status == _FAILED:
            st_style = RED
        elif status == _NO_MARK:
            st_style = "#d4a017"   # amber warning
        else:
            st_style = GRAY
        desc_w = max(0, overlay_width - 28)
        line = f"  {status}  {entry.mapped_issue:<12}{strip_time_wrapper(entry.hours_str):<8}{entry.comment[:desc_w]}"
        rows.append(Text(line, style=st_style))

    rows.append(Text("─" * overlay_width, style=GRAY))

    summary = Text()
    summary.append("  Logged ", style=GRAY)
    summary.append(str(logged), style=GREEN)
    summary.append("  · In progress ", style=GRAY)
    summary.append(str(statuses.count(_RUNNING)), style=f"bold {GREEN}")
    summary.append("  · Pending ", style=GRAY)
    summary.append(str(pending), style=TEXT)
    rows.append(summary)
    rows.append(Text(""))
    rows.append(Text("  [esc] cancel remaining", style=GRAY))

    return rows


def _render(
    console: Console,
    main_lines: list[Text],
    entries: list[WorkEntry],
    statuses: list[str],
    mark_errors: list[str] | None = None,
) -> None:
    rows = _build_rows(entries, statuses)
    render_overlay(console, main_lines, rows)


def _append_audit(entry: WorkEntry, source_file: str | None) -> None:
    """Append one JSON line to ~/.logwork.worklog.jsonl on successful log."""
    record = {
        "logged_at": datetime.now().isoformat(timespec="seconds"),
        "issue":     entry.mapped_issue,
        "hours":     entry.hours,
        "date":      entry.date,
        "comment":   entry.comment or "",
        "source":    source_file or "",
    }
    try:
        with _AUDIT_LOG.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except OSError:
        pass  # audit log failure is non-fatal


def _show_msg(console: Console, main_lines: list[Text], msg: str) -> None:
    rows = [
        Text(f"  {msg}", style=RED),
        Text(""),
        Text("  Press any key to continue.", style=GRAY),
    ]
    render_overlay(console, main_lines, rows)
    read_key()
