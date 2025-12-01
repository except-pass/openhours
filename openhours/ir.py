"""Internal Representation (IR) models for Schedule DSL.

This module defines the canonical IR structure as specified in the Schedule DSL spec v0.3.
"""

from dataclasses import dataclass, field
from datetime import time, date
from typing import List, Optional, Set, Union
from enum import Enum


@dataclass
class SourceSpan:
    """Source code location information for debugging and explain() functionality."""

    line: int
    column: int
    length: int

    def to_dict(self) -> dict:
        return {"line": self.line, "column": self.column, "length": self.length}


@dataclass
class TimeWindow:
    """Time window [start, end).

    For same-day windows: end > start (e.g., 09:00 to 17:00)
    For wrapping windows: end <= start (e.g., 18:00 to 00:00, meaning 18:00 to midnight)
    """

    start: time  # HH:MM[:SS]
    end: time  # HH:MM[:SS]

    def __post_init__(self):
        # Allow wrapping windows (end <= start) for overnight windows
        # No validation needed - both same-day and wrapping windows are valid
        pass

    def to_dict(self) -> dict:
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
        }


class ScopeType(Enum):
    """Types of scopes in the schedule DSL."""

    WEEKDAYS = "weekdays"
    DATE = "date"
    DATE_RANGE = "date_range"
    NTH_WEEKDAY = "nth_weekday"
    HOLIDAY_SET = "holiday_set"
    NAMED_HOLIDAY = "named_holiday"


@dataclass
class WeekdaysScope:
    """Scope for specific weekdays (MO-SU)."""

    days: Set[str]  # Set of MO, TU, WE, TH, FR, SA, SU
    scope_type: ScopeType = field(default=ScopeType.WEEKDAYS, init=False)

    def to_dict(self) -> dict:
        return {"type": "weekdays", "days": sorted(self.days)}


@dataclass
class DateScope:
    """Scope for a specific date (YYYY-MM-DD)."""

    date: date
    scope_type: ScopeType = field(default=ScopeType.DATE, init=False)

    def to_dict(self) -> dict:
        return {"type": "date", "date": self.date.isoformat()}


@dataclass
class DateRangeScope:
    """Scope for a date range [start, end] (inclusive)."""

    start: date
    end: date  # inclusive
    scope_type: ScopeType = field(default=ScopeType.DATE_RANGE, init=False)

    def __post_init__(self):
        if self.end < self.start:
            raise ValueError(f"DateRange end ({self.end}) must be >= start ({self.start})")

    def to_dict(self) -> dict:
        return {
            "type": "date_range",
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
        }


@dataclass
class NthWeekdayScope:
    """Scope for Nth weekday of month(s).

    Examples:
    - first monday of the month
    - third wednesday of november
    - last friday of june, july, august
    """

    ordinal: int  # 1, 2, 3, 4, 5, or -1 for "last"
    weekday: str  # MO, TU, WE, TH, FR, SA, SU
    months: Optional[Set[int]] = None  # 1-12, None means all months
    scope_type: ScopeType = field(default=ScopeType.NTH_WEEKDAY, init=False)

    def __post_init__(self):
        if self.ordinal not in [1, 2, 3, 4, 5, -1]:
            raise ValueError(f"Invalid ordinal: {self.ordinal}")
        if self.weekday not in ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]:
            raise ValueError(f"Invalid weekday: {self.weekday}")
        if self.months is not None:
            for m in self.months:
                if m < 1 or m > 12:
                    raise ValueError(f"Invalid month: {m}")

    def to_dict(self) -> dict:
        result = {
            "type": "nth_weekday",
            "ordinal": self.ordinal,
            "weekday": self.weekday,
        }
        if self.months is not None:
            result["months"] = sorted(self.months)
        return result


@dataclass
class HolidaySetScope:
    """Scope for a holiday set (e.g., "US holidays")."""

    id: str  # Holiday set identifier
    scope_type: ScopeType = field(default=ScopeType.HOLIDAY_SET, init=False)

    def to_dict(self) -> dict:
        return {"type": "holiday_set", "id": self.id}


@dataclass
class NamedHolidayScope:
    """Scope for a named holiday (e.g., "easter", "thanksgiving")."""

    id: str  # Holiday identifier
    scope_type: ScopeType = field(default=ScopeType.NAMED_HOLIDAY, init=False)

    def to_dict(self) -> dict:
        return {"type": "named_holiday", "id": self.id}


# Union type for all scope types
ScopeIR = Union[
    WeekdaysScope,
    DateScope,
    DateRangeScope,
    NthWeekdayScope,
    HolidaySetScope,
    NamedHolidayScope,
]


@dataclass
class RuleIR:
    """Internal representation of a schedule rule.

    Rules are evaluated in order; the last matching rule determines the state.
    """

    state: str  # State name (e.g., "open", "closed")
    scope: ScopeIR  # Exactly one scope
    window: Optional[TimeWindow] = None  # Optional time window [start, end)
    origin: Optional[SourceSpan] = None  # Source location for debugging

    def to_dict(self) -> dict:
        result = {
            "state": self.state,
            "scope": self.scope.to_dict(),
        }
        if self.window is not None:
            result["window"] = self.window.to_dict()
        if self.origin is not None:
            result["origin"] = self.origin.to_dict()
        return result


@dataclass
class ScheduleIR:
    """Internal representation of a complete schedule.

    This is the canonical IR as specified in the Schedule DSL spec v0.3.
    """

    states: List[str]  # Declared states in order (e.g., ["open", "closed"])
    timezone: str  # IANA timezone (e.g., "America/New_York")
    rules: List[RuleIR] = field(default_factory=list)  # Ordered rules
    default_state: Optional[str] = None  # Default state if no rule matches

    def __post_init__(self):
        # Validate that we have at least 2 states
        if len(self.states) < 2:
            raise ValueError("Schedule must declare at least 2 states")

        # Validate default_state if present
        if self.default_state is not None and self.default_state not in self.states:
            raise ValueError(
                f"default_state '{self.default_state}' not in declared states: {self.states}"
            )

        # Validate that all rules reference declared states
        for rule in self.rules:
            if rule.state not in self.states:
                raise ValueError(
                    f"Rule references unknown state '{rule.state}'. "
                    f"Declared states: {self.states}"
                )

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dictionary."""
        result = {
            "version": "0.3",
            "states": self.states,
            "timezone": self.timezone,
            "rules": [r.to_dict() for r in self.rules],
        }
        if self.default_state is not None:
            result["default_state"] = self.default_state
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "ScheduleIR":
        """Create from JSON dictionary.

        Note: This is a basic implementation. Full deserialization
        would require reconstructing scope objects from their dict representations.
        """
        # Basic validation
        if "states" not in data:
            raise ValueError("Missing required field: states")
        if "timezone" not in data:
            raise ValueError("Missing required field: timezone")

        # TODO: Implement full rule deserialization
        # For now, just create with basic fields
        return cls(
            states=data["states"],
            timezone=data["timezone"],
            default_state=data.get("default_state"),
            rules=[],  # TODO: deserialize rules
        )
