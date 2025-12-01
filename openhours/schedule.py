"""Schedule DSL main interface implementing spec v0.3.

This module provides the primary user-facing API for the Schedule DSL engine.
"""

import sys
from datetime import datetime
from typing import Optional, List, Dict, Iterator

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore

from .ir import ScheduleIR
from .parser import parse_schedule
from .schedule_engine import ScheduleEngine
from .renderer import render_text
from .ics_export import export_schedule_to_ics, ICSExportOptions
from .holidays_provider import HolidayProvider, get_default_provider


class Schedule:
    """Main class for Schedule DSL (spec v0.3).

    Provides a complete implementation of the Schedule DSL specification including:
    - DSL parsing
    - Multi-state evaluation with last-matching-wins semantics
    - Holiday support via pluggable providers
    - Timezone-aware queries
    - ICS export with EXDATE mode
    - Text rendering in multiple formats
    """

    def __init__(
        self,
        schedule_ir: ScheduleIR,
        holiday_provider: Optional[HolidayProvider] = None,
    ):
        """Initialize a Schedule from ScheduleIR.

        Args:
            schedule_ir: Internal representation of the schedule
            holiday_provider: Optional custom holiday provider
        """
        self._ir = schedule_ir
        self._provider = holiday_provider or get_default_provider()
        self._engine = ScheduleEngine(schedule_ir, self._provider)

    @classmethod
    def from_dsl(
        cls,
        dsl_text: str,
        timezone: str,
        holiday_provider: Optional[HolidayProvider] = None,
    ) -> "Schedule":
        """Parse DSL text and create a Schedule.

        Args:
            dsl_text: Schedule DSL text
            timezone: IANA timezone name (e.g., "America/New_York")
            holiday_provider: Optional custom holiday provider

        Returns:
            Schedule instance

        Raises:
            ValueError: If parsing fails or validation errors occur

        Example:
            >>> dsl = '''
            ... schedule for open and closed:
            ... - open on weekdays from 8am to 6pm
            ... - closed on US holidays
            ... - closed otherwise
            ... '''
            >>> schedule = Schedule.from_dsl(dsl, "America/New_York")
        """
        schedule_ir = parse_schedule(dsl_text, timezone, holiday_provider)
        return cls(schedule_ir, holiday_provider)

    @classmethod
    def from_json(cls, data: dict) -> "Schedule":
        """Create Schedule from JSON-serialized IR.

        Args:
            data: Dictionary with serialized ScheduleIR

        Returns:
            Schedule instance
        """
        schedule_ir = ScheduleIR.from_dict(data)
        return cls(schedule_ir)

    def to_json(self) -> dict:
        """Export schedule to JSON format.

        Returns:
            Dictionary with serialized ScheduleIR
        """
        return self._ir.to_dict()

    # Query API (as specified in spec v0.3)

    def as_of(self, when: datetime, tz: Optional[ZoneInfo] = None) -> str:
        """Return the effective state at a given datetime.

        Args:
            when: Datetime to query (naive or aware)
            tz: Optional timezone (defaults to schedule timezone)

        Returns:
            State name (e.g., "open", "closed")

        Example:
            >>> dt = datetime(2025, 7, 2, 9, 0)  # Wed 9am
            >>> schedule.as_of(dt)
            'open'
        """
        return self._engine.as_of(when, tz)

    def next_change(
        self,
        when: datetime,
        horizon: int = 365,
        tz: Optional[ZoneInfo] = None,
    ) -> Optional[Dict[str, any]]:
        """Find the next state change after the given datetime.

        Args:
            when: Starting datetime
            horizon: Maximum days to look ahead
            tz: Optional timezone

        Returns:
            Dict with keys: 'at' (datetime), 'from' (state), 'to' (state)
            or None if no change within horizon

        Example:
            >>> dt = datetime(2025, 7, 2, 9, 0)  # Wed 9am, open
            >>> schedule.next_change(dt)
            {'at': datetime(2025, 7, 2, 18, 0, ...), 'from': 'open', 'to': 'closed'}
        """
        return self._engine.next_change(when, horizon, tz)

    def prev_change(
        self,
        when: datetime,
        horizon: int = 365,
        tz: Optional[ZoneInfo] = None,
    ) -> Optional[Dict[str, any]]:
        """Find the previous state change before the given datetime.

        Args:
            when: Starting datetime
            horizon: Maximum days to look back
            tz: Optional timezone

        Returns:
            Dict with keys: 'at', 'from', 'to' or None
        """
        return self._engine.prev_change(when, horizon, tz)

    def window_at(
        self, when: datetime, tz: Optional[ZoneInfo] = None
    ) -> Dict[str, any]:
        """Return the continuous interval containing the given datetime.

        Args:
            when: Datetime to query
            tz: Optional timezone

        Returns:
            Dict with keys: 'state', 'start' (datetime), 'end' (datetime)

        Example:
            >>> dt = datetime(2025, 7, 2, 9, 0)
            >>> schedule.window_at(dt)
            {'state': 'open', 'start': datetime(..., 8, 0), 'end': datetime(..., 18, 0)}
        """
        return self._engine.window_at(when, tz)

    def list_changes(
        self,
        start: datetime,
        end: datetime,
        limit: int = 10000,
        tz: Optional[ZoneInfo] = None,
    ) -> List[Dict[str, any]]:
        """List all state changes within a date range.

        Deterministic, exact change points, ordered by time.

        Args:
            start: Range start
            end: Range end
            limit: Maximum number of changes to return
            tz: Optional timezone

        Returns:
            List of change dicts with keys: 'at', 'from', 'to'
        """
        return self._engine.list_changes(start, end, limit, tz)

    def timeline(
        self,
        start: datetime,
        end: datetime,
        step: str = "15m",
        tz: Optional[ZoneInfo] = None,
    ) -> Iterator[Dict[str, any]]:
        """Sample states at regular intervals.

        MUST include exact change instants even if not aligned to step.

        Args:
            start: Range start
            end: Range end
            step: Step size (e.g., "15m", "1h", "1d")
            tz: Optional timezone

        Yields:
            Dicts with keys: 'at' (datetime), 'state' (str)
        """
        return self._engine.timeline(start, end, step, tz)

    def explain(
        self, when: datetime, tz: Optional[ZoneInfo] = None
    ) -> Dict[str, any]:
        """Explain why a particular state applies at a given time.

        Provides trace/diagnostics for debugging.

        Args:
            when: Datetime to explain
            tz: Optional timezone

        Returns:
            Dict with keys: 'state', 'matched_rule_index', 'matched_rule', 'chain'

        Example:
            >>> dt = datetime(2025, 7, 4, 11, 0)  # Independence Day
            >>> result = schedule.explain(dt)
            >>> result['state']
            'closed'
            >>> result['matched_rule']
            {'state': 'closed', 'scope': {'type': 'holiday_set', 'id': 'us holidays'}, ...}
        """
        return self._engine.explain(when, tz)

    # Rendering API

    def render_text(self, style: str = "compact") -> str:
        """Render schedule as human-readable text.

        Args:
            style: Rendering style ('compact', 'weekly', or 'monthly')

        Returns:
            Formatted text representation

        Example:
            >>> print(schedule.render_text('compact'))
            default: closed
            open: weekdays 08:00–18:00
            closed: US holidays (observed)
            timezone: America/New_York; precedence: last-rule-wins; holidays: python_holidays
        """
        return render_text(self._ir, style, self._provider)

    # ICS Export API

    def to_ical(self, options: Optional[ICSExportOptions] = None) -> str:
        """Export schedule to ICS (iCalendar) format.

        Args:
            options: Export options (mode, include_vtimezone, etc.)

        Returns:
            ICS file content as string

        Raises:
            ImportError: If icalendar package is not installed

        Example:
            >>> opts = ICSExportOptions(mode='exdate', expand_holidays_years=2)
            >>> ics_content = schedule.to_ical(opts)
            >>> with open('schedule.ics', 'w') as f:
            ...     f.write(ics_content)
        """
        return export_schedule_to_ics(self._ir, options, self._provider)

    # Properties

    @property
    def timezone(self) -> str:
        """Get the schedule's timezone (IANA name)."""
        return self._ir.timezone

    @property
    def states(self) -> List[str]:
        """Get the list of declared states."""
        return self._ir.states.copy()

    @property
    def default_state(self) -> Optional[str]:
        """Get the default state if defined."""
        return self._ir.default_state
