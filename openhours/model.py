"""Data models and JSON parsing for the OpenHours library."""

from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional, Union

if True:  # For proper import ordering
    import sys
    if sys.version_info >= (3, 9):
        from zoneinfo import ZoneInfo
    else:
        try:
            from backports.zoneinfo import ZoneInfo  # type: ignore
        except ImportError:
            from pytz import timezone as ZoneInfo  # type: ignore

from .errors import (
    InvalidWeekdayError,
    InvalidIntervalError,
    InvalidSchemaError,
)
from .constants import VALID_WEEKDAYS, SCHEMA_VERSION
from .tzutil import parse_time, parse_datetime, parse_date, get_timezone


@dataclass
class WeeklyWindow:
    """Represents a recurring weekly time window.

    Attributes:
        weekdays: List of ISO weekday abbreviations (MO, TU, WE, TH, FR, SA, SU).
        start: Start time (HH:MM format).
        end: End time (HH:MM format). If <= start, treated as overnight window.
    """

    weekdays: list[str]
    start: str
    end: str

    def __post_init__(self) -> None:
        """Validate weekdays and time format."""
        # Validate weekdays
        for wd in self.weekdays:
            if wd not in VALID_WEEKDAYS:
                raise InvalidWeekdayError(wd, VALID_WEEKDAYS)

        # Validate time format (let InvalidTimeFormatError propagate)
        parse_time(self.start)
        parse_time(self.end)

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "weekdays": self.weekdays,
            "start": self.start,
            "end": self.end,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "WeeklyWindow":
        """Create from dictionary representation.

        Args:
            data: Dictionary with 'weekdays', 'start', 'end' keys.

        Returns:
            WeeklyWindow instance.

        Raises:
            InvalidSchemaError: If required keys are missing or invalid.
        """
        try:
            return cls(
                weekdays=data["weekdays"],
                start=data["start"],
                end=data["end"],
            )
        except KeyError as e:
            raise InvalidSchemaError(f"Missing required field in weekly window: {e}")


@dataclass
class OneOffOpen:
    """Represents a one-time open interval.

    Attributes:
        start: Start datetime (timezone-aware or will be localized).
        end: End datetime (timezone-aware or will be localized).
    """

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        """Validate that start < end."""
        if self.start >= self.end:
            raise InvalidIntervalError(
                self.start,
                self.end,
                "One-off open interval must have start < end"
            )

    def to_dict(self) -> dict:
        """Convert to dictionary representation."""
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: dict, tz: ZoneInfo) -> "OneOffOpen":
        """Create from dictionary representation.

        Args:
            data: Dictionary with 'start' and 'end' keys (ISO datetime strings).
            tz: Timezone to use for localization if datetime is naive.

        Returns:
            OneOffOpen instance.

        Raises:
            InvalidSchemaError: If required keys are missing or invalid.
        """
        try:
            start = parse_datetime(data["start"])
            end = parse_datetime(data["end"])

            # Localize to schedule timezone if naive
            if start.tzinfo is None:
                start = start.replace(tzinfo=tz)
            if end.tzinfo is None:
                end = end.replace(tzinfo=tz)

            return cls(start=start, end=end)
        except KeyError as e:
            raise InvalidSchemaError(f"Missing required field in one_off_open: {e}")
        except ValueError as e:
            raise InvalidSchemaError(f"Invalid datetime in one_off_open: {e}")


@dataclass
class Closure:
    """Represents a closure (exception to open hours).

    Can be either:
    - A full-day closure (date only)
    - A closure starting at a specific instant (datetime)

    Attributes:
        value: Either a date (for all-day closure) or datetime (for instant closure).
    """

    value: Union[date, datetime]

    def to_dict(self) -> str:
        """Convert to string representation (ISO format)."""
        if isinstance(self.value, datetime):
            return self.value.isoformat()
        else:
            return self.value.isoformat()

    @classmethod
    def from_str(cls, closure_str: str, tz: ZoneInfo) -> "Closure":
        """Create from string representation.

        Args:
            closure_str: ISO date or datetime string.
            tz: Timezone to use for localization if datetime is naive.

        Returns:
            Closure instance.

        Raises:
            InvalidSchemaError: If the string format is invalid.
        """
        try:
            # Check if string contains time information (has 'T' or space and colon)
            # If not, parse as date-only
            if 'T' not in closure_str and (':' not in closure_str or ' ' not in closure_str):
                # Date-only format (YYYY-MM-DD)
                d = parse_date(closure_str)
                return cls(value=d)
            else:
                # DateTime format
                dt = parse_datetime(closure_str)
                # Localize to schedule timezone if naive
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=tz)
                return cls(value=dt)
        except ValueError as e:
            raise InvalidSchemaError(f"Invalid closure format: {closure_str}. {e}")


@dataclass
class ScheduleData:
    """Internal representation of schedule data.

    Attributes:
        timezone: IANA timezone name.
        weekly: List of weekly recurring windows.
        one_off_open: List of one-time open intervals.
        closures: List of closures (date or datetime).
        notes: Optional free-text notes.
    """

    timezone: str
    weekly: list[WeeklyWindow] = field(default_factory=list)
    one_off_open: list[OneOffOpen] = field(default_factory=list)
    closures: list[Closure] = field(default_factory=list)
    notes: Optional[str] = None

    def get_timezone(self) -> ZoneInfo:
        """Get ZoneInfo object for the schedule timezone.

        Returns:
            ZoneInfo for the schedule timezone.

        Raises:
            InvalidTimezoneError: If timezone is invalid.
        """
        return get_timezone(self.timezone)

    def to_dict(self) -> dict:
        """Convert to dictionary representation (JSON-serializable).

        Returns:
            Dictionary with 'version', 'timezone', and schedule data.
        """
        result: dict = {
            "version": SCHEMA_VERSION,
            "timezone": self.timezone,
            "weekly": [w.to_dict() for w in self.weekly],
            "one_off_open": [o.to_dict() for o in self.one_off_open],
            "closures": [c.to_dict() for c in self.closures],
        }
        if self.notes is not None:
            result["notes"] = self.notes
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "ScheduleData":
        """Create from dictionary representation.

        Args:
            data: Dictionary with schedule data (from JSON).

        Returns:
            ScheduleData instance.

        Raises:
            InvalidSchemaError: If schema is invalid.
        """
        # Validate version
        version = data.get("version")
        if version != SCHEMA_VERSION:
            raise InvalidSchemaError(
                f"Unsupported schema version: {version}. Expected: {SCHEMA_VERSION}"
            )

        # Validate required fields
        if "timezone" not in data:
            raise InvalidSchemaError("Missing required field: timezone")

        timezone_str = data["timezone"]
        tz = get_timezone(timezone_str)

        # Parse weekly windows
        weekly = [
            WeeklyWindow.from_dict(w)
            for w in data.get("weekly", [])
        ]

        # Parse one-off opens
        one_off_open = [
            OneOffOpen.from_dict(o, tz)
            for o in data.get("one_off_open", [])
        ]

        # Parse closures
        closures = [
            Closure.from_str(c, tz)
            for c in data.get("closures", [])
        ]

        notes = data.get("notes")

        return cls(
            timezone=timezone_str,
            weekly=weekly,
            one_off_open=one_off_open,
            closures=closures,
            notes=notes,
        )
