"""Timezone utilities for the OpenHours library."""

import sys
from datetime import datetime, date, time
from typing import Union

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
else:
    try:
        from backports.zoneinfo import ZoneInfo, ZoneInfoNotFoundError  # type: ignore
    except ImportError:
        # Fallback to pytz if zoneinfo not available
        from pytz import timezone as ZoneInfo  # type: ignore
        ZoneInfoNotFoundError = Exception  # type: ignore

from .errors import InvalidTimezoneError


def get_timezone(tz_name: str) -> ZoneInfo:
    """Get a ZoneInfo object for the given timezone name.

    Args:
        tz_name: IANA timezone name (e.g., 'America/New_York').

    Returns:
        ZoneInfo object for the given timezone.

    Raises:
        InvalidTimezoneError: If the timezone name is invalid.
    """
    try:
        return ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, Exception):
        raise InvalidTimezoneError(tz_name)


def normalize_datetime(dt: datetime, tz: ZoneInfo) -> datetime:
    """Normalize a datetime to the given timezone.

    If the datetime is naive, it's interpreted as being in the given timezone.
    If it's aware, it's converted to the given timezone.

    Args:
        dt: Datetime to normalize.
        tz: Target timezone.

    Returns:
        Timezone-aware datetime in the target timezone.
    """
    if dt.tzinfo is None:
        # Naive datetime - interpret as local time in the given timezone
        return dt.replace(tzinfo=tz)
    else:
        # Aware datetime - convert to the given timezone
        return dt.astimezone(tz)


def localize_time(d: date, t: time, tz: ZoneInfo) -> datetime:
    """Combine a date and time into a timezone-aware datetime.

    Handles DST transitions:
    - Non-existent times (spring forward): Use fold=0 (shift forward)
    - Ambiguous times (fall back): Use fold=0 (first occurrence)

    Args:
        d: Date component.
        t: Time component (should be naive).
        tz: Timezone to localize to.

    Returns:
        Timezone-aware datetime.
    """
    # Combine date and time, then localize to timezone
    naive_dt = datetime.combine(d, t)
    return naive_dt.replace(tzinfo=tz)


def parse_time(time_str: str) -> time:
    """Parse a time string in HH:MM format.

    Also supports HH:MM:SS and special value '24:00' (converted to 23:59:59.999999).

    Args:
        time_str: Time string to parse.

    Returns:
        Time object.

    Raises:
        InvalidTimeFormatError: If the time string is invalid.
    """
    from .errors import InvalidTimeFormatError

    # Handle special case of 24:00
    if time_str == "24:00":
        return time(23, 59, 59, 999999)

    parts = time_str.split(":")
    if len(parts) < 2 or len(parts) > 3:
        raise InvalidTimeFormatError(time_str)

    try:
        hour = int(parts[0])
        minute = int(parts[1])
        second = int(parts[2]) if len(parts) == 3 else 0

        if not (0 <= hour <= 23):
            raise InvalidTimeFormatError(time_str, "Hour must be 0-23")
        if not (0 <= minute <= 59):
            raise InvalidTimeFormatError(time_str, "Minute must be 0-59")
        if not (0 <= second <= 59):
            raise InvalidTimeFormatError(time_str, "Second must be 0-59")

        return time(hour, minute, second)
    except (ValueError, IndexError) as e:
        raise InvalidTimeFormatError(time_str, str(e))


def parse_datetime(dt_str: str) -> datetime:
    """Parse an ISO 8601 datetime string.

    Args:
        dt_str: ISO 8601 datetime string.

    Returns:
        Datetime object (aware if offset provided in string, naive otherwise).

    Raises:
        ValueError: If the datetime string is invalid.
    """
    # Use fromisoformat for Python 3.7+
    try:
        return datetime.fromisoformat(dt_str)
    except ValueError as e:
        raise ValueError(f"Invalid datetime format: {dt_str}") from e


def parse_date(date_str: str) -> date:
    """Parse an ISO 8601 date string (YYYY-MM-DD).

    Args:
        date_str: ISO 8601 date string.

    Returns:
        Date object.

    Raises:
        ValueError: If the date string is invalid.
    """
    try:
        return date.fromisoformat(date_str)
    except ValueError as e:
        raise ValueError(f"Invalid date format: {date_str}") from e
