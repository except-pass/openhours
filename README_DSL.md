## Schedule DSL — Engineering Spec v0.3

A Python implementation of the Schedule DSL specification providing human-readable schedules compiled to portable iCalendar format with a comprehensive query API.

### Quick Start

```python
from openhours import Schedule
from datetime import datetime

# Define schedule using DSL
dsl = """
schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed on US holidays
- closed otherwise
"""

schedule = Schedule.from_dsl(dsl, "America/New_York")

# Query the schedule
dt = datetime(2025, 7, 2, 9, 0)  # Wednesday 9am
print(schedule.as_of(dt))  # "open"

# Find next state change
next_change = schedule.next_change(dt)
print(next_change)
# {'at': datetime(2025, 7, 2, 18, 0, ...), 'from': 'open', 'to': 'closed'}

# Explain why a state applies
explain = schedule.explain(datetime(2025, 7, 4, 11, 0))  # Independence Day
print(explain['state'])  # "closed"
print(explain['matched_rule'])  # Shows the US holidays rule
```

### Installation

```bash
pip install -e .
```

Dependencies:
- `lark` - DSL parsing
- `holidays` - Holiday provider
- `python-dateutil` - Date/time utilities
- `icalendar` (optional) - ICS export

### DSL Syntax

#### File Structure

```
schedule for <state-1> and <state-2>[, <state-3> ...]:
- <rule>
- <rule>
...
- <state> otherwise
```

#### Rules

**Default state (must be last):**
```
- <state> otherwise
```

**State on scope:**
```
- <state> on <scope>
- <state> on <scope> from <time> to <time>
```

**Exception (sugar):**
```
- <state> on <scope> except on <scope>
```

#### Scopes

**Week buckets:**
- `weekdays` (Mon–Fri)
- `weekends` (Sat–Sun)

**Named days:**
- `monday`, `tuesday`, `wednesday`, `thursday`, `friday`, `saturday`, `sunday`
- Comma-separated lists: `monday, wednesday, friday`

**Specific date:**
- `YYYY-MM-DD` (e.g., `2025-07-04`)

**Date range (inclusive):**
- `YYYY-MM-DD to YYYY-MM-DD` (e.g., `2025-12-24 to 2025-12-26`)

**Monthly ordinal weekday:**
- `first|second|third|fourth|fifth|last <weekday> of the month`
- With month constraint: `fourth thursday of november` (Thanksgiving)

**Holiday set:**
- `US holidays` (all US federal holidays + observed)

**Named holiday:**
- `easter`, `thanksgiving`, `christmas`, etc.

#### Time Formats

**24-hour:**
- `0`, `08:00`, `18:30`, `23:59`

**12-hour:**
- `8am`, `8 a.m.`, `6 PM`, `6:15 p.m.`

**Same-day rule:** End time must be strictly after start time. To span midnight, write two windows:
```
- open on weekdays from 00:00 to 06:00
- open on weekdays from 18:00 to 24:00
```

### Key Concepts

#### Finite States

Each schedule declares 2 or more states (e.g., `open`, `closed`, `maintenance`).

#### Ordered Rules & Last Matching Wins

Rules are evaluated in order. The **last matching rule** determines the active state.

```
schedule for open and closed:
- open on weekdays from 9am to 5pm     # Rule 1
- closed on thanksgiving                # Rule 2 (overrides rule 1 on Thanksgiving)
- closed otherwise                # Default (does not override other rules)
```

#### Timezone Evaluation

All evaluation happens in the schedule's explicit timezone (IANA name).

#### Holiday Provider

Pluggable provider interface. Default: `python-holidays` (US federal holidays + observed).

### API Reference

#### Schedule Class

**Create from DSL:**
```python
schedule = Schedule.from_dsl(dsl_text, timezone="America/New_York")
```

**Create from JSON (IR):**
```python
schedule = Schedule.from_json(ir_dict)
```

#### Query Methods

**`as_of(when) -> str`**

Returns the effective state at a datetime.

```python
state = schedule.as_of(datetime(2025, 7, 2, 9, 0))  # "open"
```

**`next_change(when, horizon=365) -> dict | None`**

Returns next boundary (state change) after `when` within horizon.

```python
change = schedule.next_change(datetime(2025, 7, 2, 9, 0))
# {'at': datetime(...), 'from': 'open', 'to': 'closed'}
```

**`prev_change(when, horizon=365) -> dict | None`**

Returns previous state change before `when`.

**`window_at(when) -> dict`**

Returns the continuous interval containing `when`.

```python
window = schedule.window_at(datetime(2025, 7, 2, 9, 0))
# {'state': 'open', 'start': datetime(..., 8, 0), 'end': datetime(..., 18, 0)}
```

**`list_changes(start, end, limit=10000) -> list[dict]`**

Returns deterministic, exact change points ordered by time.

```python
changes = schedule.list_changes(
    datetime(2025, 7, 1, 0, 0),
    datetime(2025, 7, 31, 23, 59)
)
# [{'at': ..., 'from': 'closed', 'to': 'open'}, ...]
```

**`timeline(start, end, step='15m') -> Iterator[dict]`**

Samples states at regular intervals. MUST include exact change instants even if not aligned to step.

```python
for point in schedule.timeline(start, end, step='1h'):
    print(f"{point['at']}: {point['state']}")
```

**`explain(when) -> dict`**

Trace/diagnostics for why a state applies.

```python
result = schedule.explain(datetime(2025, 7, 4, 11, 0))
print(result['state'])  # "closed"
print(result['matched_rule_index'])  # 2
print(result['matched_rule'])  # Full rule dict
print(result['chain'])  # All rules with match status
```

#### Rendering Methods

**`render_text(style='compact') -> str`**

Human-readable, normalized text. Styles: `'compact'`, `'weekly'`, `'monthly'`.

**Compact:**
```python
print(schedule.render_text('compact'))
# default: closed
# open: weekdays 08:00–18:00
# closed: US holidays (observed)
# timezone: America/New_York; precedence: last-rule-wins; holidays: python_holidays
```

**Weekly summary:**
```python
print(schedule.render_text('weekly'))
# Mon–Fri: 08:00–18:00 open
# Sat: closed
# Sun: closed
# timezone: America/New_York
```

**Monthly highlights:**
```python
print(schedule.render_text('monthly'))
# 3rd Wed each month: 17:00–20:00 open
# Thanksgiving: closed
# Easter: closed
# timezone: America/New_York; holidays: python_holidays
```

#### ICS Export

**`to_ical(options=None) -> str`**

Export to .ics (iCalendar) format.

```python
from openhours import ICSExportOptions

opts = ICSExportOptions(
    mode='exdate',              # 'exdate' or 'overlay'
    include_vtimezone=True,
    prodid='-//MyOrg//ScheduleDSL//EN',
    expand_holidays_years=2     # EXDATE generation horizon
)

ics_content = schedule.to_ical(opts)
with open('schedule.ics', 'w') as f:
    f.write(ics_content)
```

**Export Modes:**
- **`exdate`** (recommended): Injects EXDATE for holiday dates that should be excluded
- **`overlay`**: Exports overlapping VEVENTs for both states; resolution left to consuming UI

### Examples

#### Example 1: Building Hours with Holidays

```python
dsl = """
schedule for open and closed:
- open on weekdays from 8 a.m. to 6 p.m.
- closed on US holidays
- closed otherwise
"""

schedule = Schedule.from_dsl(dsl, "America/New_York")

# Wednesday 9am
dt = datetime(2025, 7, 2, 9, 0)
assert schedule.as_of(dt) == "open"

# Independence Day (Friday)
dt_holiday = datetime(2025, 7, 4, 11, 0)
assert schedule.as_of(dt_holiday) == "closed"
```

#### Example 2: Monthly Meeting + Named Holidays

```python
dsl = """
schedule for open and closed:
- open on third wednesday of the month from 5pm to 8pm
- closed on easter
- closed on thanksgiving
- closed otherwise
"""

schedule = Schedule.from_dsl(dsl, "America/New_York")

# 3rd Wednesday of July 2025 at 5:30pm
dt = datetime(2025, 7, 16, 17, 30)
assert schedule.as_of(dt) == "open"
```

#### Example 3: Overnight Hours (Wrapping Midnight)

```python
dsl = """
schedule for open and closed:
- open on weekdays from 00:00 to 06:00
- open on weekdays from 18:00 to 24:00
- closed otherwise
"""

schedule = Schedule.from_dsl(dsl, "America/New_York")

# Wednesday 11:30pm
dt = datetime(2025, 7, 2, 23, 30)
assert schedule.as_of(dt) == "open"

# Next change is at midnight (close)
next_ch = schedule.next_change(dt)
assert next_ch['to'] == "closed"
```

#### Example 4: Multi-State Schedule

```python
dsl = """
schedule for available, busy, and offline:
- available on weekdays from 9am to 5pm
- busy on weekdays from 12pm to 1pm
- offline on weekends
- offline otherwise
"""

schedule = Schedule.from_dsl(dsl, "America/New_York")

# Monday 10am
assert schedule.as_of(datetime(2025, 7, 7, 10, 0)) == "available"

# Monday 12:30pm (lunch)
assert schedule.as_of(datetime(2025, 7, 7, 12, 30)) == "busy"

# Saturday 10am
assert schedule.as_of(datetime(2025, 7, 12, 10, 0)) == "offline"
```

### Holiday Provider

#### Default Provider (python-holidays)

Supports US federal holidays with observed dates.

**Named holidays:**
- `new years day`, `martin luther king`, `presidents day`, `memorial day`
- `independence day`, `labor day`, `columbus day`, `veterans day`
- `thanksgiving`, `christmas`, `easter`

**Holiday sets:**
- `US holidays` — All US federal holidays (includes observed)

#### Custom Provider

Implement the `HolidayProvider` interface:

```python
from openhours import HolidayProvider, set_default_provider
from datetime import date
from typing import List

class MyHolidayProvider(HolidayProvider):
    @property
    def id(self) -> str:
        return "my_provider"

    @property
    def version(self) -> str:
        return "1.0"

    def has(self, name: str) -> bool:
        # Check if holiday is supported
        return name.lower() in ["my_holiday"]

    def dates(self, name: str, year: int, tz) -> List[date]:
        # Return observed dates for holiday in year
        if name.lower() == "my_holiday":
            return [date(year, 3, 15)]
        raise ValueError(f"Unknown holiday: {name}")

    def set(self, name: str) -> List[str]:
        # Expand holiday set to individual names
        if name.lower() == "my holidays":
            return ["my_holiday"]
        raise ValueError(f"Unknown set: {name}")

# Set as default
set_default_provider(MyHolidayProvider())
```

### Validation & Errors

**Hard errors (schedule rejected):**
- Header declares < 2 states
- `default` names a state not declared
- Rule references unknown state
- Time window end <= start
- Unknown holiday/holiday set

**Warnings:**
- Rule fully shadowed by later rule
- Use of `24:00` (end-of-day)
- Month list that creates no occurrences

### Performance

**Typical performance:**
- `as_of()`: < 1 ms
- `next_change()`: < 5 ms (within 2-week horizon)
- `list_changes()` for 1 month: < 20 ms
- DSL parsing: < 10 ms

**Limits:**
- Practical rule count: ≤ 500 per schedule
- Default EXDATE horizon: 2 years forward
- Complexity: O(R log N) for change enumeration

### Backward Compatibility

The library maintains backward compatibility with the original `OpenHours` JSON-based API:

```python
from openhours import OpenHours  # Legacy API

schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/New_York",
    "weekly": [
        {"weekdays": ["MO", "TU"], "start": "09:00", "end": "17:00"}
    ]
})

print(schedule.is_open(datetime(2025, 7, 7, 10, 0)))  # True
```

### Version

This implementation conforms to **Schedule DSL Spec v0.3**.

Spec header in JSON/ICS: `X-SCHEDULE-SPEC: v0.3`

### License

MIT License - see LICENSE file for details.
