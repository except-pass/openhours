"""Public type aliases and constants for the OpenHours library."""

from datetime import datetime
from typing import Tuple

# Weekday abbreviations (ISO-8601 format used by dateutil)
VALID_WEEKDAYS = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]

# Type aliases
DateTimeInterval = Tuple[datetime, datetime]
"""A tuple representing a time interval (start, end) with both datetimes being timezone-aware."""

# Version
SCHEMA_VERSION = "1"
"""Current JSON schema version."""
