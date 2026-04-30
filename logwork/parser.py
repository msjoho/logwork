from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

# ── Patterns ────────────────────────────────────────────────────────────────
TAG_RE        = re.compile(r'@\w+(?:\([^)]*\))?')
DONE_RE       = re.compile(r'@done\([^)]*\)', re.IGNORECASE)
PRIORITY_TAGS = {"low", "medium", "high", "critical"}
SKIP_TAGS     = {
    "done", "cancel", "cancelled", "high", "medium", "low", "critical",
    "today", "tomorrow", "next", "waiting", "someday",
}

# New format: [2h]  [2.5h]  [30m]  [2h30m]  [1.5h]
TIME_RE_BRACKETED = re.compile(
    r'\[(?:(\d+(?:\.\d+)?)h(?:(\d+(?:\.\d+)?)m)?|(\d+(?:\.\d+)?)m)\]'
)
# Legacy format: 2h  2.5h  30m  2h30m  — must be at start or end of tag-stripped text
TIME_RE_LEGACY = re.compile(
    r'(?:(\d+(?:\.\d+)?)h(?:(\d+(?:\.\d+)?)m)?|(\d+(?:\.\d+)?)m)'
)

MONTH_NAMES = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
}
# New format: "April 2026:"  — legacy: "April:"
MONTH_HEADER_RE = re.compile(r'^(\w+)(?:\s+(\d{4}))?:\s*$', re.IGNORECASE)
# Matches: "  01 Mon:" or "    01 Mon:" (2+ spaces, DD, optional weekday, colon)
DAY_HEADER_RE   = re.compile(r'^\s{2,}(\d{2})(?:\s+\w+)?:\s*$')
CATEGORY_RE     = re.compile(r'^(\s+)(\S[^☐✔✘]*?):\s*$')
TASK_RE         = re.compile(r'^(\s+)[☐✔✘]\s*(.*)')
CHECKBOX_OPEN   = "☐"
CHECKBOX_DONE   = "✔"


@dataclass
class WorkEntry:
    line_number: int
    date: str
    key_path: str
    tag: str
    hours: Optional[float]
    hours_str: str
    description: str
    comment: str
    mapped_issue: Optional[str]
    needs_mapping: bool
    skipped: bool = False
    skip_key: str = ""   # the skip_keys entry that caused this to be auto-skipped


def _hours_from_match(m: re.Match) -> float:
    h_str, hm_str, m_str = m.group(1), m.group(2), m.group(3)
    if h_str is not None:
        total = float(h_str)
        if hm_str is not None:
            total += float(hm_str) / 60.0
        return total
    return float(m_str) / 60.0


def parse_time_token(text: str) -> tuple[Optional[float], str, str]:
    """
    Find time token in text. Tries bracketed format first ([2h], [30m], [1h30m]),
    then falls back to legacy positional format (2h, 30m) at start or end.
    Returns (hours, hours_str, description_without_token).
    Returns (None, "", text) if no token found.
    """
    # New format: bracket anywhere
    m = TIME_RE_BRACKETED.search(text)
    if m:
        hours_str = m.group(0)
        hours = _hours_from_match(m)
        clean = re.sub(r'\s+', ' ', text.replace(hours_str, "", 1)).strip()
        return hours, hours_str, clean

    # Legacy format: must be at start or end of tag-stripped text
    tag_stripped = TAG_RE.sub("", text).strip()
    m = TIME_RE_LEGACY.match(tag_stripped)
    if m:
        hours_str = m.group(0)
        hours = _hours_from_match(m)
        clean = re.sub(r'\s+', ' ', text.replace(hours_str, "", 1)).strip()
        return hours, hours_str, clean
    for m in TIME_RE_LEGACY.finditer(tag_stripped):
        if not tag_stripped[m.end():].strip():
            hours_str = m.group(0)
            hours = _hours_from_match(m)
            clean = re.sub(r'\s+', ' ', text.replace(hours_str, "", 1)).strip()
            return hours, hours_str, clean

    return None, "", text


def _indent(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def _infer_year(month_num: int, day_num: int, reference: date) -> int:
    from datetime import timedelta
    try:
        candidate = date(reference.year, month_num, day_num)
    except ValueError:
        return reference.year
    if candidate > reference + timedelta(days=30):
        return reference.year - 1
    return reference.year


def _clean_comment(text: str) -> str:
    """Strip @done timestamps and priority tags, collapse whitespace."""
    text = DONE_RE.sub("", text)

    def _replace(m: re.Match) -> str:
        word = m.group(0)[1:].lower().split("(")[0]
        return "" if word in PRIORITY_TAGS else m.group(0)[1:]

    text = TAG_RE.sub(_replace, text)
    return re.sub(r"\s+", " ", text).strip()


def parse_todo_file(
    path: str,
    days_back: int = 30,
    target_date: Optional[str] = None,
    depth: Optional[int] = None,
    show_all: bool = False,
    key_mappings: Optional[dict[str, str]] = None,
    tag_mappings: Optional[dict[str, str]] = None,
    mapping_mode: str = "key",
    reference_date: Optional[date] = None,
    skip_keys: Optional[list[str]] = None,
) -> list[WorkEntry]:
    key_mappings = key_mappings or {}
    tag_mappings = tag_mappings or {}
    ref = reference_date or date.today()

    if target_date:
        start_dt = end_dt = datetime.strptime(target_date, "%Y-%m-%d").date()
    else:
        end_dt = ref
        start_dt = end_dt - timedelta(days=days_back - 1)

    lines = Path(path).read_text(encoding="utf-8").splitlines(keepends=True)

    entries: list[WorkEntry] = []
    current_month: Optional[int] = None
    current_year: Optional[int] = None
    current_day: Optional[date] = None
    cat_stack: list[tuple[int, str]] = []

    for lineno, raw in enumerate(lines, start=1):
        line = raw.rstrip("\n")
        stripped = line.strip()
        if not stripped:
            continue

        # Month header: "April 2026:" (new) or "April:" (legacy)
        mh = MONTH_HEADER_RE.match(stripped)
        if mh and mh.group(1).lower() in MONTH_NAMES:
            current_month = MONTH_NAMES[mh.group(1).lower()]
            current_year = int(mh.group(2)) if mh.group(2) else None
            current_day = None
            cat_stack.clear()
            continue

        # Day header: "  01 Mon:" or "    01 Mon:" or "    01:"
        dh = DAY_HEADER_RE.match(line)
        if dh and current_month:
            day_num = int(dh.group(1))
            year = current_year if current_year else _infer_year(current_month, day_num, ref)
            try:
                current_day = date(year, current_month, day_num)
            except ValueError:
                current_day = None
            cat_stack.clear()
            continue

        if current_day is None:
            continue

        level = _indent(line)
        is_cat = (
            CATEGORY_RE.match(line) is not None
            and CHECKBOX_OPEN not in line
            and CHECKBOX_DONE not in line
            and "✘" not in line
        )
        is_task = CHECKBOX_OPEN in line or CHECKBOX_DONE in line or "✘" in line

        if not is_cat and not is_task:
            continue

        cat_stack = [(lvl, n) for lvl, n in cat_stack if lvl < level]

        if is_cat:
            cm = CATEGORY_RE.match(line)
            cat_stack.append((level, cm.group(2).strip()))
            continue

        if CHECKBOX_OPEN not in line:
            continue  # done / cancelled

        in_range = start_dt <= current_day <= end_dt
        if not in_range:
            continue

        tm = TASK_RE.match(line)
        if not tm:
            continue

        raw_text = tm.group(2)
        hours, hours_str, description = parse_time_token(raw_text)

        if hours is None and not show_all:
            continue

        # Build key path (all category levels, no stripping)
        parts = [n for _, n in cat_stack]
        if depth is not None:
            parts = parts[:depth]
        key_path = ".".join(parts)

        # Check skip keys
        is_auto_skipped = False
        matched_skip_key = ""
        if skip_keys:
            for sk in skip_keys:
                if key_path == sk or key_path.startswith(sk + "."):
                    is_auto_skipped = True
                    matched_skip_key = sk
                    break

        # Resolve mapping
        if is_auto_skipped:
            mapped = "skip"
            tag = ""
        elif mapping_mode == "key":
            mapped = key_mappings.get(key_path)
            tag = ""
        else:
            task_tags = [
                m.group(0)[1:].lower()
                for m in TAG_RE.finditer(raw_text)
                if m.group(0)[1:].lower().split("(")[0] not in SKIP_TAGS
            ]
            tag = next((t for t in task_tags if t in tag_mappings), task_tags[0] if task_tags else "")
            mapped = tag_mappings.get(tag) if tag else None

        comment = _clean_comment(description)

        entries.append(WorkEntry(
            line_number=lineno,
            date=current_day.isoformat(),
            key_path=key_path,
            tag=tag,
            hours=hours,
            hours_str=hours_str,
            description=description,
            comment=comment,
            mapped_issue=mapped,
            needs_mapping=not is_auto_skipped and mapped is None,
            skipped=is_auto_skipped,
            skip_key=matched_skip_key,
        ))

    return entries


def _read_lines(path: str) -> list[str]:
    return Path(path).read_text(encoding="utf-8").splitlines(keepends=True)


def _write_lines(path: str, lines: list[str]) -> None:
    tmp = Path(path).with_suffix(".tmp")
    tmp.write_text("".join(lines), encoding="utf-8")
    tmp.replace(path)


def mark_task_done(path: str, line_number: int) -> dict:
    lines = _read_lines(path)
    idx = line_number - 1
    if idx < 0 or idx >= len(lines):
        return {"success": False, "error": f"Line {line_number} out of range"}
    line = lines[idx]
    if CHECKBOX_OPEN not in line:
        return {"success": False, "error": f"Line {line_number} has no open checkbox"}
    now = datetime.now().strftime("%y-%m-%d %H:%M")
    new_line = line.replace(CHECKBOX_OPEN, CHECKBOX_DONE, 1).rstrip("\n").rstrip()
    if "@done(" not in new_line:
        new_line += f" @done({now})"
    new_line += "\n"
    lines[idx] = new_line
    _write_lines(path, lines)
    return {"success": True, "line_number": line_number}


def update_hours_in_file(path: str, line_number: int, old_hours_str: str, new_hours_str: str) -> None:
    lines = _read_lines(path)
    idx = line_number - 1
    lines[idx] = lines[idx].replace(old_hours_str, new_hours_str, 1)
    _write_lines(path, lines)


def update_description_in_file(path: str, line_number: int, old_description: str, new_description: str) -> None:
    lines = _read_lines(path)
    idx = line_number - 1
    lines[idx] = lines[idx].replace(old_description, new_description, 1)
    _write_lines(path, lines)
