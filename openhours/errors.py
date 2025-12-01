"""Custom exceptions for the OpenHours library."""

from typing import Any


class OpenHoursError(Exception):
    """Base exception for all OpenHours errors.

    Attributes:
        code: Machine-readable error code.
        message: Human-readable error message.
        details: Additional context about the error.
    """

    def __init__(self, code: str, message: str, details: Any = None) -> None:
        """Initialize an OpenHoursError.

        Args:
            code: Machine-readable error code (e.g., 'INVALID_WEEKDAY').
            message: Human-readable error message.
            details: Optional additional context.
        """
        self.code = code
        self.message = message
        self.details = details
        super().__init__(f"[{code}] {message}")


class InvalidWeekdayError(OpenHoursError):
    """Raised when an invalid weekday is provided."""

    def __init__(self, weekday: str, valid: list[str]) -> None:
        super().__init__(
            code="INVALID_WEEKDAY",
            message=f"Invalid weekday: {weekday}",
            details={"weekday": weekday, "valid_weekdays": valid}
        )


class InvalidTimeFormatError(OpenHoursError):
    """Raised when an invalid time format is provided."""

    def __init__(self, time_str: str, expected_format: str = "HH:MM") -> None:
        super().__init__(
            code="INVALID_TIME",
            message=f"Invalid time format: {time_str}",
            details={"time_str": time_str, "expected_format": expected_format}
        )


class InvalidTimezoneError(OpenHoursError):
    """Raised when an invalid timezone is provided."""

    def __init__(self, timezone: str) -> None:
        super().__init__(
            code="TZ_NOT_FOUND",
            message=f"Invalid timezone: {timezone}",
            details={"timezone": timezone}
        )


class InvalidIntervalError(OpenHoursError):
    """Raised when an invalid interval is provided (e.g., start >= end)."""

    def __init__(self, start: Any, end: Any, reason: str = "") -> None:
        super().__init__(
            code="INVALID_INTERVAL",
            message=f"Invalid interval: start={start}, end={end}. {reason}",
            details={"start": str(start), "end": str(end), "reason": reason}
        )


class InvalidSchemaError(OpenHoursError):
    """Raised when JSON schema validation fails."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(
            code="INVALID_SCHEMA",
            message=message,
            details=details
        )
