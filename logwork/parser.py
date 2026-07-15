from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional

# ── Patterns ────────────────────────────────────────────────────────────────
TAG_RE        = re.compile(r'@\w+(?:\([^)]*\))?')
DONE_RE       = re.compile(r'@done\([^)]*\)', re.IGNORECASE)
LOGGED_RE     = re.compile(r'@logged\([^)]*\)', re.IGNORECASE)
PRIORITY_TAGS = {"low", "medium", "high", "critical"}
SKIP_TAGS     = {
    "done", "cancel", "cancelled", "high", "medium", "low", "critical",
    "today", "tomorrow", "next", "waiting", "someday", "logged",
}

# New format: [2h]  [2.5h]  [30m]  [2h30m]  [1.5h]
TIME_RE_BRACKETED = re.compile(
    r'\[(?:(\d+(?:\.\d+)?)h(?:(\d+(?:\.\d+)?)m)?|(\d+(?:\.\d+)?)m)\]'
)
# Legacy format: 2h  2.5h  30m  2h30m  — must be at start or end of tag-stripped text
TIME_RE_LEGACY = re.compile(
    r'(?:(\d+(?:\.\d+)?)h(?:(\d+(?:\.\d+)?)m)?|(\d+(?:\.\d+)?)m)'
)
# @-prefixed format: @2h  @1h30m  @30m  — (?!\w) stops @2h matching inside @2half
TIME_RE_AT = re.compile(
    r'@(?:(\d+(?:\.\d+)?)h(?:(\d+(?:\.\d+)?)m)?|(\d+(?:\.\d+)?)m)(?!\w)'
)
# Duration ranges: both sides are hour values — [1-2h]  @0.5-1h  1-2h
RANGE_RE_BRACKETED = re.compile(r'\[(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)h\]')
RANGE_RE_AT        = re.compile(r'@(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)h(?!\w)')
RANGE_RE_LEGACY    = re.compile(r'(\d+(?:\.\d+)?)-(\d+(?:\.\d+)?)h(?!\w)')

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
    hours_min: Optional[float] = None
    hours_max: Optional[float] = None
    needs_hours: bool = False


@dataclass
class TimeToken:
    hours: Optional[float]        # concrete hours; None when range or no token
    hours_str: str                # token exactly as written, incl. wrapper; "" if absent
    description: str              # text with the token removed
    hours_min: Optional[float] = None
    hours_max: Optional[float] = None

    @property
    def is_range(self) -> bool:
        return self.hours_min is not None


def _hours_from_match(m: re.Match) -> float:
    h_str, hm_str, m_str = m.group(1), m.group(2), m.group(3)
    if h_str is not None:
        total = float(h_str)
        if hm_str is not None:
            total += float(hm_str) / 60.0
        return total
    return float(m_str) / 60.0


def extract_time_token(text: str) -> TimeToken:
    """Find a time token — range or single value — in any supported style.

    Style precedence: bracketed, @-prefixed, legacy positional (start/end of
    the tag-stripped text). Within each style, ranges win over singles at the
    same position.
    """
    def _clean_span(m: re.Match) -> str:
        # m matched against `text` — splice by span so we never touch an
        # earlier, unrelated occurrence of the same substring (e.g. @2half
        # containing @2h as a prefix).
        return re.sub(r'\s+', ' ', text[:m.start()] + text[m.end():]).strip()

    def _clean_legacy(token: str) -> str:
        # m matched against `tag_stripped`, whose offsets don't map back to
        # `text` — remove the token at a word boundary instead of splicing.
        pattern = re.escape(token) + r'(?!\w)'
        return re.sub(r'\s+', ' ', re.sub(pattern, '', text, count=1)).strip()

    m = RANGE_RE_BRACKETED.search(text)
    if m:
        return TimeToken(None, m.group(0), _clean_span(m),
                         float(m.group(1)), float(m.group(2)))
    m = TIME_RE_BRACKETED.search(text)
    if m:
        return TimeToken(_hours_from_match(m), m.group(0), _clean_span(m))

    m = RANGE_RE_AT.search(text)
    if m:
        return TimeToken(None, m.group(0), _clean_span(m),
                         float(m.group(1)), float(m.group(2)))
    m = TIME_RE_AT.search(text)
    if m:
        return TimeToken(_hours_from_match(m), m.group(0), _clean_span(m))

    tag_stripped = TAG_RE.sub("", text).strip()
    m = RANGE_RE_LEGACY.match(tag_stripped)
    if m:
        return TimeToken(None, m.group(0), _clean_legacy(m.group(0)),
                         float(m.group(1)), float(m.group(2)))
    m = TIME_RE_LEGACY.match(tag_stripped)
    if m:
        return TimeToken(_hours_from_match(m), m.group(0), _clean_legacy(m.group(0)))
    for m in RANGE_RE_LEGACY.finditer(tag_stripped):
        if not tag_stripped[m.end():].strip():
            return TimeToken(None, m.group(0), _clean_legacy(m.group(0)),
                             float(m.group(1)), float(m.group(2)))
    for m in TIME_RE_LEGACY.finditer(tag_stripped):
        if not tag_stripped[m.end():].strip():
            return TimeToken(_hours_from_match(m), m.group(0), _clean_legacy(m.group(0)))

    return TimeToken(None, "", text)


def parse_time_token(text: str) -> tuple[Optional[float], str, str]:
    """Backward-compatible wrapper. Returns (hours, hours_str, description)."""
    t = extract_time_token(text)
    return t.hours, t.hours_str, t.description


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
    text = LOGGED_RE.sub("", text)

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
    confirm_mode: str = "checkbox",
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

        if confirm_mode == "logged_tag":
            if CHECKBOX_OPEN not in line and CHECKBOX_DONE not in line:
                continue  # cancelled (✘)
            if LOGGED_RE.search(line):
                continue  # already logged to Jira
        elif CHECKBOX_OPEN not in line:
            continue  # done / cancelled

        in_range = start_dt <= current_day <= end_dt
        if not in_range:
            continue

        tm = TASK_RE.match(line)
        if not tm:
            continue

        raw_text = tm.group(2)
        token = extract_time_token(raw_text)
        hours, hours_str, description = token.hours, token.hours_str, token.description

        if hours is None and not token.is_range and not show_all:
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
                for m in TAG_RE.finditer(description)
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
            hours_min=token.hours_min,
            hours_max=token.hours_max,
            needs_hours=token.is_range,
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


def mark_task_logged(path: str, line_number: int, issue: str, duration: str) -> dict:
    """Append @logged(duration, issue, timestamp) to a task line.

    Used in logged_tag confirm mode: the checkbox is left untouched — the tag
    alone records that the entry was posted to Jira.
    """
    lines = _read_lines(path)
    idx = line_number - 1
    if idx < 0 or idx >= len(lines):
        return {"success": False, "error": f"Line {line_number} out of range"}
    line = lines[idx]
    if CHECKBOX_OPEN not in line and CHECKBOX_DONE not in line:
        return {"success": False, "error": f"Line {line_number} is not a task line"}
    if LOGGED_RE.search(line):
        return {"success": False, "error": f"Line {line_number} already has @logged tag"}
    now = datetime.now().strftime("%y-%m-%d %H:%M")
    new_line = line.rstrip("\n").rstrip() + f" @logged({duration}, {issue}, {now})\n"
    lines[idx] = new_line
    _write_lines(path, lines)
    return {"success": True, "line_number": line_number}


_TASK_LINE_RE = re.compile(r'^(\s*)([☐✔✘])\s*(.*?)\s*$')


def strip_time_wrapper(hours_str: str) -> str:
    """'[2h]' → '2h', '@1-2h' → '1-2h', bare tokens pass through."""
    s = hours_str.strip()
    if s.startswith("[") and s.endswith("]"):
        return s[1:-1]
    if s.startswith("@"):
        return s[1:]
    return s


def wrap_time_token(body: str, time_format: str) -> str:
    """Wrap a bare token body ('2h', '1-2h') in the configured write style."""
    if time_format == "at":
        return f"@{body}"
    if time_format == "plain":
        return body
    return f"[{body}]"


def _replace_token_once(text: str, old: str, new: str) -> str:
    """Replace old with new at a token boundary (not inside a longer word)."""
    if not old:
        return text
    pattern = re.escape(old) + (r'(?!\w)' if old[-1].isalnum() else '')
    return re.sub(pattern, lambda _m: new, text, count=1)


def write_time_token(path: str, line_number: int, old_token: str,
                     new_token: str, time_format: str = "bracketed") -> None:
    """Replace old_token with new_token on the given line.

    bracketed/at replace in place. plain removes the old token and inserts the
    bare token right after the checkbox, so the positional parse rule for bare
    tokens always holds.
    """
    lines = _read_lines(path)
    idx = line_number - 1
    if idx < 0 or idx >= len(lines):
        return
    line = lines[idx].rstrip("\n")
    if time_format == "plain":
        m = _TASK_LINE_RE.match(line)
        if m:
            rest = _replace_token_once(m.group(3), old_token, "") if old_token else m.group(3)
            rest = re.sub(r'\s{2,}', ' ', rest).strip()
            line = f"{m.group(1)}{m.group(2)} {new_token} {rest}".rstrip()
        else:
            line = _replace_token_once(line, old_token, new_token)
    else:
        line = _replace_token_once(line, old_token, new_token)
    lines[idx] = line + "\n"
    _write_lines(path, lines)


def update_hours_in_file(path: str, line_number: int, old_hours_str: str, new_hours_str: str) -> None:
    write_time_token(path, line_number, old_hours_str, new_hours_str, "bracketed")


def update_description_in_file(path: str, line_number: int, old_description: str, new_description: str) -> None:
    lines = _read_lines(path)
    idx = line_number - 1
    lines[idx] = lines[idx].replace(old_description, new_description, 1)
    _write_lines(path, lines)
