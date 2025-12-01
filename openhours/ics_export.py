"""Enhanced ICS (iCalendar) export for Schedule DSL with EXDATE support.

Implements ICS export requirements from Schedule DSL spec v0.3.
"""

import sys
import hashlib
from datetime import datetime, date, time, timedelta
from typing import Optional, List, Set, Dict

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
    WeekdaysScope,
    DateScope,
    DateRangeScope,
    NthWeekdayScope,
    HolidaySetScope,
    NamedHolidayScope,
    TimeWindow,
)
from .holidays_provider import HolidayProvider, get_default_provider

# Import icalendar if available
try:
    from icalendar import Calendar, Event, vDatetime  # type: ignore
    ICALENDAR_AVAILABLE = True
except ImportError:
    ICALENDAR_AVAILABLE = False
    Calendar = None  # type: ignore
    Event = None  # type: ignore


class ICSExportOptions:
    """Options for ICS export."""

    def __init__(
        self,
        mode: str = "exdate",
        include_vtimezone: bool = True,
        prodid: str = "-//ScheduleDSL//EN",
        expand_holidays_years: int = 2,
    ):
        """Initialize export options.

        Args:
            mode: 'exdate' or 'overlay' for holiday handling
            include_vtimezone: Include VTIMEZONE component
            prodid: Override PRODID
            expand_holidays_years: Years to materialize EXDATE for holidays
        """
        if mode not in ["exdate", "overlay"]:
            raise ValueError(f"Invalid mode: {mode}. Must be 'exdate' or 'overlay'")

        self.mode = mode
        self.include_vtimezone = include_vtimezone
        self.prodid = prodid
        self.expand_holidays_years = expand_holidays_years


def export_schedule_to_ics(
    schedule: ScheduleIR,
    options: Optional[ICSExportOptions] = None,
    holiday_provider: Optional[HolidayProvider] = None,
) -> str:
    """Export ScheduleIR to ICS format.

    Args:
        schedule: Schedule IR to export
        options: Export options
        holiday_provider: Optional holiday provider

    Returns:
        ICS file content as string

    Raises:
        ImportError: If icalendar package is not installed
    """
    if not ICALENDAR_AVAILABLE:
        raise ImportError(
            "The 'icalendar' package is required for ICS export. "
            "Install it with: pip install icalendar"
        )

    options = options or ICSExportOptions()
    provider = holiday_provider or get_default_provider()
    tz = ZoneInfo(schedule.timezone)

    # Create calendar
    cal = Calendar()
    cal.add("prodid", options.prodid)
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-timezone", schedule.timezone)
    cal.add("x-schedule-spec", "v0.3")

    # TODO: Add VTIMEZONE if requested
    # if options.include_vtimezone:
    #     _add_vtimezone(cal, tz)

    # Export each rule as VEVENT(s)
    for idx, rule in enumerate(schedule.rules):
        _export_rule_to_ics(
            cal,
            rule,
            idx,
            tz,
            schedule,
            provider,
            options,
        )

    return cal.to_ical().decode("utf-8")


def _export_rule_to_ics(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    schedule: ScheduleIR,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export a single rule as VEVENT(s)."""

    if isinstance(rule.scope, WeekdaysScope):
        _export_weekdays_rule(cal, rule, idx, tz, schedule, provider, options)

    elif isinstance(rule.scope, DateScope):
        _export_date_rule(cal, rule, idx, tz)

    elif isinstance(rule.scope, DateRangeScope):
        _export_date_range_rule(cal, rule, idx, tz)

    elif isinstance(rule.scope, NthWeekdayScope):
        _export_nth_weekday_rule(cal, rule, idx, tz, schedule, provider, options)

    elif isinstance(rule.scope, HolidaySetScope):
        _export_holiday_set_rule(cal, rule, idx, tz, schedule, provider, options)

    elif isinstance(rule.scope, NamedHolidayScope):
        _export_named_holiday_rule(cal, rule, idx, tz, schedule, provider, options)


def _export_weekdays_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    schedule: ScheduleIR,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export a weekdays scope rule."""
    scope = rule.scope

    # Build BYDAY list
    byday = sorted(scope.days, key=lambda x: ["MO", "TU", "WE", "TH", "FR", "SA", "SU"].index(x))

    # Determine time window
    if rule.window:
        start_time = rule.window.start
        end_time = rule.window.end
    else:
        # All-day: 00:00-24:00
        start_time = time(0, 0)
        end_time = time(23, 59, 59)

    # Create event
    event = Event()
    event.add("summary", f"{rule.state} {_format_time(start_time)}–{_format_time(end_time)} on weekdays")
    event.add("categories", f"state:{rule.state}")
    event.add("x-schedule-state", rule.state)

    # Use a reference date (Monday)
    ref_date = date(2025, 1, 6)
    start_dt = datetime.combine(ref_date, start_time, tzinfo=tz)
    end_dt = datetime.combine(ref_date, end_time, tzinfo=tz)

    event.add("dtstart", start_dt)
    event.add("dtend", end_dt)
    event.add("rrule", {"freq": "WEEKLY", "byday": byday})

    # Generate UID
    uid = _generate_uid(rule, idx)
    event.add("uid", uid)

    # Add EXDATE for holidays if in exdate mode
    if options.mode == "exdate":
        exdates = _collect_holiday_exdates(schedule, provider, tz, start_time, options.expand_holidays_years)
        if exdates:
            event.add("exdate", exdates)

    cal.add_component(event)


def _export_date_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
) -> None:
    """Export a specific date rule."""
    scope = rule.scope

    # Determine time window
    if rule.window:
        start_time = rule.window.start
        end_time = rule.window.end
    else:
        start_time = time(0, 0)
        end_time = time(23, 59, 59)

    start_dt = datetime.combine(scope.date, start_time, tzinfo=tz)
    end_dt = datetime.combine(scope.date, end_time, tzinfo=tz)

    event = Event()
    event.add("summary", f"{rule.state} on {scope.date.isoformat()}")
    event.add("categories", f"state:{rule.state}")
    event.add("x-schedule-state", rule.state)
    event.add("dtstart", start_dt)
    event.add("dtend", end_dt)
    event.add("uid", _generate_uid(rule, idx))

    cal.add_component(event)


def _export_date_range_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
) -> None:
    """Export a date range rule."""
    scope = rule.scope

    # Determine time window
    if rule.window:
        start_time = rule.window.start
        end_time = rule.window.end
    else:
        start_time = time(0, 0)
        end_time = time(23, 59, 59)

    # Create recurring daily event
    start_dt = datetime.combine(scope.start, start_time, tzinfo=tz)
    end_dt_time = datetime.combine(scope.start, end_time, tzinfo=tz)
    until_dt = datetime.combine(scope.end, time(23, 59, 59), tzinfo=tz)

    event = Event()
    event.add("summary", f"{rule.state} {scope.start.isoformat()} to {scope.end.isoformat()}")
    event.add("categories", f"state:{rule.state}")
    event.add("x-schedule-state", rule.state)
    event.add("dtstart", start_dt)
    event.add("dtend", end_dt_time)
    event.add("rrule", {"freq": "DAILY", "until": until_dt})
    event.add("uid", _generate_uid(rule, idx))

    cal.add_component(event)


def _export_nth_weekday_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    schedule: ScheduleIR,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export an Nth weekday rule."""
    scope = rule.scope

    # Determine time window
    if rule.window:
        start_time = rule.window.start
        end_time = rule.window.end
    else:
        start_time = time(0, 0)
        end_time = time(23, 59, 59)

    # Reference date (first occurrence)
    ref_date = date(2025, 1, 1)
    start_dt = datetime.combine(ref_date, start_time, tzinfo=tz)
    end_dt = datetime.combine(ref_date, end_time, tzinfo=tz)

    event = Event()
    ordinal_str = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", -1: "last"}[scope.ordinal]
    event.add("summary", f"{rule.state} {ordinal_str} {scope.weekday}")
    event.add("categories", f"state:{rule.state}")
    event.add("x-schedule-state", rule.state)
    event.add("dtstart", start_dt)
    event.add("dtend", end_dt)

    # Build RRULE
    rrule_params = {
        "freq": "MONTHLY",
        "byday": scope.weekday,
        "bysetpos": scope.ordinal,
    }

    if scope.months:
        rrule_params["bymonth"] = sorted(scope.months)

    event.add("rrule", rrule_params)
    event.add("uid", _generate_uid(rule, idx))

    cal.add_component(event)


def _export_holiday_set_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    schedule: ScheduleIR,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export a holiday set rule."""
    scope = rule.scope

    # Get holiday names from set
    try:
        holiday_names = provider.set(scope.id)
    except ValueError:
        return  # Skip unknown sets

    # Export each holiday in the set
    for holiday_name in holiday_names:
        _export_single_holiday(cal, rule, idx, tz, holiday_name, provider, options)


def _export_named_holiday_rule(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    schedule: ScheduleIR,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export a named holiday rule."""
    scope = rule.scope
    _export_single_holiday(cal, rule, idx, tz, scope.id, provider, options)


def _export_single_holiday(
    cal: "Calendar",
    rule: RuleIR,
    idx: int,
    tz: ZoneInfo,
    holiday_name: str,
    provider: HolidayProvider,
    options: ICSExportOptions,
) -> None:
    """Export a single named holiday."""
    # Determine time window
    if rule.window:
        start_time = rule.window.start
        end_time = rule.window.end
    else:
        start_time = time(0, 0)
        end_time = time(23, 59, 59)

    # Get holiday dates for the next N years
    current_year = datetime.now().year
    for year in range(current_year, current_year + options.expand_holidays_years + 1):
        try:
            dates = provider.dates(holiday_name, year, tz)
        except ValueError:
            continue

        for holiday_date in dates:
            start_dt = datetime.combine(holiday_date, start_time, tzinfo=tz)
            end_dt = datetime.combine(holiday_date, end_time, tzinfo=tz)

            event = Event()
            event.add("summary", f"{rule.state} on {holiday_name.title()}")
            event.add("categories", f"state:{rule.state}")
            event.add("x-schedule-state", rule.state)
            event.add("dtstart", start_dt)
            event.add("dtend", end_dt)
            event.add("uid", f"{_generate_uid(rule, idx)}-{year}")

            cal.add_component(event)


def _collect_holiday_exdates(
    schedule: ScheduleIR,
    provider: HolidayProvider,
    tz: ZoneInfo,
    start_time: time,
    years: int,
) -> List[datetime]:
    """Collect EXDATE entries for holidays."""
    exdates = []
    current_year = datetime.now().year

    # Find all holiday rules
    for rule in schedule.rules:
        if isinstance(rule.scope, (HolidaySetScope, NamedHolidayScope)):
            # Get holiday names
            if isinstance(rule.scope, HolidaySetScope):
                try:
                    holiday_names = provider.set(rule.scope.id)
                except ValueError:
                    continue
            else:
                holiday_names = [rule.scope.id]

            # Collect dates for each holiday
            for year in range(current_year, current_year + years + 1):
                for holiday_name in holiday_names:
                    try:
                        dates = provider.dates(holiday_name, year, tz)
                        for d in dates:
                            exdates.append(datetime.combine(d, start_time, tzinfo=tz))
                    except ValueError:
                        continue

    return exdates


def _generate_uid(rule: RuleIR, idx: int) -> str:
    """Generate stable UID for a rule."""
    # Hash rule parameters for stable UID
    rule_dict = rule.to_dict()
    rule_str = str(rule_dict)
    hash_val = hashlib.md5(rule_str.encode()).hexdigest()[:8]
    return f"rule-{idx}-{hash_val}@scheduledsl"


def _format_time(t: time) -> str:
    """Format time for display."""
    return t.strftime("%H:%M")
