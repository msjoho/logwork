# logwork

Interactive Jira worklog TUI for `.todo` files. Runs in Windows Terminal.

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

## First Launch

Run `logwork` in the directory containing your `.todo` file(s). On first launch you will see a list of `.todo` files to choose from. Your selection is saved to `~/.logwork.settings`.

To create a new `.todo` from the bundled template, press **`[n]`** on the file select screen.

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
| `e` | Edit hours or description |
| `s` | Skip / unskip entry |
| `m` | Map Jira issue for entry |
| `Enter` | Confirm and log all |
| `S` | Settings |
| `f` | Change todo file |
| `q` | Quit |

## Todo File Format

```
April ###
    03 Thu:
        Work:
            ProjectA:
                ☐ 2h deploy to staging
                ☐ review docs
            ProjectB:
                ☐ 1h30m implement search
```

**Time tokens** (`2h`, `1.5h`, `30m`, `2h30m`) must appear at the **start or end** of the task text. Only open (`☐`) tasks with time tokens are shown by default. Use `--all` or toggle `show_all_entries` in Settings to see all entries.

## Mapping Modes

### Key mode (default)
Maps the dot-joined category hierarchy (e.g. `ProjectA.Backend`) to a Jira issue. Mappings are stored in `~/.logwork.settings` and reused across sessions.

### Tag mode
Maps `@tags` in the task text to Jira issues. Built-in tags (`@done`, `@high`, `@cancel`, etc.) are ignored. Switch modes in Settings (`[S]`).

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
  "jira_url": "https://company.atlassian.net",
  "jira_email": "you@company.com",
  "key_mappings": {
    "ProjectA": "PROJ-123",
    "ProjectB.Backend": "PROJ-456"
  }
}
```

## Running Tests

```bash
pip install -e ".[dev]"
python -m pytest -v
```
