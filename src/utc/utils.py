from datetime import datetime, timezone
from typing import Optional
import dateparser
from zoneinfo import ZoneInfo


def parse_time(time_str: str, user_timezone: str) -> Optional[str]:
    """Parse human-readable time string to UTC ISO 8601 format."""

    if time_str.endswith('Z') or '+' in time_str or time_str.count('-') > 2:
        try:
            dt = datetime.fromisoformat(time_str.replace('Z', '+00:00'))
            return dt.astimezone(timezone.utc).isoformat().replace('+00:00', 'Z')
        except ValueError:
            pass

    settings = {
        'TIMEZONE': user_timezone,
        'RETURN_AS_TIMEZONE_AWARE': True,
        'TO_TIMEZONE': 'UTC'
    }

    parsed = dateparser.parse(time_str, settings=settings)

    if parsed:
        return parsed.isoformat().replace('+00:00', 'Z')

    return None


def format_time(utc_time_str: str, user_timezone: str) -> str:
    """Convert UTC ISO 8601 string to user timezone for display."""
    dt = datetime.fromisoformat(utc_time_str.replace('Z', '+00:00'))
    local_dt = dt.astimezone(ZoneInfo(user_timezone))
    return local_dt.strftime('%Y-%m-%d %H:%M:%S')


def format_duration(start: str, end: Optional[str] = None) -> tuple[str, float]:
    """Calculate duration between start and end times.

    Returns (formatted_string, hours_decimal)
    """
    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))

    if end:
        end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
    else:
        end_dt = datetime.now(timezone.utc)

    delta = end_dt - start_dt
    total_seconds = delta.total_seconds()
    hours = int(total_seconds // 3600)
    minutes = int((total_seconds % 3600) // 60)

    formatted = f"{hours}h {minutes}m"
    hours_decimal = total_seconds / 3600

    return formatted, hours_decimal


def validate_time_order(start: str, end: str) -> bool:
    """Ensure end time is after start time."""
    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
    end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
    return end_dt > start_dt
