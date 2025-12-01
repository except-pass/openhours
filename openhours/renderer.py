"""Text rendering for schedules in various formats (compact, weekly, monthly).

Implements the rendering requirements from Schedule DSL spec v0.3.
"""

from typing import List, Dict, Set
from collections import defaultdict

from .ir import (
    ScheduleIR,
    RuleIR,
    WeekdaysScope,
    DateScope,
    DateRangeScope,
    NthWeekdayScope,
    HolidaySetScope,
    NamedHolidayScope,
)
from .holidays_provider import HolidayProvider, get_default_provider


def render_text(
    schedule: ScheduleIR,
    style: str = "compact",
    holiday_provider: HolidayProvider = None,
) -> str:
    """Render schedule as human-readable text.

    Args:
        schedule: Schedule IR to render
        style: Rendering style ('compact', 'weekly', or 'monthly')
        holiday_provider: Optional holiday provider for legend

    Returns:
        Formatted text representation

    Raises:
        ValueError: If style is not recognized
    """
    if style == "compact":
        return _render_compact(schedule, holiday_provider)
    elif style == "weekly":
        return _render_weekly(schedule, holiday_provider)
    elif style == "monthly":
        return _render_monthly(schedule, holiday_provider)
    else:
        raise ValueError(f"Unknown rendering style: {style}")


def _render_compact(schedule: ScheduleIR, holiday_provider: HolidayProvider = None) -> str:
    """Render schedule in compact format.

    Format:
    default: <state>
    <state>: <scope> [<time>]
    <state>: <scope> [<time>]
    ...
    timezone: <tz>; precedence: last-rule-wins; holidays: <provider>
    """
    lines = []

    # Default
    if schedule.default_state:
        lines.append(f"default: {schedule.default_state}")

    # Rules
    for rule in schedule.rules:
        scope_str = _format_scope(rule.scope)
        if rule.window:
            time_str = _format_time_window(rule.window)
            lines.append(f"{rule.state}: {scope_str} {time_str}")
        else:
            lines.append(f"{rule.state}: {scope_str}")

    # Footer
    provider = holiday_provider or get_default_provider()
    footer = f"timezone: {schedule.timezone}; precedence: last-rule-wins; holidays: {provider.id}"
    lines.append(footer)

    return "\n".join(lines)


def _render_weekly(schedule: ScheduleIR, holiday_provider: HolidayProvider = None) -> str:
    """Render schedule in weekly summary format.

    Shows typical week without specific dates.

    Format:
    Mon–Fri: 08:00–18:00 open
    Sat: closed
    Sun: closed
    timezone: <tz>
    """
    # Group rules by weekday
    weekday_rules: Dict[str, List[RuleIR]] = defaultdict(list)

    for rule in schedule.rules:
        if isinstance(rule.scope, WeekdaysScope):
            for day in rule.scope.days:
                weekday_rules[day].append(rule)

    # Build week summary
    weekday_order = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
    weekday_names = {
        "MO": "Mon",
        "TU": "Tue",
        "WE": "Wed",
        "TH": "Thu",
        "FR": "Fri",
        "SA": "Sat",
        "SU": "Sun",
    }

    # Group consecutive days with same schedule
    lines = []
    current_group = []
    current_schedule = None

    for day in weekday_order:
        rules = weekday_rules.get(day, [])
        # Simplify to last matching rule
        state = schedule.default_state or schedule.states[0]
        window = None
        if rules:
            last_rule = rules[-1]  # last rule wins
            state = last_rule.state
            window = last_rule.window

        schedule_str = _format_day_schedule(state, window)

        if schedule_str == current_schedule:
            current_group.append(day)
        else:
            if current_group:
                lines.append(_format_day_range(current_group, current_schedule, weekday_names))
            current_group = [day]
            current_schedule = schedule_str

    # Flush last group
    if current_group:
        lines.append(_format_day_range(current_group, current_schedule, weekday_names))

    # Footer
    lines.append(f"timezone: {schedule.timezone}")

    return "\n".join(lines)


def _render_monthly(schedule: ScheduleIR, holiday_provider: HolidayProvider = None) -> str:
    """Render schedule in monthly highlights format.

    Shows ordinal and holiday rules.

    Format:
    3rd Wed of each month: 17:00–20:00 open
    Thanksgiving (4th Thu Nov): closed
    Easter: closed
    timezone: <tz>; holidays: <provider>
    """
    lines = []

    for rule in schedule.rules:
        if isinstance(rule.scope, NthWeekdayScope):
            lines.append(_format_nth_weekday_rule(rule))
        elif isinstance(rule.scope, NamedHolidayScope):
            lines.append(_format_named_holiday_rule(rule))
        elif isinstance(rule.scope, HolidaySetScope):
            lines.append(_format_holiday_set_rule(rule))

    # Footer
    provider = holiday_provider or get_default_provider()
    lines.append(f"timezone: {schedule.timezone}; holidays: {provider.id}")

    return "\n".join(lines)


def _format_scope(scope) -> str:
    """Format a scope for display."""
    if isinstance(scope, WeekdaysScope):
        if scope.days == {"MO", "TU", "WE", "TH", "FR"}:
            return "weekdays"
        elif scope.days == {"SA", "SU"}:
            return "weekends"
        else:
            day_names = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu",
                        "FR": "Fri", "SA": "Sat", "SU": "Sun"}
            days = [day_names[d] for d in sorted(scope.days, key=lambda x: ["MO", "TU", "WE", "TH", "FR", "SA", "SU"].index(x))]
            return ", ".join(days)

    elif isinstance(scope, DateScope):
        return scope.date.isoformat()

    elif isinstance(scope, DateRangeScope):
        return f"{scope.start.isoformat()} to {scope.end.isoformat()}"

    elif isinstance(scope, NthWeekdayScope):
        ordinal_map = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", -1: "last"}
        weekday_map = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu",
                      "FR": "Fri", "SA": "Sat", "SU": "Sun"}
        ordinal = ordinal_map[scope.ordinal]
        weekday = weekday_map[scope.weekday]

        if scope.months:
            month_names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                          7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
            months = ", ".join([month_names[m] for m in sorted(scope.months)])
            return f"{ordinal} {weekday} of {months}"
        else:
            return f"{ordinal} {weekday} of month"

    elif isinstance(scope, HolidaySetScope):
        return scope.id

    elif isinstance(scope, NamedHolidayScope):
        return scope.id

    return str(scope)


def _format_time_window(window) -> str:
    """Format time window with en dash."""
    start = window.start.strftime("%H:%M")
    end = window.end.strftime("%H:%M")
    return f"{start}–{end}"  # en dash


def _format_day_schedule(state: str, window) -> str:
    """Format a day's schedule."""
    if window:
        time_str = _format_time_window(window)
        return f"{time_str} {state}"
    else:
        return state


def _format_day_range(days: List[str], schedule_str: str, weekday_names: Dict[str, str]) -> str:
    """Format a range of consecutive days."""
    if len(days) == 1:
        day_str = weekday_names[days[0]]
    else:
        start = weekday_names[days[0]]
        end = weekday_names[days[-1]]
        day_str = f"{start}–{end}"  # en dash

    return f"{day_str}: {schedule_str}"


def _format_nth_weekday_rule(rule: RuleIR) -> str:
    """Format an Nth weekday rule for monthly view."""
    scope = rule.scope
    ordinal_map = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th", 5: "5th", -1: "last"}
    weekday_map = {"MO": "Mon", "TU": "Tue", "WE": "Wed", "TH": "Thu",
                  "FR": "Fri", "SA": "Sat", "SU": "Sun"}

    ordinal = ordinal_map[scope.ordinal]
    weekday = weekday_map[scope.weekday]

    if scope.months:
        month_names = {1: "Jan", 2: "Feb", 3: "Mar", 4: "Apr", 5: "May", 6: "Jun",
                      7: "Jul", 8: "Aug", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dec"}
        months = ", ".join([month_names[m] for m in sorted(scope.months)])
        desc = f"{ordinal} {weekday} of {months}"
    else:
        desc = f"{ordinal} {weekday} each month"

    if rule.window:
        time_str = _format_time_window(rule.window)
        return f"{desc}: {time_str} {rule.state}"
    else:
        return f"{desc}: {rule.state}"


def _format_named_holiday_rule(rule: RuleIR) -> str:
    """Format a named holiday rule for monthly view."""
    scope = rule.scope
    holiday_name = scope.id.title()

    if rule.window:
        time_str = _format_time_window(rule.window)
        return f"{holiday_name}: {time_str} {rule.state}"
    else:
        return f"{holiday_name}: {rule.state}"


def _format_holiday_set_rule(rule: RuleIR) -> str:
    """Format a holiday set rule for monthly view."""
    scope = rule.scope
    set_name = scope.id.title()

    if rule.window:
        time_str = _format_time_window(rule.window)
        return f"{set_name}: {time_str} {rule.state}"
    else:
        return f"{set_name}: {rule.state}"
