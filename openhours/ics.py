"""Optional ICS (iCalendar) import/export for the OpenHours library.

Note: This module requires the 'icalendar' package to be installed.
Install with: pip install icalendar
"""

import sys
from datetime import datetime, date, time, timedelta
from typing import Optional

if sys.version_info >= (3, 9):
    from zoneinfo import ZoneInfo
else:
    try:
        from backports.zoneinfo import ZoneInfo  # type: ignore
    except ImportError:
        from pytz import timezone as ZoneInfo  # type: ignore

from .model import ScheduleData, WeeklyWindow, OneOffOpen, Closure
from .errors import OpenHoursError
from .tzutil import localize_time, parse_time

# Import icalendar if available
try:
    from icalendar import Calendar, Event  # type: ignore
    ICALENDAR_AVAILABLE = True
except ImportError:
    ICALENDAR_AVAILABLE = False
    Calendar = None  # type: ignore
    Event = None  # type: ignore


def _require_icalendar() -> None:
    """Check if icalendar is available and raise error if not."""
    if not ICALENDAR_AVAILABLE:
        raise OpenHoursError(
            code="ICALENDAR_NOT_AVAILABLE",
            message="The 'icalendar' package is required for ICS import/export. "
                    "Install it with: pip install icalendar"
        )


def export_to_ics(schedule: ScheduleData, name: str = "Open Hours") -> str:
    """Export a schedule to ICS format.

    Args:
        schedule: Schedule data to export.
        name: Name for the calendar.

    Returns:
        ICS file content as a string.

    Raises:
        OpenHoursError: If icalendar package is not installed.

    Note:
        - Weekly windows are exported as recurring VEVENT entries
        - Overnight windows are split into two events
        - One-off opens are exported as single VEVENT entries
        - Date closures are exported as EXDATE properties
        - Datetime closures are exported as separate "Closed" events
    """
    _require_icalendar()

    cal = Calendar()
    cal.add('prodid', '-//OpenHours Library//EN')
    cal.add('version', '2.0')
    cal.add('x-wr-calname', name)
    cal.add('x-wr-timezone', schedule.timezone)

    tz = schedule.get_timezone()

    # Export weekly windows as recurring events
    for idx, window in enumerate(schedule.weekly):
        _add_weekly_window_to_calendar(cal, window, tz, idx)

    # Export one-off opens
    for idx, one_off in enumerate(schedule.one_off_open):
        event = Event()
        event.add('summary', f'Open (Special)')
        event.add('dtstart', one_off.start)
        event.add('dtend', one_off.end)
        event.add('uid', f'oneoff-{idx}@openhours')
        cal.add_component(event)

    # Export closures as "Closed" events
    for idx, closure in enumerate(schedule.closures):
        event = Event()
        event.add('summary', 'Closed')
        event.add('uid', f'closure-{idx}@openhours')

        if isinstance(closure.value, date) and not isinstance(closure.value, datetime):
            # All-day closure
            event.add('dtstart', closure.value)
            event.add('dtend', closure.value + timedelta(days=1))
        else:
            # Instant closure (use a 1-hour duration for visualization)
            event.add('dtstart', closure.value)
            event.add('dtend', closure.value + timedelta(hours=1))

        cal.add_component(event)

    return cal.to_ical().decode('utf-8')


def _add_weekly_window_to_calendar(
    cal: "Calendar",
    window: WeeklyWindow,
    tz: ZoneInfo,
    idx: int
) -> None:
    """Add a weekly window to the calendar as recurring event(s).

    Args:
        cal: Calendar to add to.
        window: Weekly window definition.
        tz: Timezone.
        idx: Index for UID generation.
    """
    start_time = parse_time(window.start)
    end_time = parse_time(window.end)

    # Use a reference date (arbitrary Monday)
    ref_date = date(2025, 1, 6)  # A Monday

    # Check if overnight
    if end_time <= start_time:
        # Split into two events
        # Event 1: start to end of day
        event1 = Event()
        event1.add('summary', 'Open (part 1)')
        event1.add('dtstart', localize_time(ref_date, start_time, tz))
        event1.add('dtend', localize_time(ref_date, time(23, 59, 59), tz))
        event1.add('rrule', {'freq': 'weekly', 'byday': window.weekdays})
        event1.add('uid', f'weekly-{idx}-part1@openhours')
        cal.add_component(event1)

        # Event 2: start of day to end
        event2 = Event()
        event2.add('summary', 'Open (part 2)')
        event2.add('dtstart', localize_time(ref_date, time(0, 0, 0), tz))
        event2.add('dtend', localize_time(ref_date, end_time, tz))
        # Shift weekdays by 1 day forward
        shifted_weekdays = _shift_weekdays(window.weekdays, 1)
        event2.add('rrule', {'freq': 'weekly', 'byday': shifted_weekdays})
        event2.add('uid', f'weekly-{idx}-part2@openhours')
        cal.add_component(event2)
    else:
        # Normal same-day event
        event = Event()
        event.add('summary', 'Open')
        event.add('dtstart', localize_time(ref_date, start_time, tz))
        event.add('dtend', localize_time(ref_date, end_time, tz))
        event.add('rrule', {'freq': 'weekly', 'byday': window.weekdays})
        event.add('uid', f'weekly-{idx}@openhours')
        cal.add_component(event)


def _shift_weekdays(weekdays: list[str], days: int) -> list[str]:
    """Shift weekdays by a number of days.

    Args:
        weekdays: List of weekday abbreviations.
        days: Number of days to shift (positive = forward).

    Returns:
        Shifted weekday list.
    """
    weekday_order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    shifted = []
    for wd in weekdays:
        idx = weekday_order.index(wd)
        new_idx = (idx + days) % 7
        shifted.append(weekday_order[new_idx])
    return shifted


def import_from_ics(ics_content: str) -> ScheduleData:
    """Import a schedule from ICS format.

    Args:
        ics_content: ICS file content.

    Returns:
        ScheduleData parsed from ICS.

    Raises:
        OpenHoursError: If icalendar package is not installed or parsing fails.

    Note:
        This is a best-effort import. Some ICS features may not be supported.
        - Recurring events with FREQ=WEEKLY are converted to weekly windows
        - Non-recurring events are converted to one-off opens
        - Events with summary containing "Closed" are converted to closures
    """
    _require_icalendar()

    cal = Calendar.from_ical(ics_content)

    # Extract timezone
    tz_name = cal.get('x-wr-timezone', 'UTC')
    if isinstance(tz_name, bytes):
        tz_name = tz_name.decode('utf-8')

    # Initialize schedule data
    schedule = ScheduleData(timezone=str(tz_name))

    # Parse events
    for component in cal.walk('VEVENT'):
        summary = str(component.get('summary', ''))

        # Check if this is a closure event
        if 'closed' in summary.lower():
            dtstart = component.get('dtstart').dt
            if isinstance(dtstart, datetime):
                schedule.closures.append(Closure(value=dtstart))
            elif isinstance(dtstart, date):
                schedule.closures.append(Closure(value=dtstart))
            continue

        # Check for recurrence
        rrule = component.get('rrule')
        if rrule and rrule.get('FREQ') == ['WEEKLY']:
            # Parse as weekly window
            dtstart = component.get('dtstart').dt
            dtend = component.get('dtend').dt

            if isinstance(dtstart, datetime) and isinstance(dtend, datetime):
                start_time = dtstart.time().strftime('%H:%M')
                end_time = dtend.time().strftime('%H:%M')

                weekdays = rrule.get('BYDAY', [])
                if weekdays:
                    window = WeeklyWindow(
                        weekdays=weekdays,
                        start=start_time,
                        end=end_time
                    )
                    schedule.weekly.append(window)
        else:
            # Parse as one-off open
            dtstart = component.get('dtstart').dt
            dtend = component.get('dtend').dt

            if isinstance(dtstart, datetime) and isinstance(dtend, datetime):
                one_off = OneOffOpen(start=dtstart, end=dtend)
                schedule.one_off_open.append(one_off)

    return schedule
