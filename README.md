# UTC - Universal Time Counter

A lightweight, stateless CLI tool for tracking work hours with built-in rate and currency conversion support.

## Installation

### Using uv (recommended)

```bash
uv pip install -e .
```

### Using pip

```bash
pip install -e .
```

## Quick Start

```bash
# Set your default rate and currency
utc config set rate 75
utc config set currency GBP
utc config set timezone "Asia/Jakarta"

# Start tracking
utc start "Working on feature X"

# Check status
utc status

# Stop tracking
utc stop

# List recent entries
utc list

# View report
utc report --since "this week"
```

## Core Commands

### Time Tracking

- `utc start [DESCRIPTION]` - Start tracking time
  - `--at TIME` - Backdate start time
  - `--rate AMOUNT` - Override default rate
  - `--currency CODE` - Override default currency

- `utc stop` - Stop the running timer
  - `--at TIME` - Backdate stop time

- `utc status` - Show current tracking status

- `utc cancel` - Cancel/discard the running timer

### Entry Management

- `utc list` - List recent entries
  - `--limit N` - Number of entries (default: 10)
  - `--since TIME` - Filter from this time
  - `--to TIME` - Filter until this time
  - `--format FORMAT` - Output format (table, json, markdown)

- `utc edit <ID>` - Edit an entry
  - `--start TIME` - Change start time
  - `--end TIME` - Change end time
  - `--description TEXT` - Change description
  - `--rate AMOUNT` - Change rate
  - `--currency CODE` - Change currency

- `utc delete <ID>` - Delete an entry
  - `--force` / `-f` - Skip confirmation

### Configuration

- `utc config set <KEY> <VALUE>` - Set configuration
- `utc config get <KEY>` - Get configuration value
- `utc config list` - List all configuration

- `utc rate set <AMOUNT>` - Set default rate
  - `--currency CODE` - Set default currency
- `utc rate show` - Show current default rate

## Time Formats

UTC accepts flexible time inputs:

- ISO 8601: `"2025-12-18 14:30:00"`
- Human-readable: `"2 hours ago"`, `"yesterday 5pm"`, `"last monday 9am"`
- Relative: `"now"`, `"today"`, `"9am"`, `"17:30"`

## Examples

### Basic Workflow

```bash
# Morning
utc start "Client work - bug fixes"

# Forgot to stop at lunch, amend it
utc stop --at "12:00"

# Afternoon
utc start "Client work - new feature"
utc stop --at "5:30pm"

# View today's work
utc list --since today
```

### Editing Entries

```bash
# Fix a mistake in stop time
utc edit 5 --end "18:00"

# Update description and rate
utc edit 5 --description "Updated task" --rate 100

# Delete an entry
utc delete 5
```

### Reporting

```bash
# This week's report
utc report --since "last monday" --to "friday"

# Export to Excel
utc export --since "this month" --format xlsx --output december.xlsx

# JSON output for automation
utc list --format json --since "today"
```

## Database

Data is stored in `~/.utc/data.db` (SQLite).

To backup: `cp ~/.utc/data.db ~/backup/`

## Development

### Setup

```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv pip install -e ".[dev]"
```

### Running Tests

```bash
pytest
```

See [PRD.md](PRD.md) for full specification.

## License

MIT
