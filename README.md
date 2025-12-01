# OpenHours

A Python library for managing open/closed schedules with DST-safe behavior and iCalendar (RRULE) support.

## Features

- **Weekly recurring schedules** with timezone awareness
- **One-off special hours** for irregular events
- **Closures** (holidays, maintenance windows) with date or datetime precision
- **Overnight windows** (e.g., 22:00-02:00) handled automatically
- **DST-safe** datetime handling using Python's `zoneinfo`
- **JSON serialization/deserialization** for easy storage and transport
- **Optional ICS (iCalendar) import/export** for calendar integration
- **Fast queries**: `is_open()`, `next_open()`, `next_close()`, `next_change()`
- **Interval enumeration**: `open_intervals()`, `closed_intervals()`

## Installation

```bash
pip install openhours
```

For ICS (iCalendar) support:

```bash
pip install openhours[ics]
```

For development:

```bash
pip install openhours[dev]
```

## Quick Start

```python
from openhours import OpenHours
from datetime import datetime

# Define a schedule
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/New_York",
    "weekly": [
        {"weekdays": ["MO", "TU", "WE", "TH", "FR"], "start": "09:00", "end": "17:00"},
        {"weekdays": ["SA"], "start": "10:00", "end": "14:00"}
    ],
    "one_off_open": [
        {"start": "2025-11-10T12:00:00-05:00", "end": "2025-11-10T15:00:00-05:00"}
    ],
    "closures": ["2025-11-27"]  # Thanksgiving
})

# Check if open at a specific time
dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm
print(schedule.is_open(dt))  # True

# Find next open/close times
print(schedule.next_close(dt))  # datetime(2025, 11, 10, 17, 0, 0, tzinfo=...)
print(schedule.next_open(dt))   # datetime(2025, 11, 11, 9, 0, 0, tzinfo=...)

# Get open intervals for a date range
start = datetime(2025, 11, 10, 0, 0)
end = datetime(2025, 11, 11, 0, 0)
for interval_start, interval_end in schedule.open_intervals(start, end):
    print(f"Open: {interval_start} to {interval_end}")
```

## JSON Schema

### Basic Structure

```json
{
  "version": "1",
  "timezone": "America/New_York",
  "weekly": [
    {"weekdays": ["MO", "TU", "WE", "TH", "FR"], "start": "09:00", "end": "17:00"}
  ],
  "one_off_open": [
    {"start": "2025-11-10T12:00:00-05:00", "end": "2025-11-10T15:00:00-05:00"}
  ],
  "closures": ["2025-11-27"],
  "notes": "Optional free-text description"
}
```

### Fields

- **`version`** (required): Schema version, currently `"1"`
- **`timezone`** (required): IANA timezone name (e.g., `"America/New_York"`)
- **`weekly`** (optional): Array of recurring weekly windows
  - `weekdays`: Array of ISO weekday codes (`MO`, `TU`, `WE`, `TH`, `FR`, `SA`, `SU`)
  - `start`: Start time in `HH:MM` format (24-hour)
  - `end`: End time in `HH:MM` format. If `end <= start`, treated as overnight window
- **`one_off_open`** (optional): Array of one-time open intervals
  - `start`: ISO 8601 datetime string
  - `end`: ISO 8601 datetime string
- **`closures`** (optional): Array of closures
  - Date string (`YYYY-MM-DD`): All-day closure
  - Datetime string (ISO 8601): Closure from that instant onward
- **`notes`** (optional): Free-text notes about the schedule

### Overnight Windows

If a weekly window has `end <= start`, it's automatically split into two intervals:

```json
{
  "weekdays": ["FR"],
  "start": "22:00",
  "end": "02:00"
}
```

This creates:
- Friday 22:00 to 23:59:59.999999
- Saturday 00:00 to 02:00

### 24/7 Operation

```json
{
  "weekly": [
    {"weekdays": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"], "start": "00:00", "end": "24:00"}
  ]
}
```

## API Reference

### `OpenHours`

Main class for managing schedules.

#### Class Methods

##### `OpenHours.from_json(data: dict) -> OpenHours`

Create from a JSON-compatible dictionary.

```python
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/New_York",
    "weekly": [...]
})
```

##### `OpenHours.from_ics(ics_text: str) -> OpenHours`

Create from ICS (iCalendar) format. Requires `icalendar` package.

```python
with open("schedule.ics") as f:
    schedule = OpenHours.from_ics(f.read())
```

#### Instance Methods

##### `to_json() -> dict`

Export to JSON-compatible dictionary.

```python
data = schedule.to_json()
```

##### `to_ics(name: str = "Open Hours") -> str`

Export to ICS format. Requires `icalendar` package.

```python
ics_content = schedule.to_ics(name="Store Hours")
```

##### `is_open(dt: datetime) -> bool`

Check if open at a given datetime.

```python
schedule.is_open(datetime(2025, 11, 10, 14, 0))  # True or False
```

##### `next_open(dt: datetime) -> datetime | None`

Find next open instant after `dt`.

```python
next_dt = schedule.next_open(datetime(2025, 11, 10, 18, 0))
```

Returns `None` if no open time within lookahead period (default 365 days).

##### `next_close(dt: datetime) -> datetime | None`

Find next close instant after `dt`.

```python
next_dt = schedule.next_close(datetime(2025, 11, 10, 14, 0))
```

##### `next_change(dt: datetime) -> datetime | None`

Find next state change (open↔closed) after `dt`.

```python
next_dt = schedule.next_change(datetime(2025, 11, 10, 14, 0))
```

##### `open_intervals(start: datetime, end: datetime) -> Iterable[Tuple[datetime, datetime]]`

Generate open intervals within `[start, end)`.

```python
for interval_start, interval_end in schedule.open_intervals(start, end):
    print(f"Open: {interval_start} to {interval_end}")
```

##### `closed_intervals(start: datetime, end: datetime) -> Iterable[Tuple[datetime, datetime]]`

Generate closed intervals within `[start, end)`.

```python
for interval_start, interval_end in schedule.closed_intervals(start, end):
    print(f"Closed: {interval_start} to {interval_end}")
```

#### Mutator Methods

##### `add_weekly(weekdays: list[str], start_hhmm: str, end_hhmm: str) -> None`

Add a weekly recurring window.

```python
schedule.add_weekly(["SA", "SU"], "10:00", "16:00")
```

##### `add_one_off_open(start: datetime, end: datetime) -> None`

Add a one-time open interval.

```python
schedule.add_one_off_open(
    datetime(2025, 12, 24, 9, 0),
    datetime(2025, 12, 24, 13, 0)
)
```

##### `add_closure(when: datetime | str) -> None`

Add a closure.

```python
schedule.add_closure("2025-12-25")  # All-day
schedule.add_closure(datetime(2025, 12, 24, 13, 0))  # From instant onward
```

### Properties

##### `tz: ZoneInfo`

Get the schedule's timezone.

```python
tz = schedule.tz  # ZoneInfo('America/New_York')
```

## Usage Examples

### Standard Retail Hours

```python
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/New_York",
    "weekly": [
        {"weekdays": ["MO", "TU", "WE", "TH", "FR"], "start": "09:00", "end": "17:00"},
        {"weekdays": ["SA"], "start": "10:00", "end": "14:00"}
    ],
    "one_off_open": [],
    "closures": ["2025-11-27", "2025-12-25"]  # Thanksgiving, Christmas
})
```

### 24/7 with Maintenance Windows

```python
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "UTC",
    "weekly": [
        {"weekdays": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"], "start": "00:00", "end": "24:00"}
    ],
    "one_off_open": [],
    "closures": [
        "2025-11-09T02:00:00Z"  # Maintenance starting at 2am UTC
    ]
})
```

### Bar/Restaurant with Late Hours

```python
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/Los_Angeles",
    "weekly": [
        {"weekdays": ["MO", "TU", "WE", "TH"], "start": "17:00", "end": "23:00"},
        {"weekdays": ["FR", "SA"], "start": "17:00", "end": "02:00"}  # Overnight
    ],
    "one_off_open": [],
    "closures": []
})
```

### Building Access with Special Event

```python
schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/Chicago",
    "weekly": [
        {"weekdays": ["MO", "TU", "WE", "TH", "FR"], "start": "08:00", "end": "18:00"}
    ],
    "one_off_open": [
        # Special Saturday event
        {"start": "2025-11-16T10:00:00-06:00", "end": "2025-11-16T16:00:00-06:00"}
    ],
    "closures": ["2025-11-27"]
})
```

## DST Handling

OpenHours is fully DST-aware using Python's `zoneinfo` (or `backports.zoneinfo` for Python < 3.9).

### Spring Forward (Non-existent Time)

When clocks spring forward (e.g., 2am → 3am), non-existent local times are handled gracefully by shifting to the next valid instant.

### Fall Back (Ambiguous Time)

When clocks fall back (e.g., 2am → 1am), ambiguous times use `fold=0` (first occurrence) by default.

### Example

```python
from datetime import datetime
from zoneinfo import ZoneInfo

schedule = OpenHours.from_json({
    "version": "1",
    "timezone": "America/New_York",
    "weekly": [
        {"weekdays": ["SU"], "start": "01:00", "end": "04:00"}
    ],
    "one_off_open": [],
    "closures": []
})

# DST starts on March 9, 2025 at 2am (spring forward)
dt = datetime(2025, 3, 9, 3, 30, tzinfo=ZoneInfo("America/New_York"))
schedule.is_open(dt)  # True - window continues through DST
```

## Testing

Run tests with pytest:

```bash
pytest
```

With coverage:

```bash
pytest --cov=openhours --cov-report=term-missing
```

## Type Checking

The library is fully type-annotated and can be checked with mypy:

```bash
mypy openhours --strict
```

## Performance

Typical performance on modern hardware:

- `is_open()`: < 1 ms
- `next_change()`: < 2 ms (within 2-week horizon)
- `open_intervals()` for 1 month: < 15 ms

Results are cached per-date for improved performance with repeated queries.

## Error Handling

The library raises specific exceptions for different error conditions:

- `InvalidTimezoneError`: Invalid IANA timezone name
- `InvalidWeekdayError`: Invalid weekday code
- `InvalidTimeFormatError`: Invalid time format (expected HH:MM)
- `InvalidIntervalError`: Invalid interval (start >= end)
- `InvalidSchemaError`: JSON schema validation failure

All exceptions inherit from `OpenHoursError` and include a machine-readable `code` attribute.

```python
from openhours import OpenHours, OpenHoursError, InvalidTimezoneError

try:
    schedule = OpenHours.from_json({"version": "1", "timezone": "Invalid/TZ"})
except InvalidTimezoneError as e:
    print(e.code)  # "TZ_NOT_FOUND"
    print(e.message)  # "Invalid timezone: Invalid/TZ"
```

## ICS (iCalendar) Support

ICS import/export is optional and requires the `icalendar` package:

```bash
pip install openhours[ics]
```

### Export to ICS

```python
schedule = OpenHours.from_json({...})
ics_content = schedule.to_ics(name="Store Hours")

with open("schedule.ics", "w") as f:
    f.write(ics_content)
```

### Import from ICS

```python
with open("schedule.ics") as f:
    schedule = OpenHours.from_ics(f.read())
```

**Note**: ICS is a lossy format for some features (e.g., "instant closure onward" semantics). Export/import may not be perfectly symmetric.

## License

MIT License - see LICENSE file for details.

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass and coverage remains high
5. Submit a pull request

## Changelog

### 1.0.0 (2025-11-05)

- Initial release
- Weekly recurring schedules
- One-off open intervals
- Closures (date and datetime)
- Overnight window support
- DST-safe handling
- JSON serialization
- Optional ICS import/export
- Query methods: is_open, next_open, next_close, next_change
- Interval enumeration: open_intervals, closed_intervals
- Mutator methods: add_weekly, add_one_off_open, add_closure
