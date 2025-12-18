import sys
import click
from datetime import datetime, timezone
from typing import Optional
from tabulate import tabulate

from .db import Database
from .config import Config
from .utils import parse_time, format_time, format_duration, validate_time_order


def get_db_and_config():
    db = Database()
    config = Config(db)
    return db, config


def error(message: str):
    click.echo(f"✗ Error: {message}", err=True)
    sys.exit(1)


def success(message: str):
    click.echo(f"✓ {message}")


@click.group()
@click.version_option(version="0.1.0", prog_name="utc")
def main():
    """UTC - Universal Time Counter

    A lightweight CLI tool for tracking work hours with rate and currency conversion.
    """
    pass


@main.command()
@click.argument("description", required=False)
@click.option("--at", "at_time", help="Backdate start time (e.g., '9am', '2 hours ago')")
@click.option("--rate", type=float, help="Override default hourly rate")
@click.option("--currency", help="Override default currency")
def start(description: Optional[str], at_time: Optional[str], rate: Optional[float], currency: Optional[str]):
    """Start tracking time."""
    db, config = get_db_and_config()

    running = db.get_running_entry()
    if running:
        start_display = format_time(running["start_time"], config.get_timezone())
        duration, _ = format_duration(running["start_time"])
        error(
            f"Timer already running\n"
            f"  ID: {running['id']}\n"
            f"  Started: {start_display} ({duration} ago)\n"
            f"  Description: {running['description'] or '(no description)'}\n\n"
            f"Options:\n"
            f"  1. Stop current timer: utc stop\n"
            f"  2. Stop at specific time: utc stop --at <time>\n"
            f"  3. Cancel current timer: utc cancel"
        )

    user_tz = config.get_timezone()

    if at_time:
        start_time = parse_time(at_time, user_tz)
        if not start_time:
            error(
                f'Could not parse time "{at_time}"\n\n'
                f"Valid formats:\n"
                f'  - ISO 8601: "2025-12-18 14:30:00"\n'
                f'  - Human-readable: "2 hours ago", "yesterday 5pm", "last monday 9am"\n'
                f'  - Relative: "now", "today"'
            )
    else:
        start_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    if rate is None:
        rate = config.get_default_rate()
    if currency is None:
        currency = config.get_default_currency()

    entry_id = db.insert_entry(start_time, description, rate, currency)

    start_display = format_time(start_time, user_tz)
    success(f"Started tracking at {start_display} (ID: {entry_id})")
    if description:
        click.echo(f"Description: {description}")


@main.command()
@click.option("--at", "at_time", help="Backdate stop time (e.g., '5pm', '1 hour ago')")
def stop(at_time: Optional[str]):
    """Stop the currently running timer."""
    db, config = get_db_and_config()

    running = db.get_running_entry()
    if not running:
        error(
            "No timer is currently running\n\n"
            "Start tracking with: utc start [description]"
        )

    user_tz = config.get_timezone()

    if at_time:
        end_time = parse_time(at_time, user_tz)
        if not end_time:
            error(
                f'Could not parse time "{at_time}"\n\n'
                f"Valid formats:\n"
                f'  - ISO 8601: "2025-12-18 14:30:00"\n'
                f'  - Human-readable: "2 hours ago", "5pm", "17:30"\n'
                f'  - Relative: "now"'
            )
    else:
        end_time = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    if not validate_time_order(running["start_time"], end_time):
        start_display = format_time(running["start_time"], user_tz)
        end_display = format_time(end_time, user_tz)
        error(
            f"End time must be after start time\n"
            f"  Start: {start_display}\n"
            f"  End:   {end_display}"
        )

    overlap = db.check_overlap(running["start_time"], end_time, exclude_id=running["id"])
    if overlap:
        overlap_start = format_time(overlap["start_time"], user_tz)
        overlap_end = format_time(overlap["end_time"], user_tz) if overlap["end_time"] else "running"
        error(
            f"Entry overlaps with existing entry:\n"
            f"  ID: {overlap['id']}\n"
            f"  Time: {overlap_start} - {overlap_end}\n"
            f"  Description: {overlap['description'] or '(no description)'}\n\n"
            f"Suggestions:\n"
            f"  1. Amend the conflicting entry: utc edit {overlap['id']} --end <time>\n"
            f"  2. Delete the conflicting entry: utc delete {overlap['id']}\n"
            f"  3. Adjust your stop time with: utc stop --at <time>"
        )

    db.update_entry(running["id"], end_time=end_time)

    duration, hours = format_duration(running["start_time"], end_time)
    end_display = format_time(end_time, user_tz)

    success(f"Stopped at {end_display} (Duration: {duration})")

    if running["rate"]:
        earnings = hours * running["rate"]
        currency = running["currency"] or "USD"
        click.echo(f"Earnings: {earnings:.2f} {currency}")


@main.command()
def status():
    """Show current tracking status."""
    db, config = get_db_and_config()
    user_tz = config.get_timezone()

    running = db.get_running_entry()

    if running:
        start_display = format_time(running["start_time"], user_tz)
        duration, hours = format_duration(running["start_time"])

        click.echo(f"● Timer running for {duration}")
        click.echo(f"Started: {start_display}")
        if running["description"]:
            click.echo(f"Description: {running['description']}")
        if running["rate"]:
            earnings = hours * running["rate"]
            currency = running["currency"] or "USD"
            click.echo(f"Current earnings: {earnings:.2f} {currency}")
    else:
        entries = db.list_entries(limit=1)
        if entries:
            last = entries[0]
            start_display = format_time(last["start_time"], user_tz)
            end_display = format_time(last["end_time"], user_tz) if last["end_time"] else "running"
            duration, _ = format_duration(last["start_time"], last["end_time"])

            click.echo("◯ No timer running")
            click.echo(f"Last entry: {start_display} - {end_display} ({duration})")
            if last["description"]:
                click.echo(f"Description: {last['description']}")
        else:
            click.echo("◯ No timer running")
            click.echo("No entries yet. Start tracking with: utc start")


@main.command()
def cancel():
    """Cancel/discard the currently running timer."""
    db, config = get_db_and_config()

    running = db.get_running_entry()
    if not running:
        error("No timer is currently running")

    user_tz = config.get_timezone()
    start_display = format_time(running["start_time"], user_tz)

    if click.confirm(f"Cancel timer started at {start_display}?"):
        db.delete_entry(running["id"])
        success("Timer cancelled")
    else:
        click.echo("Aborted")


@main.command()
@click.option("--limit", type=int, default=10, help="Number of entries to show")
@click.option("--since", help="Show entries after this time")
@click.option("--to", help="Show entries before this time")
@click.option("--format", "output_format", type=click.Choice(["table", "json", "markdown"]), default="table")
def list(limit: int, since: Optional[str], to: Optional[str], output_format: str):
    """List recent time entries."""
    db, config = get_db_and_config()
    user_tz = config.get_timezone()

    since_utc = None
    to_utc = None

    if since:
        since_utc = parse_time(since, user_tz)
        if not since_utc:
            error(f'Could not parse time "{since}"')

    if to:
        to_utc = parse_time(to, user_tz)
        if not to_utc:
            error(f'Could not parse time "{to}"')

    entries = db.list_entries(limit=limit, since=since_utc, to=to_utc)

    if not entries:
        click.echo("No entries found")
        return

    if output_format == "json":
        import json
        data = []
        for entry in entries:
            duration_formatted, duration_hours = format_duration(
                entry["start_time"], entry["end_time"]
            )
            data.append({
                "id": entry["id"],
                "start_time": entry["start_time"],
                "end_time": entry["end_time"],
                "duration_hours": duration_hours if entry["end_time"] else None,
                "description": entry["description"],
                "rate": entry["rate"],
                "currency": entry["currency"],
                "earnings": entry["rate"] * duration_hours if entry["rate"] and entry["end_time"] else None
            })
        click.echo(json.dumps(data, indent=2))
        return

    rows = []
    total_hours = 0
    total_earnings = 0

    for entry in entries:
        start_display = format_time(entry["start_time"], user_tz)
        end_display = format_time(entry["end_time"], user_tz) if entry["end_time"] else "-"
        duration_formatted, duration_hours = format_duration(entry["start_time"], entry["end_time"])

        earnings = None
        if entry["rate"] and entry["end_time"]:
            earnings = entry["rate"] * duration_hours
            total_earnings += earnings

        if entry["end_time"]:
            total_hours += duration_hours

        rows.append([
            entry["id"],
            start_display,
            end_display,
            duration_formatted,
            entry["description"] or "",
            f"{entry['rate']:.2f}" if entry["rate"] else "",
            entry["currency"] or "",
            f"{earnings:.2f}" if earnings else "(running)" if not entry["end_time"] else ""
        ])

    headers = ["ID", "Start", "End", "Duration", "Description", "Rate", "Currency", "Earnings"]

    if output_format == "markdown":
        click.echo(tabulate(rows, headers=headers, tablefmt="github"))
    else:
        click.echo(tabulate(rows, headers=headers, tablefmt="simple"))

    if total_hours > 0:
        total_duration_h = int(total_hours)
        total_duration_m = int((total_hours - total_duration_h) * 60)
        click.echo(f"\nTotal: {total_duration_h}h {total_duration_m}m")
        if total_earnings > 0:
            currency = entries[0]["currency"] or "USD"
            click.echo(f"Total Earnings: {total_earnings:.2f} {currency}")


@main.command()
@click.argument("entry_id", type=int)
@click.option("--start", help="Change start time")
@click.option("--end", help="Change end time")
@click.option("--description", help="Change description")
@click.option("--rate", type=float, help="Change rate")
@click.option("--currency", help="Change currency")
def edit(entry_id: int, start: Optional[str], end: Optional[str], description: Optional[str], rate: Optional[float], currency: Optional[str]):
    """Edit an existing entry."""
    db, config = get_db_and_config()
    user_tz = config.get_timezone()

    entry = db.get_entry(entry_id)
    if not entry:
        error(f"Entry {entry_id} not found")

    start_utc = None
    end_utc = None

    if start:
        start_utc = parse_time(start, user_tz)
        if not start_utc:
            error(f'Could not parse start time "{start}"')
    else:
        start_utc = entry["start_time"]

    if end:
        end_utc = parse_time(end, user_tz)
        if not end_utc:
            error(f'Could not parse end time "{end}"')
    else:
        end_utc = entry["end_time"]

    if start_utc and end_utc and not validate_time_order(start_utc, end_utc):
        error("End time must be after start time")

    if end_utc:
        overlap = db.check_overlap(start_utc, end_utc, exclude_id=entry_id)
        if overlap:
            overlap_start = format_time(overlap["start_time"], user_tz)
            overlap_end = format_time(overlap["end_time"], user_tz) if overlap["end_time"] else "running"
            error(
                f"Entry would overlap with:\n"
                f"  ID: {overlap['id']}\n"
                f"  Time: {overlap_start} - {overlap_end}\n"
                f"  Description: {overlap['description'] or '(no description)'}"
            )

    db.update_entry(
        entry_id,
        start_time=start_utc if start else None,
        end_time=end_utc if end else None,
        description=description,
        rate=rate,
        currency=currency
    )

    success(f"Updated entry {entry_id}")

    updated = db.get_entry(entry_id)
    start_display = format_time(updated["start_time"], user_tz)
    end_display = format_time(updated["end_time"], user_tz) if updated["end_time"] else "running"
    click.echo(f"Time: {start_display} - {end_display}")
    if updated["description"]:
        click.echo(f"Description: {updated['description']}")


@main.command()
@click.argument("entry_id", type=int)
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
def delete(entry_id: int, force: bool):
    """Delete an entry."""
    db, config = get_db_and_config()
    user_tz = config.get_timezone()

    entry = db.get_entry(entry_id)
    if not entry:
        error(f"Entry {entry_id} not found")

    start_display = format_time(entry["start_time"], user_tz)
    end_display = format_time(entry["end_time"], user_tz) if entry["end_time"] else "running"

    if not force:
        click.echo(f"Entry {entry_id}:")
        click.echo(f"  Time: {start_display} - {end_display}")
        if entry["description"]:
            click.echo(f"  Description: {entry['description']}")

        if not click.confirm("Delete this entry?"):
            click.echo("Aborted")
            return

    db.delete_entry(entry_id)
    success(f"Deleted entry {entry_id}")


@main.group()
def config():
    """Manage configuration."""
    pass


@config.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str):
    """Set a configuration value."""
    db, conf = get_db_and_config()

    if key == "rate":
        try:
            rate = float(value)
            conf.set_default_rate(rate)
            success(f"Set default rate to {rate}")
        except ValueError:
            error(f"Invalid rate: {value}")
    elif key == "currency":
        conf.set_default_currency(value)
        success(f"Set default currency to {value.upper()}")
    elif key == "timezone":
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(value)
            conf.set_timezone(value)
            success(f"Set timezone to {value}")
        except Exception:
            error(f"Invalid timezone: {value}")
    else:
        conf.set(key, value)
        success(f"Set {key} = {value}")


@config.command("get")
@click.argument("key")
def config_get(key: str):
    """Get a configuration value."""
    db, conf = get_db_and_config()
    value = conf.get(key)
    if value:
        click.echo(value)
    else:
        error(f"Configuration key '{key}' not found")


@config.command("list")
def config_list():
    """List all configuration."""
    db, conf = get_db_and_config()
    config_dict = conf.list_all()

    if not config_dict:
        click.echo("No configuration set")
        return

    rows = [[k, v] for k, v in sorted(config_dict.items())]
    click.echo(tabulate(rows, headers=["Key", "Value"], tablefmt="simple"))


@main.group()
def rate():
    """Manage default rate."""
    pass


@rate.command("set")
@click.argument("amount", type=float)
@click.option("--currency", help="Currency code")
def rate_set(amount: float, currency: Optional[str]):
    """Set default hourly rate."""
    db, conf = get_db_and_config()
    conf.set_default_rate(amount)
    success(f"Set default rate to {amount}")

    if currency:
        conf.set_default_currency(currency)
        success(f"Set default currency to {currency.upper()}")


@rate.command("show")
def rate_show():
    """Show current default rate."""
    db, conf = get_db_and_config()
    rate_val = conf.get_default_rate()
    currency = conf.get_default_currency()

    if rate_val:
        currency_display = currency or "USD"
        click.echo(f"Default Rate: {rate_val:.2f} {currency_display}/hour")
    else:
        click.echo("No default rate set")
        click.echo("Set with: utc rate set <amount>")


@main.group()
def migrate():
    """Manage database migrations."""
    pass


@migrate.command("up")
@click.option("--target", help="Migrate to specific version")
def migrate_up(target: Optional[str]):
    """Apply pending migrations."""
    from .migrations import MigrationRunner
    db, _ = get_db_and_config()
    runner = MigrationRunner(db.db_path)

    try:
        count = runner.migrate_up(target)
        if count == 0:
            click.echo("No pending migrations")
        else:
            success(f"Applied {count} migration(s)")
    except Exception as e:
        error(str(e))


@migrate.command("down")
@click.argument("target")
@click.option("--force", "-f", is_flag=True, help="Skip confirmation")
def migrate_down(target: str, force: bool):
    """Rollback migrations to target version."""
    from .migrations import MigrationRunner
    db, _ = get_db_and_config()
    runner = MigrationRunner(db.db_path)

    if not force:
        if not click.confirm(f"Rollback to version {target}?"):
            click.echo("Aborted")
            return

    try:
        count = runner.migrate_down(target)
        success(f"Rolled back {count} migration(s)")
    except Exception as e:
        error(str(e))


@migrate.command("status")
def migrate_status():
    """Show migration status."""
    from .migrations import MigrationRunner
    db, _ = get_db_and_config()
    runner = MigrationRunner(db.db_path)

    try:
        status = runner.status()

        if not status:
            click.echo("No migrations found")
            return

        rows = []
        for mig in status:
            applied = "Yes" if mig["applied"] else "No"
            applied_at = mig["applied_at"] if mig["applied"] else "-"
            rows.append([mig["version"], mig["description"], applied, applied_at])

        click.echo(tabulate(rows, headers=["Version", "Description", "Applied", "Applied At"], tablefmt="simple"))
    except Exception as e:
        error(str(e))


if __name__ == "__main__":
    main()
