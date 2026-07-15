# logwork

A terminal-based Jira worklog tool that reads time entries from a structured `.todo` file and posts them as Jira worklogs. Runs in Windows Terminal.

## What it does

`logwork` is built around the idea that you already track your daily work in a plain-text `.todo` file — one section per day, tasks grouped under categories, with time tokens like `[1h]` or `[30m]`. Instead of switching to a browser to log every entry into Jira by hand, the tool parses the file, lets you map each category (or `@tag`) to a Jira issue once, and submits the worklogs in a single confirmed pass.

A typical session:

1. Run `logwork`. The TUI shows every timed task across the configured date range, grouped either by date or by Jira issue.
2. For each entry, the tool either uses an existing mapping (saved from past sessions) or asks you which Jira issue it belongs to.
3. You can edit hours, edit the description, skip an entry, or accept what the tool inferred.
4. Press `Enter` to log all confirmed entries to Jira in one go. The tool writes a local audit log of what was sent so you can verify after the fact.

It runs entirely in the terminal — no browser, no GUI — and is designed to live alongside an existing personal `.todo` workflow rather than replace it.

## Requirements

- Python 3.11+
- [pipx](https://pipx.pypa.io/)

## Install

```bash
cd path\to\logwork
pipx install .
```

After install, `logwork` is available in any terminal window.

To update after pulling changes:
```bash
pipx reinstall logwork
```
or
```bash
pipx install logwork --force
```

## First Launch

Run `logwork` in the directory containing your `.todo` file(s). On first launch you will see a list of `.todo` files to choose from. Your selection is saved to `~/.logwork.settings`.

To create a new `.todo`, press **`[n]`** on the file-select screen. You'll be guided through three quick steps:

1. **Structure** — pick *Month (current)*, *Month (next)*, *Year (current)*, or *Year (next)*. The default cursor is on *Year (current)*.
2. **Root keys** *(optional, persisted)* — a comma-separated list of categories that get pre-inserted under every day, e.g. `Ops, Meetings`. Whatever you enter is remembered and pre-fills next time.
3. **Path** — defaults to `~/logwork-YYYY-MM.todo` for a month or `~/logwork-YYYY.todo` for a year; edit before pressing enter if you want it elsewhere.

The generator writes every day of the chosen period as an empty entry, ready for you to fill in tasks.

## Setup: Jira Connection

Press **`[S]`** (capital S) in the main screen to open Settings. Fill in:

| Field | Example |
|-------|---------|
| URL | `https://your-company.atlassian.net` |
| Email | your Atlassian account email |
| API Token | generate at https://id.atlassian.com/manage-profile/security/api-tokens |

The API token is stored in **Windows Credential Manager** — never in a plain-text file.

## Usage

```
logwork                    # last 30 days (or configured default)
logwork 2026-04-01         # entries for a specific date only
logwork --days 7           # last 7 days
logwork --depth 2          # limit key path depth (key mode only)
logwork --all              # show all entries, not just timed ones
logwork --file path.todo   # override todo file for this run
```

## Key Bindings

| Key | Action |
|-----|--------|
| `↑` / `↓` | Navigate entries |
| `d` | Sort by date (default) |
| `i` | Sort by Jira issue |
| `e` | Edit hours or description |
| `s` | Skip / unskip entry |
| `m` | Map Jira issue for entry |
| `r` | Refresh (re-read the todo file) |
| `Enter` | Confirm and log all |
| `S` | Settings |
| `f` | Change todo file |
| `q` | Quit |

## Todo File Format

A `.todo` file is a plain-text outline. Three header levels matter to the parser:

```
April 2026:

    01 Wed:
        Project1:
            ☐ [1h] Fix issue 1
            ☐ [30m] Review PR feedback @high
        Ops:
            ☐ Troubleshooting [1h20m]
            ☐ [15m] team standup @critical

    02 Thu:
        Project1:
            ☐ [2h] Implement search

    03 Fri:
```

- **Month header** (column 0): `<Month> <YYYY>:`. The year is recommended; if omitted, the parser infers it from the current date.
- **Day header** (indented, ≥2 spaces): `<DD> [<Wkd>]:`. The weekday is optional. Empty days are fine — they just have nothing under them.
- **Category** (deeper indent): `<Name>:`. Categories nest, and the dot-joined path (e.g. `Project1.Backend`) is what *key mode* maps onto a Jira issue.
- **Task** (deepest indent): `☐ <description>` plus a time token. Time formats:
  - Bracketed (default, can appear anywhere in the description): `[2h]`, `[2.5h]`, `[30m]`, `[2h30m]`
  - `@`-prefixed (anywhere): `@2h`, `@30m`, `@1h30m`
  - Plain positional (must be at the start or end of the description): `2h`, `2.5h`, `30m`, `2h30m`
  - **Duration ranges** (any of the above styles): `[1-2h]`, `@1-2h`, `1-2h` — an estimate to refine later. Range entries show red in the TUI and must be resolved to a concrete value before they can be logged; pressing `Enter` prompts for each unresolved range; entries left as a range (or cancelled with `Esc`) are excluded from that logging pass and reported afterwards.

  All styles are always parsed. The `time_format` setting only controls which style logwork *writes* when you edit hours or resolve a range (`plain` tokens are written at the start of the description). The TUI always displays times plain (`2h`, `1-2h`) regardless of the style used in the file.
- **Tags**: `@high`, `@critical`, `@done(...)`, etc. Built-in tags (`@done`, `@cancel`, priority tags, `@today`, `@waiting`, …) are filtered out for mapping purposes; in *tag mode*, the first non-system tag is the mapping key.

Only open (`☐`) tasks with a time token are shown by default. Pass `--all` (or set `show_all_entries: true`) to also see tasks without times. In the default checkbox confirm mode, done (`✔`) and cancelled (`✘`) tasks are always skipped — see [Confirm Modes](#confirm-modes) for how `logged_tag` mode treats done tasks differently.

The indent depth itself is flexible — any consistent indent ≥2 spaces works. Newly generated files use 4 spaces for day headers and 8 for categories under each day.

## Mapping Modes

### Key mode (default)
Maps the dot-joined category hierarchy (e.g. `Project1.Backend`) to a Jira issue. Mappings are stored in `~/.logwork.settings` and reused across sessions. Use `--depth N` to truncate the path for matching purposes.

### Tag mode
Maps `@tags` in the task text to Jira issues. Built-in tags (`@done`, `@high`, `@cancel`, `@critical`, etc.) are ignored. Switch modes in Settings (`[S]`).

### Skip keys
Set `skip_keys` in Settings to auto-skip any entry whose key path matches or starts with one of the listed prefixes — useful for non-billable categories you never want to log.

## Confirm Modes

`confirm_mode` controls how logwork detects loggable tasks and records a successful Jira log in the todo file:

### `checkbox` (default)
Open `☐` tasks are loggable. After logging, the task is checked (`✔`) and stamped with `@done(timestamp)`.

### `logged_tag`
Both `☐` and `✔` tasks are loggable — the checkbox stays *your* task-completion marker and is never touched by logwork. After logging, the task gets an `@logged(duration, ISSUE, timestamp)` tag, e.g. `@logged(2h, IIAT-1234, 26-07-10 09:15)`; tasks carrying `@logged(...)` are never shown again.

> **Switching modes:** tasks previously logged in checkbox mode (`✔ … @done(…)`) reappear once as candidates after switching to `logged_tag`. Switch at a period boundary (new month/file) or skip them once.

### Normalize on log

With `normalize_time_format: true` (Settings → Logging → "Normalize on log"), the time token of each successfully logged task is rewritten to your configured `time_format` as part of the confirmation write. Off by default — tokens are then left exactly as you wrote them.

## Settings File

`~/.logwork.settings` is a JSON file in your home directory. It stores everything except the API token (which goes to Windows Credential Manager).

Example:
```json
{
  "todo_file": "C:\\Users\\you\\Todo\\work.todo",
  "mapping_mode": "key",
  "show_all_entries": false,
  "days_back": 30,
  "auto_write_description": "ask",
  "confirm_mode": "checkbox",
  "time_format": "bracketed",
  "normalize_time_format": false,
  "jira_url": "https://company.atlassian.net",
  "jira_email": "you@company.com",
  "key_mappings": {
    "Project1": "PROJ-123",
    "Project1.Backend": "PROJ-456"
  },
  "tag_mappings": {
    "keyvault": "OPS-200"
  },
  "skip_keys": ["Internal", "Lunch"],
  "sort_mode": "date",
  "date_format": "yyyy-mm-dd",
  "new_file_root_keys": ["Ops", "Meetings"]
}
```

## Running Tests

```bash
pip install -e ".[dev]"
python -m pytest -v
```
