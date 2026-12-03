"""UTC datetime helpers compatible with both SQLite and PostgreSQL."""

from datetime import datetime, timezone


def utcnow():
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def ensure_utc(dt):
    """Normalize a datetime to timezone-aware UTC for safe comparisons."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)
