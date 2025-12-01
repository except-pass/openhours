"""OpenHours: Schedule DSL & Engine — A comprehensive library for managing schedules.

This library provides two APIs:

1. **Legacy API (OpenHours)**: Simple open/closed schedules with JSON configuration
2. **Schedule DSL API (Schedule)**: Full Schedule DSL engine (spec v0.3) with:
   - Human-readable DSL parsing
   - Multiple states (not just open/closed)
   - Ordered rules with "last matching wins"
   - Holiday support via pluggable providers
   - Timezone-aware evaluation
   - Advanced queries (as_of, next_change, window_at, timeline, explain)
   - ICS export with EXDATE mode for holidays
   - Text rendering (compact, weekly, monthly formats)

Example usage (Schedule DSL):
    >>> from openhours import Schedule
    >>> from datetime import datetime
    >>>
    >>> dsl = '''
    ... schedule for open and closed:
    ... - open on weekdays from 8am to 6pm
    ... - closed on US holidays
    ... - closed otherwise
    ... '''
    >>> schedule = Schedule.from_dsl(dsl, "America/New_York")
    >>>
    >>> dt = datetime(2025, 7, 2, 9, 0)  # Wednesday 9am
    >>> schedule.as_of(dt)
    'open'
    >>> schedule.next_change(dt)
    {'at': datetime(..., 18, 0), 'from': 'open', 'to': 'closed'}

Example usage (Legacy OpenHours):
    >>> from openhours import OpenHours
    >>> from datetime import datetime
    >>>
    >>> schedule = OpenHours.from_json({
    ...     "version": "1",
    ...     "timezone": "America/New_York",
    ...     "weekly": [
    ...         {"weekdays": ["MO", "TU", "WE", "TH", "FR"], "start": "09:00", "end": "17:00"}
    ...     ],
    ...     "one_off_open": [],
    ...     "closures": []
    ... })
    >>>
    >>> dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm
    >>> schedule.is_open(dt)
    True
"""

import sys
import json
from datetime import datetime
from typing import Optional, Iterable

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore

from .model import ScheduleData, WeeklyWindow, OneOffOpen, Closure
from .engine import IntervalEngine
from .constants import DateTimeInterval
from .errors import (
    OpenHoursError,
    InvalidWeekdayError,
    InvalidTimeFormatError,
    InvalidTimezoneError,
    InvalidIntervalError,
    InvalidSchemaError,
)

# Import new Schedule DSL API
from .schedule import Schedule
from .ir import ScheduleIR
from .holidays_provider import HolidayProvider, get_default_provider, set_default_provider
from .ics_export import ICSExportOptions

__version__ = "2.0.0"
__all__ = [
    # Legacy open/closed API (backward compatibility)
    "OpenHours",
    "OpenHoursError",
    "InvalidWeekdayError",
    "InvalidTimeFormatError",
    "InvalidTimezoneError",
    "InvalidIntervalError",
    "InvalidSchemaError",
    # New Schedule DSL API (spec v0.3)
    "Schedule",
    "ScheduleIR",
    "HolidayProvider",
    "ICSExportOptions",
]


class OpenHours:
    """Main class for managing and querying open/closed schedules.

    This class provides a high-level API for working with schedules that define
    when an entity is "open" or "closed". All datetimes are timezone-aware.

    Attributes:
        tz: ZoneInfo object for the schedule's timezone.
    """

    def __init__(self, schedule: ScheduleData, lookahead_days: int = 365):
        """Initialize an OpenHours instance.

        Args:
            schedule: Schedule data.
            lookahead_days: Maximum number of days to look ahead for next_open/close queries.
        """
        self._schedule = schedule
        self._engine = IntervalEngine(schedule, lookahead_days)

    @classmethod
    def from_json(cls, data: dict) -> "OpenHours":
        """Create an OpenHours instance from a JSON-compatible dictionary.

        Args:
            data: Dictionary with schedule data (see JSON schema in docs).

        Returns:
            OpenHours instance.

        Raises:
            InvalidSchemaError: If the JSON schema is invalid.
            InvalidTimezoneError: If the timezone is invalid.
            InvalidWeekdayError: If a weekday is invalid.
            InvalidTimeFormatError: If a time format is invalid.

        Example:
            >>> schedule = OpenHours.from_json({
            ...     "version": "1",
            ...     "timezone": "America/New_York",
            ...     "weekly": [
            ...         {"weekdays": ["MO", "TU"], "start": "09:00", "end": "17:00"}
            ...     ],
            ...     "one_off_open": [],
            ...     "closures": ["2025-11-27"]
            ... })
        """
        schedule = ScheduleData.from_dict(data)
        return cls(schedule)

    def to_json(self) -> dict:
        """Convert the schedule to a JSON-compatible dictionary.

        Returns:
            Dictionary with schedule data.

        Example:
            >>> data = schedule.to_json()
            >>> print(json.dumps(data, indent=2))
        """
        return self._schedule.to_dict()

    @classmethod
    def from_ics(cls, ics_text: str) -> "OpenHours":
        """Create an OpenHours instance from ICS (iCalendar) format.

        Args:
            ics_text: ICS file content as string.

        Returns:
            OpenHours instance.

        Raises:
            OpenHoursError: If icalendar package is not installed or parsing fails.

        Note:
            Requires the 'icalendar' package: pip install icalendar
        """
        from .ics import import_from_ics
        schedule = import_from_ics(ics_text)
        return cls(schedule)

    def to_ics(self, name: str = "Open Hours") -> str:
        """Export the schedule to ICS (iCalendar) format.

        Args:
            name: Calendar name.

        Returns:
            ICS file content as string.

        Raises:
            OpenHoursError: If icalendar package is not installed.

        Note:
            Requires the 'icalendar' package: pip install icalendar
        """
        from .ics import export_to_ics
        return export_to_ics(self._schedule, name)

    @property
    def tz(self) -> ZoneInfo:
        """Get the schedule's timezone.

        Returns:
            ZoneInfo object for the schedule timezone.
        """
        return self._schedule.get_timezone()

    def is_open(self, dt: datetime) -> bool:
        """Check if the schedule is open at a given datetime.

        Args:
            dt: Datetime to check (naive datetimes are interpreted as local schedule time).

        Returns:
            True if open at the given datetime, False otherwise.

        Example:
            >>> dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm
            >>> schedule.is_open(dt)
            True
        """
        return self._engine.is_open(dt)

    def next_open(self, dt: datetime) -> Optional[datetime]:
        """Find the next open instant after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next open datetime (timezone-aware), or None if no open time within lookahead period.

        Example:
            >>> dt = datetime(2025, 11, 10, 18, 0)  # Monday 6pm (closed)
            >>> schedule.next_open(dt)
            datetime.datetime(2025, 11, 11, 9, 0, 0, tzinfo=zoneinfo.ZoneInfo('America/New_York'))
        """
        return self._engine.next_open(dt)

    def next_close(self, dt: datetime) -> Optional[datetime]:
        """Find the next close instant after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next close datetime (timezone-aware), or None if no close within lookahead period.

        Example:
            >>> dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm (open)
            >>> schedule.next_close(dt)
            datetime.datetime(2025, 11, 10, 17, 0, 0, tzinfo=zoneinfo.ZoneInfo('America/New_York'))
        """
        return self._engine.next_close(dt)

    def next_change(self, dt: datetime) -> Optional[datetime]:
        """Find the next state change (open<->closed) after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next state change datetime (timezone-aware), or None if no change within search window.

        Example:
            >>> dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm (open)
            >>> schedule.next_change(dt)  # Returns next close time
            datetime.datetime(2025, 11, 10, 17, 0, 0, tzinfo=zoneinfo.ZoneInfo('America/New_York'))
        """
        return self._engine.next_change(dt)

    def open_intervals(
        self, start: datetime, end: datetime
    ) -> Iterable[DateTimeInterval]:
        """Generate open intervals within a date range.

        Args:
            start: Range start (naive or aware).
            end: Range end (naive or aware).

        Yields:
            Tuples of (start_dt, end_dt) for each open interval, clipped to [start, end).

        Example:
            >>> start = datetime(2025, 11, 10, 0, 0)
            >>> end = datetime(2025, 11, 11, 0, 0)
            >>> list(schedule.open_intervals(start, end))
            [(datetime.datetime(2025, 11, 10, 9, 0, 0, tzinfo=...),
              datetime.datetime(2025, 11, 10, 17, 0, 0, tzinfo=...))]
        """
        return self._engine.open_intervals(start, end)

    def closed_intervals(
        self, start: datetime, end: datetime
    ) -> Iterable[DateTimeInterval]:
        """Generate closed intervals within a date range.

        Args:
            start: Range start (naive or aware).
            end: Range end (naive or aware).

        Yields:
            Tuples of (start_dt, end_dt) for each closed interval.

        Example:
            >>> start = datetime(2025, 11, 10, 0, 0)
            >>> end = datetime(2025, 11, 11, 0, 0)
            >>> list(schedule.closed_intervals(start, end))
            [(datetime.datetime(2025, 11, 10, 0, 0, 0, tzinfo=...),
              datetime.datetime(2025, 11, 10, 9, 0, 0, tzinfo=...)),
             (datetime.datetime(2025, 11, 10, 17, 0, 0, tzinfo=...),
              datetime.datetime(2025, 11, 11, 0, 0, 0, tzinfo=...))]
        """
        return self._engine.closed_intervals(start, end)

    def add_weekly(self, weekdays: list[str], start_hhmm: str, end_hhmm: str) -> None:
        """Add a weekly recurring window to the schedule.

        Args:
            weekdays: List of ISO weekday abbreviations (MO, TU, WE, TH, FR, SA, SU).
            start_hhmm: Start time in HH:MM format.
            end_hhmm: End time in HH:MM format (if <= start, treated as overnight).

        Raises:
            InvalidWeekdayError: If a weekday is invalid.
            InvalidTimeFormatError: If time format is invalid.

        Example:
            >>> schedule.add_weekly(["SA"], "10:00", "14:00")
        """
        window = WeeklyWindow(weekdays=weekdays, start=start_hhmm, end=end_hhmm)
        self._schedule.weekly.append(window)
        self._engine._cache.clear()  # Clear cache after mutation

    def add_one_off_open(self, start: datetime, end: datetime) -> None:
        """Add a one-time open interval to the schedule.

        Args:
            start: Start datetime (naive or aware).
            end: End datetime (naive or aware).

        Raises:
            InvalidIntervalError: If start >= end.

        Example:
            >>> from datetime import datetime
            >>> schedule.add_one_off_open(
            ...     datetime(2025, 11, 10, 12, 0),
            ...     datetime(2025, 11, 10, 15, 0)
            ... )
        """
        # Normalize to schedule timezone
        if start.tzinfo is None:
            start = start.replace(tzinfo=self.tz)
        if end.tzinfo is None:
            end = end.replace(tzinfo=self.tz)

        one_off = OneOffOpen(start=start, end=end)
        self._schedule.one_off_open.append(one_off)
        self._engine._cache.clear()  # Clear cache after mutation

    def add_closure(self, when: datetime | str) -> None:
        """Add a closure to the schedule.

        Args:
            when: Either a datetime (instant closure) or date string 'YYYY-MM-DD' (all-day closure).

        Example:
            >>> schedule.add_closure("2025-11-27")  # All-day closure
            >>> schedule.add_closure(datetime(2025, 12, 24, 13, 0))  # Closure at 1pm
        """
        if isinstance(when, str):
            closure = Closure.from_str(when, self.tz)
        elif isinstance(when, datetime):
            if when.tzinfo is None:
                when = when.replace(tzinfo=self.tz)
            closure = Closure(value=when)
        else:
            raise TypeError("when must be datetime or string")

        self._schedule.closures.append(closure)
        self._engine._cache.clear()  # Clear cache after mutation
