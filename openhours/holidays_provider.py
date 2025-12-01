"""Holiday provider interface and implementations for the OpenHours library."""

from abc import ABC, abstractmethod
from datetime import date
from typing import List, Optional
import sys

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore


class HolidayProvider(ABC):
    """Abstract interface for holiday providers.

    Implementations must provide:
    - id: Unique identifier for this provider
    - version: Version string
    - has(name): Check if a named holiday exists
    - dates(name, year, tz): Get observed dates for a holiday in a specific year
    - set(name): Expand a holiday set label to individual holiday names
    """

    @property
    @abstractmethod
    def id(self) -> str:
        """Unique identifier for this provider."""
        pass

    @property
    @abstractmethod
    def version(self) -> str:
        """Version string for this provider."""
        pass

    @abstractmethod
    def has(self, name: str) -> bool:
        """Check if a named holiday exists.

        Args:
            name: Holiday name (e.g., "easter", "thanksgiving")

        Returns:
            True if the holiday is supported, False otherwise
        """
        pass

    @abstractmethod
    def dates(self, name: str, year: int, tz: ZoneInfo) -> List[date]:
        """Get observed dates for a holiday in a specific year.

        Args:
            name: Holiday name
            year: Year to query
            tz: Timezone for date calculation

        Returns:
            List of dates when the holiday is observed (including observance adjustments)
        """
        pass

    @abstractmethod
    def set(self, name: str) -> List[str]:
        """Expand a holiday set label to individual holiday names.

        Args:
            name: Holiday set name (e.g., "US holidays")

        Returns:
            List of individual holiday names in the set
        """
        pass


class PythonHolidaysProvider(HolidayProvider):
    """Default holiday provider using the python-holidays library."""

    def __init__(self):
        """Initialize the python-holidays provider."""
        try:
            import holidays as holidays_lib
            self._holidays = holidays_lib
        except ImportError:
            raise ImportError(
                "The 'holidays' package is required for holiday support. "
                "Install it with: pip install holidays"
            )

        # Define holiday sets
        self._sets = {
            "us holidays": [
                "new years day",
                "martin luther king jr day",
                "presidents day",
                "memorial day",
                "independence day",
                "labor day",
                "columbus day",
                "veterans day",
                "thanksgiving",
                "christmas",
            ],
        }

        # Define holiday name mappings to python-holidays keys
        self._name_map = {
            "new years day": "New Year's Day",
            "new year": "New Year's Day",
            "martin luther king": "Martin Luther King Jr. Day",
            "martin luther king jr day": "Martin Luther King Jr. Day",
            "presidents day": "Washington's Birthday",
            "memorial day": "Memorial Day",
            "independence day": "Independence Day",
            "labor day": "Labor Day",
            "columbus day": "Columbus Day",
            "veterans day": "Veterans Day",
            "thanksgiving": "Thanksgiving",
            "christmas": "Christmas Day",
            "easter": "Easter Sunday",
        }

    @property
    def id(self) -> str:
        return "python_holidays"

    @property
    def version(self) -> str:
        return self._holidays.__version__

    def has(self, name: str) -> bool:
        """Check if a named holiday exists."""
        normalized = name.lower().strip()
        return normalized in self._name_map

    def dates(self, name: str, year: int, tz: ZoneInfo) -> List[date]:
        """Get observed dates for a holiday in a specific year.

        Note: For US federal holidays, this includes observed dates
        (e.g., if July 4th falls on Sunday, observed on Monday).
        """
        normalized = name.lower().strip()

        if not self.has(normalized):
            raise ValueError(f"Unknown holiday: {name}")

        # Get the python-holidays name
        holiday_name = self._name_map[normalized]

        # Special handling for Easter (not a US federal holiday but supported)
        if normalized == "easter":
            # Use dateutil for Easter calculation
            from dateutil.easter import easter
            easter_date = easter(year)
            return [easter_date]

        # Get US federal holidays for the year (includes observed dates)
        us_holidays = self._holidays.US(years=year, observed=True)

        # Find all dates for this holiday
        result = []
        for dt, holiday in us_holidays.items():
            if holiday == holiday_name:
                result.append(dt)

        return result

    def set(self, name: str) -> List[str]:
        """Expand a holiday set label to individual holiday names."""
        normalized = name.lower().strip()

        if normalized not in self._sets:
            raise ValueError(f"Unknown holiday set: {name}")

        return self._sets[normalized].copy()


# Global default provider instance
_default_provider: Optional[HolidayProvider] = None


def get_default_provider() -> HolidayProvider:
    """Get the default holiday provider (singleton).

    Returns:
        The default HolidayProvider instance (PythonHolidaysProvider)
    """
    global _default_provider
    if _default_provider is None:
        _default_provider = PythonHolidaysProvider()
    return _default_provider


def set_default_provider(provider: HolidayProvider) -> None:
    """Set a custom default holiday provider.

    Args:
        provider: HolidayProvider instance to use as the default
    """
    global _default_provider
    _default_provider = provider
