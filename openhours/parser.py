"""DSL parser for Schedule DSL using Lark.

This module parses the human-readable schedule DSL into the canonical IR (ScheduleIR).
"""

import re
from datetime import time, date
from pathlib import Path
from typing import Set, Optional, List
from lark import Lark, Transformer, Tree, Token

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
    SourceSpan,
)
from .holidays_provider import HolidayProvider, get_default_provider


# Load grammar from file
GRAMMAR_PATH = Path(__file__).parent / "grammar.lark"
with open(GRAMMAR_PATH) as f:
    GRAMMAR = f.read()


class ScheduleTransformer(Transformer):
    """Transforms Lark parse tree into ScheduleIR."""

    def __init__(self, holiday_provider: Optional[HolidayProvider] = None):
        super().__init__()
        self.holiday_provider = holiday_provider or get_default_provider()
        self._states: List[str] = []
        self._default_state: Optional[str] = None
        self._rules: List[RuleIR] = []

    def schedule(self, items):
        """Build the final ScheduleIR from parsed components."""
        # Items: [state_list, rule*, (default_rule)?]
        states = items[0]
        self._states = states

        # Process rules and optional default (which comes last)
        for item in items[1:]:
            if isinstance(item, str):  # default state
                # Filter out newlines and empty strings
                item_str = item.strip()
                if item_str and item_str != '\n':
                    self._default_state = item_str
            elif isinstance(item, RuleIR):
                self._rules.append(item)

        return ScheduleIR(
            states=self._states,
            timezone="UTC",  # Will be set by caller
            default_state=self._default_state,
            rules=self._rules,
        )

    def state_list(self, items):
        """Extract list of state names."""
        return [str(item) for item in items]

    def state(self, items):
        """Extract state name."""
        return str(items[0])

    def schedule_item(self, items):
        """Extract schedule item (either rule or default_rule)."""
        # Items: [rule] or [default_rule]
        # Return the first (and only) child, which is already transformed
        return items[0]

    def default_rule(self, items):
        """Extract default state from 'state otherwise' syntax."""
        # Items: [state (already transformed to string), OTHERWISE token, NEWLINE token]
        # The state transformer processes recursively, so items[0] is the state string
        # items[0] = 'closed' (string)
        # items[1] = Token('OTHERWISE', 'otherwise')
        # items[2] = Token('NEWLINE', '\n')
        return str(items[0])

    def rule(self, items):
        """Build a RuleIR from parsed rule components."""
        # Items: [state, scope, (time_window)?, (exception)?]
        state = items[0]
        scope = items[1]
        window = None
        exception_scope = None

        for item in items[2:]:
            if isinstance(item, TimeWindow):
                window = item
            elif isinstance(item, tuple) and item[0] == "exception":
                exception_scope = item[1]

        # Create the rule
        rule = RuleIR(state=state, scope=scope, window=window)

        # If there's an exception, we need to add it as a separate overriding rule
        # (sugar is compiled into later overriding rules)
        # For now, we'll just return the main rule
        # TODO: Implement exception handling
        return rule

    def scope(self, items):
        """Extract scope from scope rule (just pass through the actual scope object)."""
        # The scope rule wraps the actual scope, so extract it
        return items[0]

    def week_bucket(self, items):
        """Parse week bucket (weekdays or weekends)."""
        bucket = str(items[0]).lower()
        if bucket == "weekdays":
            days = {"MO", "TU", "WE", "TH", "FR"}
        else:  # weekends
            days = {"SA", "SU"}
        return WeekdaysScope(days=days)
    
    def WEEK_BUCKET(self, token):
        """Return week bucket token as string."""
        return str(token)

    def day_list(self, items):
        """Parse list of weekdays."""
        days = set()
        for item in items:
            days.add(item)
        return WeekdaysScope(days=days)

    def weekday(self, items):
        """Parse individual weekday."""
        day_name = str(items[0]).lower()
        day_map = {
            "monday": "MO",
            "tuesday": "TU",
            "wednesday": "WE",
            "thursday": "TH",
            "friday": "FR",
            "saturday": "SA",
            "sunday": "SU",
        }
        return day_map[day_name]
    
    def WEEKDAY_NAME(self, token):
        """Return weekday name token as string."""
        return str(token)

    def specific_date(self, items):
        """Parse specific date (YYYY-MM-DD)."""
        date_str = str(items[0])
        dt = date.fromisoformat(date_str)
        return DateScope(date=dt)

    def date_range(self, items):
        """Parse date range (YYYY-MM-DD to YYYY-MM-DD)."""
        start_str = str(items[0])
        end_str = str(items[1])
        start = date.fromisoformat(start_str)
        end = date.fromisoformat(end_str)
        return DateRangeScope(start=start, end=end)

    def monthly_ordinal(self, items):
        """Parse monthly ordinal (e.g., 'third wednesday of november')."""
        # Items: [ordinal, weekday, (month_list)?]
        ordinal = items[0]
        weekday = items[1]
        months = None

        if len(items) > 2:
            months = items[2]

        return NthWeekdayScope(ordinal=ordinal, weekday=weekday, months=months)

    def ordinal(self, items):
        """Parse ordinal (first, second, ..., last)."""
        ordinal_str = str(items[0]).lower()
        ordinal_map = {
            "first": 1,
            "second": 2,
            "third": 3,
            "fourth": 4,
            "fifth": 5,
            "last": -1,
        }
        return ordinal_map[ordinal_str]
    
    def ORDINAL(self, token):
        """Return ordinal token as string."""
        return str(token)

    def month_list(self, items):
        """Parse list of months."""
        return set(items)

    def month_name(self, items):
        """Parse month name to month number (1-12)."""
        month_str = str(items[0]).lower()
        month_map = {
            "january": 1,
            "february": 2,
            "march": 3,
            "april": 4,
            "may": 5,
            "june": 6,
            "july": 7,
            "august": 8,
            "september": 9,
            "october": 10,
            "november": 11,
            "december": 12,
        }
        return month_map[month_str]
    
    def MONTH_NAME(self, token):
        """Return month name token as string."""
        return str(token)

    def holiday_set(self, items):
        """Parse holiday set name."""
        set_name = str(items[0]).strip()
        # Validate that the holiday provider supports this set
        normalized = set_name.lower()
        # The provider's set() method will validate
        return HolidaySetScope(id=normalized)

    def named_holiday(self, items):
        """Parse named holiday."""
        holiday_name = str(items[0]).strip()
        normalized = holiday_name.lower()
        # Validate that the holiday provider supports this holiday
        if not self.holiday_provider.has(normalized):
            raise ValueError(f"Unknown holiday: {holiday_name}")
        return NamedHolidayScope(id=normalized)

    def time_window(self, items):
        """Parse time window (from TIME to TIME)."""
        start = items[0]
        end = items[1]
        return TimeWindow(start=start, end=end)

    def time_value(self, items):
        """Parse time value (24h or 12h format)."""
        return items[0]

    def TIME_24H(self, token):
        """Parse 24-hour time format."""
        time_str = str(token).strip()

        # Handle bare hour (e.g., "9" or "09")
        if ":" not in time_str:
            hour = int(time_str)
            if hour == 24:
                return time(0, 0)  # 24:00 is midnight
            return time(hour, 0)

        # Handle HH:MM or HH:MM:SS
        parts = time_str.split(":")
        if len(parts) == 2:
            hour, minute = int(parts[0]), int(parts[1])
            # Handle 24:00 as midnight (end of day)
            if hour == 24 and minute == 0:
                return time(0, 0)
            return time(hour, minute)
        elif len(parts) == 3:
            hour, minute, second = int(parts[0]), int(parts[1]), int(parts[2])
            # Handle 24:00:00 as midnight (end of day)
            if hour == 24 and minute == 0 and second == 0:
                return time(0, 0)
            return time(hour, minute, second)
        else:
            raise ValueError(f"Invalid time format: {time_str}")

    def TIME_12H(self, token):
        """Parse 12-hour time format with am/pm."""
        time_str = str(token).strip()

        # Normalize: remove periods, extra spaces
        time_str = time_str.replace(".", "").replace(" ", "")

        # Extract am/pm
        is_pm = time_str.lower().endswith("pm")
        time_str = re.sub(r"(am|pm)$", "", time_str, flags=re.IGNORECASE)

        # Parse hour and optional minute
        if ":" in time_str:
            parts = time_str.split(":")
            hour = int(parts[0])
            minute = int(parts[1]) if len(parts) > 1 else 0
        else:
            hour = int(time_str)
            minute = 0

        # Convert to 24-hour format
        if is_pm and hour != 12:
            hour += 12
        elif not is_pm and hour == 12:
            hour = 0

        return time(hour, minute)

    def exception(self, items):
        """Parse exception clause."""
        # Items: [scope]
        scope = items[0]
        return ("exception", scope)

    def DATE(self, token):
        """Return date token as string."""
        return str(token)

    def HOLIDAY_SET_NAME(self, token):
        """Return holiday set name as string."""
        return str(token)

    def HOLIDAY_NAME(self, token):
        """Return holiday name as string."""
        return str(token)

    def NAME(self, token):
        """Return name token as string."""
        return str(token)


def parse_schedule(
    dsl_text: str,
    timezone: str,
    holiday_provider: Optional[HolidayProvider] = None,
) -> ScheduleIR:
    """Parse DSL text into ScheduleIR.

    Args:
        dsl_text: Schedule DSL text
        timezone: IANA timezone name (e.g., "America/New_York")
        holiday_provider: Optional custom holiday provider

    Returns:
        ScheduleIR instance

    Raises:
        ValueError: If parsing fails or validation errors occur
    """
    # Create parser
    parser = Lark(GRAMMAR, start="schedule", parser="lalr")

    # Parse
    try:
        tree = parser.parse(dsl_text)
    except Exception as e:
        raise ValueError(f"Failed to parse schedule DSL: {e}")

    # Transform to IR
    transformer = ScheduleTransformer(holiday_provider=holiday_provider)
    schedule_ir = transformer.transform(tree)

    # Set timezone
    schedule_ir.timezone = timezone

    return schedule_ir
