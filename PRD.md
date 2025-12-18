# PRD: UTC (Universal Time Counter)

**Version:** 0.1.0
**Date:** 2025-12-18
**Status:** Draft

## 1. Overview

UTC (Universal Time Counter) is a lightweight, stateless CLI tool for tracking work hours with built-in rate and currency conversion support. Designed for freelancers and contractors working across timezones who need simple, accurate time tracking with flexible reporting and export capabilities.

### 1.1 Goals

- **Simple**: No background processes, no servers, just a CLI that reads/writes to SQLite
- **Accurate**: Prevent overlapping entries, handle timezone-aware timestamps
- **Flexible**: Support multiple currencies, rates, and human-readable time inputs
- **Portable**: Single Python package, file-based database, easy to backup/share

### 1.2 Non-Goals (v0.1.0)

- Project/tag management (future consideration)
- TUI interface (maybe later)
- Real-time timer display in terminal
- Multi-user support
- Cloud sync

## 2. User Stories

### Core Workflows

**As a freelancer, I want to:**

1. Start tracking time with a simple command so I can quickly begin work
2. Stop tracking time when I'm done so my hours are recorded
3. See if a timer is currently running so I know my tracking status
4. View my recent time entries so I can verify my work log
5. Prevent overlapping entries so my data stays clean
6. Amend stop times when I forget to stop the timer
7. Edit or delete entries when I make mistakes
8. Set hourly rates so I can calculate earnings
9. Convert earnings to different currencies for invoicing
10. Export my time data as CSV/Excel for client reporting
11. Generate markdown reports for quick reviews

### Example Day-to-Day Usage

```bash
# Morning - start work
$ utc start "Client work - bug fixes"
✓ Started tracking at 2025-12-18 09:00:00 (ID: 1)

# Check status
$ utc status
● Timer running for 2h 15m
Started: 2025-12-18 09:00:00
Description: Client work - bug fixes

# Forgot to stop at lunch, amend it
$ utc stop --at "12:00"
✓ Stopped at 2025-12-18 12:00:00 (Duration: 3h 0m)

# Afternoon work
$ utc start "Client work - new feature"
$ utc stop
✓ Stopped at 2025-12-18 17:30:00 (Duration: 5h 30m)

# End of week - generate report
$ utc report --since "monday" --to "friday"
# Shows table with all entries, total hours, earnings

# Export for client
$ utc export --since "this month" --format xlsx --output december.xlsx
```

## 3. Technical Architecture

### 3.1 Technology Stack

- **Language**: Python 3.13.x
- **Database**: SQLite3 (file-based, no server needed)
- **CLI Framework**: `click` or `typer`
- **Date Parsing**: `dateparser` (human-readable time inputs)
- **Timezone**: `zoneinfo` (stdlib) or `pytz`
- **Export**: `pandas` (CSV/Excel), `tabulate` (tables)
- **Currency**: External API (e.g., exchangerate-api.com, cached locally)

### 3.2 Data Storage

**Location**: `~/.utc/data.db` (SQLite database)

**Schema**:

```sql
-- Time entries
CREATE TABLE entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    start_time TEXT NOT NULL,        -- ISO 8601 UTC: "2025-12-18T09:00:00Z"
    end_time TEXT,                    -- NULL if currently running
    description TEXT,
    rate REAL,                        -- Hourly rate (nullable, falls back to default)
    currency TEXT,                    -- Currency code (nullable, falls back to default)
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- Configuration
CREATE TABLE config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- Currency cache (to avoid API spam)
CREATE TABLE currency_rates (
    base_currency TEXT NOT NULL,
    target_currency TEXT NOT NULL,
    rate REAL NOT NULL,
    cached_at TEXT NOT NULL,         -- Date when cached
    PRIMARY KEY (base_currency, target_currency, cached_at)
);
```

**Config Keys**:
- `default_rate`: Default hourly rate (decimal)
- `default_currency`: Default currency code (e.g., "USD")
- `timezone`: User's timezone (e.g., "Asia/Jakarta")

### 3.3 Stateless Operation

Each command execution:
1. Opens SQLite connection
2. Reads current state (e.g., check for running timer)
3. Validates operation (e.g., prevent overlap)
4. Writes to database (transaction)
5. Closes connection
6. Outputs result to user

**"Running" state** = `SELECT * FROM entries WHERE end_time IS NULL ORDER BY start_time DESC LIMIT 1`

## 4. MVP Feature Specification

### 4.1 Core Commands

#### `utc start [DESCRIPTION]`

Start a new time entry.

**Options**:
- `--at TIME`: Backdate start time (default: now)
- `--rate AMOUNT`: Override default hourly rate
- `--currency CODE`: Override default currency

**Behavior**:
- Check for running entry (end_time IS NULL)
- If exists: Error with message: `"Timer already running (ID: X, started: Y). Stop it first with 'utc stop' or amend with 'utc stop --at <time>'"`
- If not: Insert new entry with start_time, description, rate, currency
- Output: Success message with ID and timestamp

**Examples**:
```bash
utc start "Client work"
utc start "Bug fixes" --at "9am"
utc start "Consultation" --rate 150 --currency USD
```

---

#### `utc stop`

Stop the currently running timer.

**Options**:
- `--at TIME`: Backdate stop time (default: now)

**Behavior**:
- Check for running entry
- If none: Error: `"No timer is currently running. Use 'utc start' to begin tracking."`
- If exists: Update end_time
- Validate: end_time must be after start_time
- Validate: No overlap with existing entries
- If overlap: Error with details and suggest using `--at` to fix
- Output: Success with duration and ID

**Examples**:
```bash
utc stop
utc stop --at "17:30"
utc stop --at "2 hours ago"
```

---

#### `utc status`

Show current tracking status.

**Behavior**:
- Check for running entry
- If running: Show start time, duration (calculated), description
- If not: Show last completed entry details

**Output Example**:
```
● Timer running for 2h 15m
Started: 2025-12-18 09:00:00
Description: Client work - bug fixes

◯ No timer running
Last entry: 2025-12-18 12:00:00 - 17:30:00 (5h 30m)
```

---

#### `utc list`

List recent time entries.

**Options**:
- `--limit N`: Number of entries to show (default: 10)
- `--since TIME`: Filter entries after this time
- `--to TIME`: Filter entries before this time
- `--format FORMAT`: Output format: table (default), json, markdown

**Output**: Table with columns: ID, Start, End, Duration, Description, Rate, Currency

**Examples**:
```bash
utc list
utc list --limit 20
utc list --since "last monday" --to "friday"
utc list --format json
```

---

#### `utc edit <ID>`

Edit an existing entry.

**Options**:
- `--start TIME`: Change start time
- `--end TIME`: Change end time
- `--description TEXT`: Change description
- `--rate AMOUNT`: Change rate
- `--currency CODE`: Change currency

**Behavior**:
- Find entry by ID
- Update specified fields
- Validate: No overlaps after edit
- If overlap: Error with details
- Output: Show updated entry

**Examples**:
```bash
utc edit 5 --end "18:00"
utc edit 5 --description "Updated description" --rate 100
utc edit 5 --start "2025-12-18 09:00" --end "2025-12-18 17:00"
```

---

#### `utc delete <ID>`

Delete an entry.

**Options**:
- `--force` or `-f`: Skip confirmation

**Behavior**:
- Find entry by ID
- Show entry details
- Prompt for confirmation (unless --force)
- Delete from database
- Output: Success message

**Examples**:
```bash
utc delete 5
utc delete 5 --force
```

---

#### `utc cancel`

Cancel/discard the currently running timer without saving.

**Behavior**:
- Check for running entry
- If none: Error
- If exists: Delete the entry entirely
- Output: Success message

**Example**:
```bash
utc cancel
```

---

### 4.2 Reporting Commands

#### `utc report`

Generate a summary report of time entries.

**Options**:
- `--since TIME`: Start of report period (default: start of current month)
- `--to TIME`: End of report period (default: now)
- `--format FORMAT`: table (default), markdown, json
- `--group-by GROUP`: day, week, month (optional)
- `--currency TARGET`: Convert all amounts to this currency

**Output**:
- Table/markdown with all entries in period
- Summary: Total hours, total earnings
- If --group-by: Subtotals per group

**Examples**:
```bash
utc report
utc report --since "last month" --to "last month end"
utc report --since "2025-12-01" --format markdown
utc report --group-by week --currency USD
```

---

#### `utc export`

Export time entries to file.

**Options**:
- `--since TIME`: Start of export period (required)
- `--to TIME`: End of export period (required)
- `--format FORMAT`: csv, xlsx, json (default: csv)
- `--output FILE`: Output filename (default: auto-generated)
- `--currency TARGET`: Convert all amounts to this currency

**Behavior**:
- Query entries in time range
- Calculate durations and earnings
- Convert currencies if specified
- Write to file in specified format
- Output: Success with filename

**Examples**:
```bash
utc export --since "this month" --to "today" --format xlsx
utc export --since "2025-12-01" --to "2025-12-31" --format csv --output december.csv
utc export --since "last month" --to "last month end" --currency USD --format xlsx
```

---

### 4.3 Configuration Commands

#### `utc config set <KEY> <VALUE>`

Set a configuration value.

**Keys**:
- `rate`: Default hourly rate
- `currency`: Default currency code (3-letter ISO)
- `timezone`: User's timezone (e.g., "Asia/Jakarta", "Europe/London")

**Examples**:
```bash
utc config set rate 75
utc config set currency GBP
utc config set timezone "Asia/Jakarta"
```

---

#### `utc config get <KEY>`

Get a configuration value.

**Example**:
```bash
utc config get rate
# Output: 75
```

---

#### `utc config list`

List all configuration.

**Output**: Table with key-value pairs

---

### 4.4 Rate & Currency Commands

#### `utc rate set <AMOUNT> [--currency CODE]`

Set default hourly rate.

**Example**:
```bash
utc rate set 75 --currency GBP
```

Equivalent to:
```bash
utc config set rate 75
utc config set currency GBP
```

---

#### `utc rate show`

Show current default rate and currency.

**Output**:
```
Default Rate: 75.00 GBP/hour
```

---

#### `utc currency convert <AMOUNT> <FROM> <TO> [--date DATE]`

Convert currency (utility command).

**Options**:
- `--date DATE`: Use historical rate for this date (default: today)

**Behavior**:
- Check cache for rate on specified date
- If not cached: Fetch from API and cache
- Perform conversion
- Output: Result

**Example**:
```bash
utc currency convert 1000 GBP USD
# Output: 1000 GBP = 1270.50 USD (rate: 1.2705, date: 2025-12-18)

utc currency convert 500 IDR USD --date "2025-12-01"
```

---

#### `utc currency update`

Fetch and update currency rates from API.

**Behavior**:
- Fetch current rates for configured currency
- Cache in database with today's date
- Output: Success message with updated currencies

---

## 5. Error Handling & Validation

### 5.1 Overlap Prevention

**Scenario**: User tries to start/stop creating an overlapping entry.

**Detection**:
```sql
SELECT COUNT(*) FROM entries
WHERE id != ?
  AND ((start_time <= ? AND end_time >= ?)
    OR (start_time <= ? AND end_time >= ?)
    OR (start_time >= ? AND end_time <= ?))
```

**Error Message**:
```
✗ Error: Entry overlaps with existing entry:
  ID: 42
  Time: 2025-12-18 14:00:00 - 18:00:00
  Description: Existing work session

Suggestions:
  1. Amend the conflicting entry: utc edit 42 --end "13:59"
  2. Delete the conflicting entry: utc delete 42
  3. Adjust your current entry time
```

### 5.2 Invalid Time Inputs

**Scenario**: User provides unparseable time.

**Error Message**:
```
✗ Error: Could not parse time "asdfgh"

Valid formats:
  - ISO 8601: "2025-12-18 14:30:00"
  - Human-readable: "2 hours ago", "yesterday 5pm", "last monday 9am"
  - Relative: "now", "today", "yesterday"
```

### 5.3 No Running Timer

**Scenario**: User tries `utc stop` with no running timer.

**Error Message**:
```
✗ Error: No timer is currently running

Start tracking with: utc start [description]
View recent entries: utc list
```

### 5.4 Timer Already Running

**Scenario**: User tries `utc start` while timer is running.

**Error Message**:
```
✗ Error: Timer already running
  ID: 15
  Started: 2025-12-18 09:00:00 (2h 30m ago)
  Description: Current work session

Options:
  1. Stop current timer: utc stop
  2. Stop at specific time: utc stop --at "11:00"
  3. Cancel current timer: utc cancel
```

## 6. Time & Timezone Handling

### 6.1 Storage Format

- **All timestamps stored in UTC** as ISO 8601 strings: `"2025-12-18T09:00:00Z"`
- **Display format**: Convert to user's configured timezone
- **Input parsing**: Accept times in user's timezone, convert to UTC before storing

### 6.2 User Timezone

- Configured via: `utc config set timezone "Asia/Jakarta"`
- Default: System timezone (from `time.tzname` or `zoneinfo`)
- Used for: Displaying times, parsing relative inputs

### 6.3 Human-Readable Parsing

Using `dateparser`:
- "2 hours ago" → UTC timestamp 2 hours before now
- "yesterday 5pm" → UTC timestamp for 5pm in user's timezone yesterday
- "2025-12-18 14:30" → UTC timestamp for 14:30 in user's timezone
- "2025-12-18T14:30:00Z" → Literal UTC timestamp (no conversion)

## 7. Currency Rate Handling

### 7.1 API Provider

Use **exchangerate-api.com** (free tier: 1500 requests/month):
- Endpoint: `https://api.exchangerate-api.com/v4/latest/{BASE}`
- Returns: JSON with rates for all currencies
- Caching: Store rates by date to minimize API calls

### 7.2 Cache Strategy

- **Check cache first**: If rate exists for (base, target, date), use it
- **Fetch if missing**: Only fetch if not in cache
- **Manual update**: `utc currency update` to force refresh
- **Cache expiry**: Rates cached per date (doesn't change once day is over)

### 7.3 Conversion in Reports

When generating reports with `--currency TARGET`:
1. For each entry, determine date from start_time
2. Get rate for (entry_currency, target_currency, date)
3. Convert: `earnings_target = (duration_hours * rate_entry) * conversion_rate`
4. Display all amounts in target currency

## 8. Output Formatting

### 8.1 Table Format (Default)

```
ID  Start                End                  Duration  Description          Rate      Currency  Earnings
──────────────────────────────────────────────────────────────────────────────────────────────────────────
15  2025-12-18 09:00:00  2025-12-18 12:00:00  3h 0m     Client work         75.00     GBP       225.00
16  2025-12-18 13:00:00  2025-12-18 17:30:00  4h 30m    Bug fixes           75.00     GBP       337.50
17  2025-12-18 18:00:00  -                    2h 15m    New feature         75.00     GBP       (running)
──────────────────────────────────────────────────────────────────────────────────────────────────────────
Total: 9h 45m                                                                         562.50 GBP
```

### 8.2 Markdown Format

```markdown
# Time Report
**Period**: 2025-12-18 to 2025-12-18
**Total Duration**: 9h 45m
**Total Earnings**: 562.50 GBP

| ID | Start | End | Duration | Description | Rate | Currency | Earnings |
|----|-------|-----|----------|-------------|------|----------|----------|
| 15 | 2025-12-18 09:00:00 | 2025-12-18 12:00:00 | 3h 0m | Client work | 75.00 | GBP | 225.00 |
| 16 | 2025-12-18 13:00:00 | 2025-12-18 17:30:00 | 4h 30m | Bug fixes | 75.00 | GBP | 337.50 |
```

### 8.3 JSON Format

```json
{
  "period": {
    "start": "2025-12-18T00:00:00Z",
    "end": "2025-12-18T23:59:59Z"
  },
  "entries": [
    {
      "id": 15,
      "start_time": "2025-12-18T09:00:00Z",
      "end_time": "2025-12-18T12:00:00Z",
      "duration_seconds": 10800,
      "duration_hours": 3.0,
      "description": "Client work",
      "rate": 75.0,
      "currency": "GBP",
      "earnings": 225.0
    }
  ],
  "summary": {
    "total_duration_seconds": 35100,
    "total_duration_hours": 9.75,
    "total_earnings": 562.5,
    "currency": "GBP"
  }
}
```

### 8.4 CSV/Excel Export

Columns:
- ID
- Start Time (ISO 8601)
- End Time (ISO 8601)
- Duration (hours, decimal)
- Duration (formatted, e.g., "3h 30m")
- Description
- Rate
- Currency
- Earnings

## 9. Development Phases

### Phase 1: Core Infrastructure (Week 1)
- [ ] Set up Python project structure (pyproject.toml, src layout)
- [ ] SQLite database schema and migration system
- [ ] CLI framework setup (click/typer)
- [ ] Basic config management (get/set/list)
- [ ] Database connection management

### Phase 2: Time Tracking (Week 1-2)
- [ ] `utc start` command with overlap detection
- [ ] `utc stop` command with validation
- [ ] `utc status` command
- [ ] `utc cancel` command
- [ ] Timezone handling (storage in UTC, display in user TZ)
- [ ] Human-readable date parsing with dateparser

### Phase 3: Entry Management (Week 2)
- [ ] `utc list` command with filtering
- [ ] `utc edit` command with validation
- [ ] `utc delete` command with confirmation
- [ ] Error handling and user-friendly messages

### Phase 4: Rates & Currency (Week 2-3)
- [ ] Rate configuration (`utc rate set/show`)
- [ ] Currency API integration
- [ ] Currency caching system
- [ ] `utc currency convert` utility
- [ ] `utc currency update` command

### Phase 5: Reporting & Export (Week 3)
- [ ] `utc report` command with grouping
- [ ] Table formatting (tabulate)
- [ ] Markdown formatting
- [ ] JSON output
- [ ] `utc export` command (CSV)
- [ ] Excel export (xlsx)
- [ ] Currency conversion in reports

### Phase 6: Polish & Testing (Week 4)
- [ ] Comprehensive error messages
- [ ] Input validation edge cases
- [ ] Unit tests for core logic
- [ ] Integration tests for CLI
- [ ] Documentation (README, usage examples)
- [ ] PyPI packaging

### Phase 7: Future Enhancements (Post-MVP)
- [ ] `utc add` for manual entry creation
- [ ] `utc resume` to continue last task
- [ ] Rounding options for reports (15min, 30min intervals)
- [ ] Summary statistics (`utc summary`)
- [ ] Quick shortcuts (`utc today`, `utc week`, `utc month`)
- [ ] Optional TUI with `utc ui` command
- [ ] Project/tag support (if needed)

## 10. Success Criteria

**MVP is complete when:**

1. User can start/stop time tracking without overlaps
2. User can view status and list entries
3. User can edit/delete entries safely
4. User can set rates and configure default currency
5. User can generate reports with currency conversion
6. User can export data to CSV and Excel
7. All date/time inputs accept human-readable formats
8. Timezone handling works correctly (Jakarta → UTC → Display)
9. Error messages are clear and actionable
10. Basic documentation exists (README with examples)

## 11. Open Questions

- [ ] Should we support multiple default rates? (e.g., different rates for different times of day/week)
- [ ] Do we need a "pause/resume" feature, or is start/stop sufficient?
- [ ] Should exports include raw timestamps or formatted strings?
- [ ] Do we need a way to "lock" entries to prevent editing after invoicing?
- [ ] Should we support multiple database files for different clients/projects?

## 12. Out of Scope (For Now)

- Real-time timer display (would require background process)
- Web interface
- Mobile apps
- Team/multi-user features
- Cloud sync
- Integrations with other tools (Jira, Toggl, etc.)
- Invoice generation (just export data, user creates invoice elsewhere)
- Automatic backups (user can manually copy ~/.utc/data.db)

---

**Next Steps**: Review PRD → Finalize architecture → Begin Phase 1 implementation
