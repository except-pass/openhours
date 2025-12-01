"""Interval generation and query engine for the OpenHours library."""

import sys
from datetime import datetime, date, time, timedelta
from typing import Optional, Iterable

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore

from .model import ScheduleData, WeeklyWindow, OneOffOpen, Closure
from .constants import DateTimeInterval
from .tzutil import parse_time, localize_time, normalize_datetime


class IntervalEngine:
    """Engine for generating and querying open/closed intervals."""

    def __init__(self, schedule: ScheduleData, lookahead_days: int = 365):
        """Initialize the interval engine.

        Args:
            schedule: Schedule data to evaluate.
            lookahead_days: Maximum number of days to look ahead for next_open/close.
        """
        self.schedule = schedule
        self.tz = schedule.get_timezone()
        self.lookahead_days = lookahead_days
        self._cache: dict[date, list[DateTimeInterval]] = {}

    def is_open(self, dt: datetime) -> bool:
        """Check if the schedule is open at a given datetime.

        Args:
            dt: Datetime to check (naive or aware).

        Returns:
            True if open at the given datetime, False otherwise.
        """
        # Normalize to schedule timezone
        local_dt = normalize_datetime(dt, self.tz)

        # Generate intervals for the date and adjacent dates (for overnight windows)
        intervals = self._get_intervals_around_date(local_dt.date())

        # Check membership
        return any(start <= local_dt < end for start, end in intervals)

    def next_open(self, dt: datetime) -> Optional[datetime]:
        """Find the next open instant after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next open datetime, or None if no open time within lookahead period.
        """
        local_dt = normalize_datetime(dt, self.tz)

        # If already open, find the next close and then next open after that
        if self.is_open(local_dt):
            next_close_dt = self.next_close(local_dt)
            if next_close_dt is None:
                return None
            local_dt = next_close_dt

        # Search for next open
        end_date = local_dt.date() + timedelta(days=self.lookahead_days)
        current_date = local_dt.date()

        while current_date <= end_date:
            intervals = self._get_intervals_for_date(current_date)
            for start, end in intervals:
                if start > local_dt:
                    return start
            current_date += timedelta(days=1)

        return None

    def next_close(self, dt: datetime) -> Optional[datetime]:
        """Find the next close instant after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next close datetime, or None if no close within lookahead period.
        """
        local_dt = normalize_datetime(dt, self.tz)

        # If currently closed, find next open and then next close after that
        if not self.is_open(local_dt):
            next_open_dt = self.next_open(local_dt)
            if next_open_dt is None:
                return None
            local_dt = next_open_dt

        # Search for next close
        end_date = local_dt.date() + timedelta(days=self.lookahead_days)
        current_date = local_dt.date()

        while current_date <= end_date:
            intervals = self._get_intervals_for_date(current_date)
            for start, end in intervals:
                if start <= local_dt < end:
                    return end
            current_date += timedelta(days=1)

        return None

    def next_change(self, dt: datetime) -> Optional[datetime]:
        """Find the next state change (open<->closed) after the given datetime.

        Args:
            dt: Starting datetime (naive or aware).

        Returns:
            Next state change datetime, or None if no change within lookahead period.
        """
        local_dt = normalize_datetime(dt, self.tz)
        current_state = self.is_open(local_dt)

        # Collect all boundaries (starts and ends) ahead
        end_date = local_dt.date() + timedelta(days=14)  # Use 14 days for next_change
        current_date = local_dt.date()

        boundaries: list[datetime] = []
        while current_date <= end_date:
            intervals = self._get_intervals_for_date(current_date)
            for start, end in intervals:
                if start > local_dt:
                    boundaries.append(start)
                if end > local_dt:
                    boundaries.append(end)
            current_date += timedelta(days=1)

        # Sort boundaries
        boundaries.sort()

        # Find first boundary where state changes
        for boundary in boundaries:
            if self.is_open(boundary) != current_state:
                return boundary

        return None

    def open_intervals(
        self, start: datetime, end: datetime
    ) -> Iterable[DateTimeInterval]:
        """Generate open intervals within a date range.

        Args:
            start: Range start (naive or aware).
            end: Range end (naive or aware).

        Yields:
            Tuples of (start_dt, end_dt) for each open interval, clipped to [start, end).
        """
        local_start = normalize_datetime(start, self.tz)
        local_end = normalize_datetime(end, self.tz)

        # Walk day by day
        current_date = local_start.date() - timedelta(days=1)  # Include previous day for overnight
        end_date = local_end.date() + timedelta(days=1)

        all_intervals: list[DateTimeInterval] = []
        while current_date <= end_date:
            intervals = self._get_intervals_for_date(current_date)
            all_intervals.extend(intervals)
            current_date += timedelta(days=1)

        # Merge overlapping intervals
        merged = self._merge_intervals(all_intervals)

        # Clip to [start, end) and yield
        for interval_start, interval_end in merged:
            # Clip to range
            clipped_start = max(interval_start, local_start)
            clipped_end = min(interval_end, local_end)
            if clipped_start < clipped_end:
                yield (clipped_start, clipped_end)

    def closed_intervals(
        self, start: datetime, end: datetime
    ) -> Iterable[DateTimeInterval]:
        """Generate closed intervals within a date range.

        Args:
            start: Range start (naive or aware).
            end: Range end (naive or aware).

        Yields:
            Tuples of (start_dt, end_dt) for each closed interval.
        """
        local_start = normalize_datetime(start, self.tz)
        local_end = normalize_datetime(end, self.tz)

        # Get all open intervals
        open_list = list(self.open_intervals(local_start, local_end))

        # Generate closed intervals as gaps between open intervals
        if not open_list:
            # Entirely closed
            yield (local_start, local_end)
            return

        # Sort by start time
        open_list.sort()

        # Check if there's a closed interval before the first open
        if open_list[0][0] > local_start:
            yield (local_start, open_list[0][0])

        # Check gaps between consecutive open intervals
        for i in range(len(open_list) - 1):
            gap_start = open_list[i][1]
            gap_end = open_list[i + 1][0]
            if gap_start < gap_end:
                yield (gap_start, gap_end)

        # Check if there's a closed interval after the last open
        if open_list[-1][1] < local_end:
            yield (open_list[-1][1], local_end)

    def _get_intervals_around_date(self, d: date) -> list[DateTimeInterval]:
        """Get intervals for a date and adjacent dates (for overnight windows).

        Args:
            d: Date to query.

        Returns:
            List of (start, end) datetime tuples.
        """
        intervals: list[DateTimeInterval] = []
        for offset in [-1, 0, 1]:
            intervals.extend(self._get_intervals_for_date(d + timedelta(days=offset)))
        return intervals

    def _get_intervals_for_date(self, d: date) -> list[DateTimeInterval]:
        """Generate all open intervals for a specific date.

        Applies weekly windows, one-off opens, and closures.

        Args:
            d: Date to generate intervals for.

        Returns:
            List of (start, end) datetime tuples (sorted, non-overlapping after merging).
        """
        # Check cache
        if d in self._cache:
            return self._cache[d]

        intervals: list[DateTimeInterval] = []

        # Generate intervals from weekly windows
        weekday_name = self._get_weekday_name(d)
        for window in self.schedule.weekly:
            if weekday_name in window.weekdays:
                intervals.extend(self._expand_weekly_window(d, window))

        # Add one-off open intervals that intersect this date
        for one_off in self.schedule.one_off_open:
            if one_off.start.date() == d or one_off.end.date() == d:
                intervals.append((one_off.start, one_off.end))

        # Apply closures
        intervals = self._apply_closures(d, intervals)

        # Merge overlapping intervals
        intervals = self._merge_intervals(intervals)

        # Cache and return
        self._cache[d] = intervals
        return intervals

    def _get_weekday_name(self, d: date) -> str:
        """Get ISO weekday abbreviation for a date.

        Args:
            d: Date.

        Returns:
            Weekday abbreviation (MO, TU, WE, TH, FR, SA, SU).
        """
        weekday_map = {
            0: "MO",
            1: "TU",
            2: "WE",
            3: "TH",
            4: "FR",
            5: "SA",
            6: "SU",
        }
        return weekday_map[d.weekday()]

    def _expand_weekly_window(
        self, d: date, window: WeeklyWindow
    ) -> list[DateTimeInterval]:
        """Expand a weekly window for a specific date.

        Handles overnight windows by splitting across midnight.

        Args:
            d: Date to expand for.
            window: Weekly window definition.

        Returns:
            List of (start, end) datetime tuples.
        """
        start_time = parse_time(window.start)
        end_time = parse_time(window.end)

        # Check for 24:00 end time (represented as 23:59:59.999999)
        # If end is 24:00, extend to next day's midnight
        is_24_hour = (end_time == time(23, 59, 59, 999999))

        # Check if overnight window (end <= start)
        if end_time <= start_time:
            # Split into two intervals that are adjacent (will be merged)
            intervals: list[DateTimeInterval] = []

            # Interval 1: [d@start, (d+1)@00:00) - extends to midnight (exclusive)
            start_dt = localize_time(d, start_time, self.tz)
            next_day = d + timedelta(days=1)
            midnight = localize_time(next_day, time(0, 0, 0), self.tz)
            intervals.append((start_dt, midnight))

            # Interval 2: [(d+1)@00:00, (d+1)@end]
            end_dt = localize_time(next_day, end_time, self.tz)
            intervals.append((midnight, end_dt))

            return intervals
        else:
            # Normal same-day window
            start_dt = localize_time(d, start_time, self.tz)
            # Handle 24:00 end time by extending to next day's midnight
            if is_24_hour:
                next_day = d + timedelta(days=1)
                end_dt = localize_time(next_day, time(0, 0, 0), self.tz)
            else:
                end_dt = localize_time(d, end_time, self.tz)
            return [(start_dt, end_dt)]

    def _apply_closures(
        self, d: date, intervals: list[DateTimeInterval]
    ) -> list[DateTimeInterval]:
        """Apply closures to a list of intervals for a specific date.

        Args:
            d: Date being processed.
            intervals: List of open intervals.

        Returns:
            List of intervals after applying closures.
        """
        result: list[DateTimeInterval] = []

        for start, end in intervals:
            interval_kept = True
            interval_start = start
            interval_end = end

            for closure in self.schedule.closures:
                if isinstance(closure.value, date) and not isinstance(
                    closure.value, datetime
                ):
                    # Full-day closure
                    if closure.value == d:
                        # This date is entirely closed
                        interval_kept = False
                        break
                elif isinstance(closure.value, datetime):
                    # Instant closure - clips intervals >= closure instant
                    closure_dt = closure.value
                    if closure_dt.tzinfo is None:
                        closure_dt = closure_dt.replace(tzinfo=self.tz)

                    # If closure is within this interval, clip it
                    if interval_start <= closure_dt < interval_end:
                        # Close from closure_dt onward
                        interval_end = closure_dt

            # Only keep interval if it wasn't fully closed and still has duration
            if interval_kept and interval_start < interval_end:
                result.append((interval_start, interval_end))

        return result

    def _merge_intervals(
        self, intervals: list[DateTimeInterval]
    ) -> list[DateTimeInterval]:
        """Merge overlapping or adjacent intervals.

        Args:
            intervals: List of (start, end) tuples.

        Returns:
            Sorted list of non-overlapping intervals.
        """
        if not intervals:
            return []

        # Sort by start time
        sorted_intervals = sorted(intervals, key=lambda x: x[0])

        merged: list[DateTimeInterval] = [sorted_intervals[0]]

        for current_start, current_end in sorted_intervals[1:]:
            last_start, last_end = merged[-1]

            # Check for overlap or adjacency
            if current_start <= last_end:
                # Merge by extending the end
                merged[-1] = (last_start, max(last_end, current_end))
            else:
                # No overlap, add as new interval
                merged.append((current_start, current_end))

        return merged
