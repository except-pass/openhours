"""Schedule evaluation engine implementing the Schedule DSL spec v0.3.

This engine evaluates rules in order with "last matching wins" semantics.
"""

import sys
from datetime import datetime, date, time, timedelta
from typing import Optional, List, Dict, Iterator, Tuple
from calendar import monthrange

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore

from .ir import (
    ScheduleIR,
    RuleIR,
    ScopeIR,
    WeekdaysScope,
    DateScope,
    DateRangeScope,
    NthWeekdayScope,
    HolidaySetScope,
    NamedHolidayScope,
    TimeWindow,
)
from .holidays_provider import HolidayProvider, get_default_provider
from .tzutil import normalize_datetime


class ScheduleEngine:
    """Engine for evaluating schedule rules and querying state.

    Implements the canonical semantics from Schedule DSL spec v0.3:
    - Rules evaluated in order
    - Last matching rule wins
    - Default state if no rule matches
    - Timezone-aware evaluation
    """

    def __init__(
        self,
        schedule: ScheduleIR,
        holiday_provider: Optional[HolidayProvider] = None,
    ):
        """Initialize the schedule engine.

        Args:
            schedule: Schedule IR to evaluate
            holiday_provider: Optional custom holiday provider
        """
        self.schedule = schedule
        self.tz = ZoneInfo(schedule.timezone)
        self.holiday_provider = holiday_provider or get_default_provider()

        # Cache for holiday dates by year
        self._holiday_cache: Dict[Tuple[str, int], List[date]] = {}

    def as_of(self, when: datetime, tz: Optional[ZoneInfo] = None) -> str:
        """Return the effective state at a given datetime.

        Args:
            when: Datetime to query
            tz: Optional timezone (defaults to schedule timezone)

        Returns:
            State name (e.g., "open", "closed")
        """
        # Normalize to schedule timezone
        local_dt = normalize_datetime(when, tz or self.tz)

        # Evaluate rules in order; last matching rule wins
        matched_state = None

        for rule in self.schedule.rules:
            if self._rule_matches(rule, local_dt):
                matched_state = rule.state

        # If no rule matched, use default or first declared state
        if matched_state is None:
            if self.schedule.default_state is not None:
                matched_state = self.schedule.default_state
            else:
                matched_state = self.schedule.states[0]

        return matched_state

    def next_change(
        self,
        when: datetime,
        horizon_days: int = 365,
        tz: Optional[ZoneInfo] = None,
    ) -> Optional[Dict[str, any]]:
        """Find the next state change after the given datetime.

        Args:
            when: Starting datetime
            horizon_days: Maximum days to look ahead
            tz: Optional timezone

        Returns:
            Dict with keys: 'at' (datetime), 'from' (state), 'to' (state)
            or None if no change within horizon
        """
        local_dt = normalize_datetime(when, tz or self.tz)
        current_state = self.as_of(local_dt)

        # Collect potential change points
        end_dt = local_dt + timedelta(days=horizon_days)
        boundaries = self._collect_boundaries(local_dt, end_dt)

        # Find first boundary where state changes
        for boundary_dt in sorted(boundaries):
            if boundary_dt <= local_dt:
                continue

            new_state = self.as_of(boundary_dt)
            if new_state != current_state:
                return {
                    "at": boundary_dt,
                    "from": current_state,
                    "to": new_state,
                }

        return None

    def prev_change(
        self,
        when: datetime,
        horizon_days: int = 365,
        tz: Optional[ZoneInfo] = None,
    ) -> Optional[Dict[str, any]]:
        """Find the previous state change before the given datetime.

        Args:
            when: Starting datetime
            horizon_days: Maximum days to look back
            tz: Optional timezone

        Returns:
            Dict with keys: 'at', 'from', 'to' or None
        """
        local_dt = normalize_datetime(when, tz or self.tz)
        current_state = self.as_of(local_dt)

        # Collect boundaries going backward
        start_dt = local_dt - timedelta(days=horizon_days)
        boundaries = self._collect_boundaries(start_dt, local_dt)

        # Find last boundary before when where state changed
        for boundary_dt in sorted(boundaries, reverse=True):
            if boundary_dt >= local_dt:
                continue

            new_state = self.as_of(boundary_dt)
            prev_state = self.as_of(boundary_dt - timedelta(microseconds=1))

            if new_state != prev_state:
                return {
                    "at": boundary_dt,
                    "from": prev_state,
                    "to": new_state,
                }

        return None

    def window_at(
        self, when: datetime, tz: Optional[ZoneInfo] = None
    ) -> Dict[str, any]:
        """Return the continuous interval containing the given datetime.

        Args:
            when: Datetime to query
            tz: Optional timezone

        Returns:
            Dict with keys: 'state', 'start' (datetime), 'end' (datetime)
        """
        local_dt = normalize_datetime(when, tz or self.tz)
        state = self.as_of(local_dt)

        # Find previous change
        prev = self.prev_change(local_dt)
        start = prev["at"] if prev else local_dt - timedelta(days=365)

        # Find next change
        next_ch = self.next_change(local_dt)
        end = next_ch["at"] if next_ch else local_dt + timedelta(days=365)

        return {
            "state": state,
            "start": start,
            "end": end,
        }

    def list_changes(
        self,
        start: datetime,
        end: datetime,
        limit: int = 10000,
        tz: Optional[ZoneInfo] = None,
    ) -> List[Dict[str, any]]:
        """List all state changes within a date range.

        Args:
            start: Range start
            end: Range end
            limit: Maximum number of changes to return
            tz: Optional timezone

        Returns:
            List of change dicts with keys: 'at', 'from', 'to'
        """
        local_start = normalize_datetime(start, tz or self.tz)
        local_end = normalize_datetime(end, tz or self.tz)

        # Collect all boundaries in range
        boundaries = self._collect_boundaries(local_start, local_end)

        # Evaluate state at each boundary
        changes = []
        prev_state = self.as_of(local_start)

        for boundary_dt in sorted(boundaries):
            if boundary_dt < local_start or boundary_dt >= local_end:
                continue

            new_state = self.as_of(boundary_dt)
            if new_state != prev_state:
                changes.append({
                    "at": boundary_dt,
                    "from": prev_state,
                    "to": new_state,
                })
                prev_state = new_state

                if len(changes) >= limit:
                    break

        return changes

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
        local_start = normalize_datetime(start, tz or self.tz)
        local_end = normalize_datetime(end, tz or self.tz)

        # Parse step
        step_delta = self._parse_step(step)

        # Collect all change points in range
        changes = self.list_changes(local_start, local_end)
        change_times = {ch["at"] for ch in changes}

        # Generate timeline
        current = local_start
        while current < local_end:
            state = self.as_of(current)
            yield {"at": current, "state": state}

            # Also yield any change points between current and next step
            next_step = min(current + step_delta, local_end)
            for change_time in sorted(change_times):
                if current < change_time < next_step:
                    yield {"at": change_time, "state": self.as_of(change_time)}

            current = next_step

    def explain(
        self, when: datetime, tz: Optional[ZoneInfo] = None
    ) -> Dict[str, any]:
        """Explain why a particular state applies at a given time.

        Args:
            when: Datetime to explain
            tz: Optional timezone

        Returns:
            Dict with keys: 'state', 'matched_rule_index', 'matched_rule', 'chain'
        """
        local_dt = normalize_datetime(when, tz or self.tz)

        # Evaluate all rules and track which ones matched
        chain = []
        matched_index = None

        for i, rule in enumerate(self.schedule.rules):
            matched = self._rule_matches(rule, local_dt)
            chain.append({"index": i, "matched": matched})
            if matched:
                matched_index = i

        # Determine final state
        if matched_index is not None:
            state = self.schedule.rules[matched_index].state
            matched_rule = self.schedule.rules[matched_index].to_dict()
        else:
            state = (
                self.schedule.default_state
                if self.schedule.default_state
                else self.schedule.states[0]
            )
            matched_rule = None

        return {
            "state": state,
            "matched_rule_index": matched_index,
            "matched_rule": matched_rule,
            "chain": chain,
        }

    def _rule_matches(self, rule: RuleIR, dt: datetime) -> bool:
        """Check if a rule matches a given datetime.

        Args:
            rule: Rule to evaluate
            dt: Datetime to check (must be timezone-aware)

        Returns:
            True if the rule matches, False otherwise
        """
        # Check scope
        if not self._scope_matches(rule.scope, dt):
            return False

        # Check time window if present
        if rule.window is not None:
            local_time = dt.time()
            # Handle wrapping windows (end <= start, e.g., 18:00 to 00:00)
            if rule.window.end <= rule.window.start:
                # Wrapping window: matches if time >= start OR time < end
                if not (local_time >= rule.window.start or local_time < rule.window.end):
                    return False
            else:
                # Normal same-day window: matches if start <= time < end
                if not (rule.window.start <= local_time < rule.window.end):
                    return False

        return True

    def _scope_matches(self, scope: ScopeIR, dt: datetime) -> bool:
        """Check if a scope matches a given datetime."""
        if isinstance(scope, WeekdaysScope):
            weekday_map = {0: "MO", 1: "TU", 2: "WE", 3: "TH", 4: "FR", 5: "SA", 6: "SU"}
            weekday = weekday_map[dt.weekday()]
            return weekday in scope.days

        elif isinstance(scope, DateScope):
            return dt.date() == scope.date

        elif isinstance(scope, DateRangeScope):
            return scope.start <= dt.date() <= scope.end

        elif isinstance(scope, NthWeekdayScope):
            return self._matches_nth_weekday(scope, dt)

        elif isinstance(scope, HolidaySetScope):
            return self._matches_holiday_set(scope, dt)

        elif isinstance(scope, NamedHolidayScope):
            return self._matches_named_holiday(scope, dt)

        return False

    def _matches_nth_weekday(self, scope: NthWeekdayScope, dt: datetime) -> bool:
        """Check if datetime matches Nth weekday pattern."""
        # Check month constraint
        if scope.months is not None and dt.month not in scope.months:
            return False

        # Check weekday
        weekday_map = {0: "MO", 1: "TU", 2: "WE", 3: "TH", 4: "FR", 5: "SA", 6: "SU"}
        if weekday_map[dt.weekday()] != scope.weekday:
            return False

        # Calculate which occurrence this is
        occurrence = (dt.day - 1) // 7 + 1

        # Handle "last" (-1)
        if scope.ordinal == -1:
            # Check if this is the last occurrence in the month
            days_in_month = monthrange(dt.year, dt.month)[1]
            last_occurrence = (days_in_month - dt.day) < 7
            return last_occurrence
        else:
            return occurrence == scope.ordinal

    def _matches_holiday_set(self, scope: HolidaySetScope, dt: datetime) -> bool:
        """Check if datetime matches any holiday in a set."""
        try:
            holiday_names = self.holiday_provider.set(scope.id)
        except ValueError:
            return False

        for holiday_name in holiday_names:
            if self._matches_named_holiday_id(holiday_name, dt):
                return True

        return False

    def _matches_named_holiday(self, scope: NamedHolidayScope, dt: datetime) -> bool:
        """Check if datetime matches a named holiday."""
        return self._matches_named_holiday_id(scope.id, dt)

    def _matches_named_holiday_id(self, holiday_id: str, dt: datetime) -> bool:
        """Check if datetime matches a holiday by ID."""
        cache_key = (holiday_id, dt.year)

        if cache_key not in self._holiday_cache:
            try:
                dates = self.holiday_provider.dates(holiday_id, dt.year, self.tz)
                self._holiday_cache[cache_key] = dates
            except ValueError:
                self._holiday_cache[cache_key] = []

        return dt.date() in self._holiday_cache[cache_key]

    def _collect_boundaries(
        self, start: datetime, end: datetime
    ) -> List[datetime]:
        """Collect all potential state change boundaries in a date range."""
        boundaries = []

        # Walk through each day
        current_date = start.date()
        end_date = end.date()

        while current_date <= end_date:
            # For each rule, generate boundaries
            for rule in self.schedule.rules:
                rule_boundaries = self._rule_boundaries(rule, current_date)
                boundaries.extend(rule_boundaries)

            current_date += timedelta(days=1)

        return boundaries

    def _rule_boundaries(self, rule: RuleIR, d: date) -> List[datetime]:
        """Generate boundary datetimes for a rule on a specific date."""
        boundaries = []

        # Check if scope matches this date
        test_dt = datetime.combine(d, time(12, 0), tzinfo=self.tz)
        if not self._scope_matches(rule.scope, test_dt):
            return boundaries

        # If rule has a time window, generate boundaries
        if rule.window is not None:
            start_dt = datetime.combine(d, rule.window.start, tzinfo=self.tz)
            end_dt = datetime.combine(d, rule.window.end, tzinfo=self.tz)
            boundaries.extend([start_dt, end_dt])
        else:
            # All-day rule: boundaries at midnight
            start_dt = datetime.combine(d, time(0, 0), tzinfo=self.tz)
            end_dt = datetime.combine(d + timedelta(days=1), time(0, 0), tzinfo=self.tz)
            boundaries.extend([start_dt, end_dt])

        return boundaries

    def _parse_step(self, step: str) -> timedelta:
        """Parse step string to timedelta."""
        import re

        match = re.match(r"(\d+)([mhd])", step)
        if not match:
            raise ValueError(f"Invalid step format: {step}")

        value = int(match.group(1))
        unit = match.group(2)

        if unit == "m":
            return timedelta(minutes=value)
        elif unit == "h":
            return timedelta(hours=value)
        elif unit == "d":
            return timedelta(days=value)
        else:
            raise ValueError(f"Invalid step unit: {unit}")
