# logwork Test Plan

## Unit Tests (automated)

### Parser (test_parser.py) — 30 tests
- Time token: all formats (2h, 2.5h, 30m, 2h30m) at start and end positions
- Time token: middle-of-line token correctly ignored
- Time token: tag-stripping before position check
- Zero hours (0h, 0m)
- Todo parse: basic entries with correct hours and descriptions
- Todo parse: key paths (first level stripped, remainder dot-joined)
- Todo parse: done tasks (✔) excluded, cancelled tasks excluded
- Todo parse: entries without hours excluded by default
- Todo parse: show_all flag includes entries without hours
- Todo parse: date range filtering
- Todo parse: key mode — mapped and unmapped entries
- Todo parse: tag mode — first non-system tag used, system tags ignored
- Todo parse: depth parameter limits key path length
- File mutations: mark_task_done success and wrong-line error
- File mutations: update_hours_in_file round-trip
- File mutations: update_description_in_file round-trip

### Settings (test_settings.py) — 5 tests
- Load: missing file returns defaults
- Load/save: round-trip preserves all fields
- Save: jira_api_token never written to disk
- get_jira_token: calls keyring.get_password("logwork", email)
- set_jira_token: calls keyring.set_password("logwork", email, token)

### Jira Client (test_jira.py) — 9 tests
- check_credentials: success returns display_name and account_id
- check_credentials: 401 → JiraAuthError
- search_assigned_issues: returns list sorted by score descending
- log_work: success returns worklog_id, issue, hours
- log_work: API error → JiraAPIError
- hours_to_jira_time: 2h, 30m, 2h 30m, 1h 15m

### App (test_app.py) — 5 tests
- parse_args defaults
- parse_args date positional argument
- parse_args flags (--days, --depth, --all, --file)
- App starts without crash (Textual headless)
- FileSelectScreen shown on first launch (no settings)

## Manual Test Checklist

### Installation
- [ ] `pipx install .` from logwork directory makes `logwork` available
- [ ] `logwork --help` shows correct usage

### First Launch
- [ ] No settings file: FileSelectScreen shows .todo files in cwd
- [ ] Arrow keys navigate the file list
- [ ] Enter selects a file and proceeds to MainScreen
- [ ] `[n]` opens the structure picker. Cursor defaults to "Year (current year)".
- [ ] In the picker: ↑↓ moves cursor across all four rows.
- [ ] Picker → "Month (current)" → keys prompt → empty → path prompt with default `~/logwork-YYYY-MM.todo` → enter creates file with the current month + every day.
- [ ] Picker → "Year (current)" → keys = "Ax, Ye" → path with default `~/logwork-YYYY.todo` → file contains all 12 months × all days × `        Ax:` / `        Ye:` under each day.
- [ ] After creating a file with keys, restart the app and press `[n]` again — keys prompt is pre-filled with the previously entered keys.
- [ ] Press `esc` at the structure picker → returns to file list, no file written, settings unchanged.
- [ ] Press `esc` at the keys prompt → returns to file list, no file written, settings unchanged.
- [ ] Cancel the path prompt (clear text, press enter) → returns to file list, no file written, **settings.new_file_root_keys unchanged** (verify by inspecting `~/.logwork.settings`).
- [ ] Pick a target path that already exists → message says so, opens existing file, persists the entered keys.
- [ ] Generated files (Month and Year) open cleanly in the main screen with no parser errors and zero entries reported.
- [ ] `[q]` quits

### Main Screen
- [ ] Header shows filename, days, entry count, total hours in Willow Green
- [ ] Entries listed with correct dates, key paths/tags, Jira issues, hours, descriptions
- [ ] Entries with `[N]h` token shown; entries without hidden by default
- [ ] Selected row shows `▶` green left-accent
- [ ] Unmapped entries show red `!` accent and `?` in Jira column
- [ ] `↑`/`↓` navigates correctly

### Skip
- [ ] `[s]` grays out the selected entry
- [ ] Second `[s]` un-grays it (toggle)
- [ ] Entry edited to `0h` or `0m` is automatically grayed

### Edit Entry (`[e]`)
- [ ] Modal opens with current hours and description pre-filled
- [ ] Invalid hours format shows error notification, does not dismiss
- [ ] Valid hours update is written to `.todo` file immediately
- [ ] Description change with `auto_write_description=always` writes to `.todo` file
- [ ] Description change with `auto_write_description=never` does NOT write to file
- [ ] Setting `0h` grays out the entry in main screen

### Issue Select (`[m]`)
- [ ] Modal opens with key path / tag in header
- [ ] Issues list loads from Jira (requires configured credentials)
- [ ] Top suggested issues marked with ★
- [ ] Typing filters list by key or summary
- [ ] Enter on a list item saves mapping and closes modal
- [ ] Typing an issue key directly and pressing Enter saves and closes
- [ ] `[esc]` dismisses without mapping

### Settings (`[S]`)
- [ ] All five sections shown
- [ ] API token field is masked
- [ ] Reveal button toggles masking
- [ ] Entering new token and saving stores it in Windows Credential Manager
- [ ] Token is NOT present in `~/.logwork.settings` file
- [ ] Changing mapping mode and saving is reflected on next parse

### Logging (`[enter]`)
- [ ] All unmapped entries prompted one by one before confirmation
- [ ] Confirmation screen shows entry list and total hours
- [ ] `[y]` starts logging
- [ ] `[n]` returns to main screen without logging
- [ ] Each logged entry shows green `✓` with issue key and hours
- [ ] Each failed entry shows red `✗` with error
- [ ] After logging, logged tasks marked `✔ @done(...)` in `.todo` file
- [ ] Summary shows correct Logged/Skipped/Failed counts
- [ ] `[q]` returns to main screen

### CLI Parameters
- [ ] `logwork 2026-04-01` shows only entries for that date
- [ ] `logwork --days 7` limits to last 7 days
- [ ] `logwork --depth 2` limits key path depth
- [ ] `logwork --all` shows all entries including those without hours
- [ ] `logwork --file path/to/other.todo` uses specified file

### Security
- [ ] `cat ~/.logwork.settings` does not show the API token
- [ ] Windows Credential Manager shows "logwork" entry after token saved
