# OpenHours JSON Schema Reference

Complete specification for defining schedules using JSON.

## Table of Contents
- [Schema Overview](#schema-overview)
- [Required Fields](#required-fields)
- [Optional Fields](#optional-fields)
- [Field Specifications](#field-specifications)
- [Complete Examples](#complete-examples)
- [Validation Rules](#validation-rules)

## Schema Overview

```json
{
  "version": "1",
  "timezone": "IANA_TIMEZONE",
  "weekly": [ /* array of weekly windows */ ],
  "one_off_open": [ /* array of one-time open intervals */ ],
  "closures": [ /* array of closure dates/times */ ],
  "notes": "optional description"
}
```

## Required Fields

### `version`
- **Type**: String
- **Required**: Yes
- **Values**: `"1"` (current schema version)
- **Description**: Schema version identifier

```json
{
  "version": "1"
}
```

### `timezone`
- **Type**: String
- **Required**: Yes
- **Values**: Any valid IANA timezone name
- **Description**: Base timezone for the schedule
- **Examples**: `"America/New_York"`, `"UTC"`, `"Europe/London"`, `"Asia/Tokyo"`

```json
{
  "timezone": "America/New_York"
}
```

**Common Timezones**:
- North America: `America/New_York`, `America/Chicago`, `America/Denver`, `America/Los_Angeles`
- Europe: `Europe/London`, `Europe/Paris`, `Europe/Berlin`, `Europe/Moscow`
- Asia: `Asia/Tokyo`, `Asia/Shanghai`, `Asia/Dubai`, `Asia/Kolkata`
- Australia: `Australia/Sydney`, `Australia/Melbourne`
- UTC: `UTC`

## Optional Fields

### `weekly`
- **Type**: Array of weekly window objects
- **Required**: No (defaults to empty array)
- **Description**: Recurring weekly open windows

#### Weekly Window Object

```json
{
  "weekdays": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"],
  "start": "HH:MM",
  "end": "HH:MM"
}
```

**Fields**:
- `weekdays` (required): Array of ISO weekday codes
  - Valid codes: `"MO"`, `"TU"`, `"WE"`, `"TH"`, `"FR"`, `"SA"`, `"SU"`
  - Order doesn't matter
  - Can specify any combination

- `start` (required): Start time in 24-hour format
  - Format: `"HH:MM"` or `"HH:MM:SS"`
  - Range: `00:00` to `23:59`
  - Examples: `"09:00"`, `"14:30"`, `"23:45"`

- `end` (required): End time in 24-hour format
  - Format: `"HH:MM"` or `"HH:MM:SS"`
  - Range: `00:00` to `24:00`
  - Special: `"24:00"` means midnight (end of day)
  - **Overnight**: If `end <= start`, treated as overnight window

**Examples**:

Standard business hours:
```json
{
  "weekdays": ["MO", "TU", "WE", "TH", "FR"],
  "start": "09:00",
  "end": "17:00"
}
```

Weekend hours:
```json
{
  "weekdays": ["SA", "SU"],
  "start": "10:00",
  "end": "14:00"
}
```

Overnight window (Friday night to Saturday morning):
```json
{
  "weekdays": ["FR"],
  "start": "22:00",
  "end": "02:00"
}
```

24-hour window:
```json
{
  "weekdays": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"],
  "start": "00:00",
  "end": "24:00"
}
```

### `one_off_open`
- **Type**: Array of one-time open interval objects
- **Required**: No (defaults to empty array)
- **Description**: Special one-time open periods

#### One-Off Open Object

```json
{
  "start": "YYYY-MM-DDTHH:MM:SS±HH:MM",
  "end": "YYYY-MM-DDTHH:MM:SS±HH:MM"
}
```

**Fields**:
- `start` (required): ISO 8601 datetime
  - Format: `"YYYY-MM-DDTHH:MM:SS"` (naive) or with timezone offset
  - Naive datetimes interpreted in schedule timezone
  - Examples:
    - `"2025-12-24T09:00:00"` (naive)
    - `"2025-12-24T09:00:00-05:00"` (with offset)
    - `"2025-12-24T09:00:00Z"` (UTC)

- `end` (required): ISO 8601 datetime
  - Must be after `start`
  - Same format as `start`

**Examples**:

Special Saturday opening:
```json
{
  "start": "2025-11-16T12:00:00-05:00",
  "end": "2025-11-16T16:00:00-05:00"
}
```

Holiday special hours:
```json
{
  "start": "2025-12-24T09:00:00",
  "end": "2025-12-24T13:00:00"
}
```

### `closures`
- **Type**: Array of strings (dates or datetimes)
- **Required**: No (defaults to empty array)
- **Description**: Closures (holidays, maintenance, etc.)

#### Closure Formats

**Date-only** (full-day closure):
```json
"YYYY-MM-DD"
```
- Entire day is closed (local midnight to local midnight)
- Examples: `"2025-12-25"`, `"2025-11-27"`

**DateTime** (instant closure):
```json
"YYYY-MM-DDTHH:MM:SS±HH:MM"
```
- Closes from this instant until end of normally-scheduled open interval
- Examples:
  - `"2025-12-24T13:00:00-05:00"` (close at 1pm)
  - `"2025-01-01T00:00:00"` (close from midnight)

**Examples**:

Full-day closures (holidays):
```json
"closures": [
  "2025-12-25",  // Christmas
  "2025-12-26",  // Boxing Day
  "2026-01-01"   // New Year's Day
]
```

Instant closure (emergency):
```json
"closures": [
  "2025-11-15T14:30:00-05:00"  // Close from 2:30pm onward
]
```

Mixed closures:
```json
"closures": [
  "2025-12-25",                      // Full day
  "2025-12-24T13:00:00-05:00"       // Close at 1pm
]
```

### `notes`
- **Type**: String
- **Required**: No
- **Description**: Free-text description or notes

```json
{
  "notes": "Store hours for Main Street location. Updated Nov 2025."
}
```

## Complete Examples

### Example 1: Standard Retail Store

```json
{
  "version": "1",
  "timezone": "America/New_York",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR"],
      "start": "09:00",
      "end": "21:00"
    },
    {
      "weekdays": ["SA"],
      "start": "10:00",
      "end": "18:00"
    },
    {
      "weekdays": ["SU"],
      "start": "12:00",
      "end": "17:00"
    }
  ],
  "one_off_open": [],
  "closures": [
    "2025-12-25",
    "2026-01-01"
  ],
  "notes": "Regular store hours with Sunday opening"
}
```

### Example 2: 24/7 Service with Maintenance

```json
{
  "version": "1",
  "timezone": "UTC",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"],
      "start": "00:00",
      "end": "24:00"
    }
  ],
  "one_off_open": [],
  "closures": [
    "2025-12-01T02:00:00Z"
  ],
  "notes": "24/7 API availability with scheduled maintenance Dec 1 at 2am UTC"
}
```

### Example 3: Restaurant with Late Night

```json
{
  "version": "1",
  "timezone": "America/Los_Angeles",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH"],
      "start": "11:00",
      "end": "22:00"
    },
    {
      "weekdays": ["FR", "SA"],
      "start": "11:00",
      "end": "02:00"
    }
  ],
  "one_off_open": [
    {
      "start": "2025-12-31T17:00:00-08:00",
      "end": "2026-01-01T02:00:00-08:00"
    }
  ],
  "closures": [
    "2025-12-25"
  ],
  "notes": "New Year's Eve special hours"
}
```

### Example 4: Office Building Access

```json
{
  "version": "1",
  "timezone": "America/Chicago",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR"],
      "start": "06:00",
      "end": "20:00"
    }
  ],
  "one_off_open": [
    {
      "start": "2025-11-16T08:00:00-06:00",
      "end": "2025-11-16T14:00:00-06:00"
    }
  ],
  "closures": [
    "2025-11-27",
    "2025-11-28",
    "2025-12-24",
    "2025-12-25",
    "2026-01-01"
  ],
  "notes": "Building access hours with holiday closures and special Saturday event"
}
```

### Example 5: Gym with Split Hours

```json
{
  "version": "1",
  "timezone": "America/Denver",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR"],
      "start": "05:00",
      "end": "11:00"
    },
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR"],
      "start": "16:00",
      "end": "22:00"
    },
    {
      "weekdays": ["SA", "SU"],
      "start": "07:00",
      "end": "19:00"
    }
  ],
  "one_off_open": [],
  "closures": [
    "2025-12-25",
    "2026-01-01"
  ],
  "notes": "Peak hours morning and evening weekdays, full day weekends"
}
```

### Example 6: Seasonal Business

```json
{
  "version": "1",
  "timezone": "America/New_York",
  "weekly": [
    {
      "weekdays": ["TU", "WE", "TH", "FR", "SA", "SU"],
      "start": "10:00",
      "end": "18:00"
    }
  ],
  "one_off_open": [
    {
      "start": "2025-05-25T09:00:00-04:00",
      "end": "2025-05-25T20:00:00-04:00"
    },
    {
      "start": "2025-07-04T09:00:00-04:00",
      "end": "2025-07-04T20:00:00-04:00"
    }
  ],
  "closures": [
    "2025-11-27"
  ],
  "notes": "Summer season hours (May-Sept), closed Mondays, extended hours for Memorial Day and July 4th"
}
```

### Example 7: International Support Hours

```json
{
  "version": "1",
  "timezone": "UTC",
  "weekly": [
    {
      "weekdays": ["MO", "TU", "WE", "TH", "FR"],
      "start": "08:00",
      "end": "20:00"
    }
  ],
  "one_off_open": [],
  "closures": [
    "2025-12-25",
    "2025-12-26",
    "2026-01-01"
  ],
  "notes": "Customer support available 8am-8pm UTC weekdays"
}
```

## Validation Rules

### Field Validation

1. **version**
   - Must be `"1"`
   - Type: string

2. **timezone**
   - Must be valid IANA timezone
   - Common mistake: `"EST"` is not valid, use `"America/New_York"`

3. **weekdays**
   - Must be non-empty array
   - Each element must be one of: `MO`, `TU`, `WE`, `TH`, `FR`, `SA`, `SU`
   - No duplicates

4. **Time format**
   - Must be `HH:MM` or `HH:MM:SS`
   - Hours: 00-23 (or 24 for end time)
   - Minutes: 00-59
   - Seconds: 00-59

5. **DateTime format**
   - Must be valid ISO 8601
   - Can be naive or timezone-aware
   - Naive datetimes interpreted in schedule timezone

6. **one_off_open intervals**
   - `start` must be before `end`
   - Raises `InvalidIntervalError` if `start >= end`

### Common Mistakes

❌ **Invalid timezone**:
```json
{
  "timezone": "EST"  // Use "America/New_York"
}
```

❌ **Invalid weekday**:
```json
{
  "weekdays": ["Mon", "Tue"]  // Use ["MO", "TU"]
}
```

❌ **Invalid time format**:
```json
{
  "start": "9:00"  // Use "09:00"
}
```

❌ **Invalid 24-hour time**:
```json
{
  "start": "24:00"  // Can only use 24:00 for end time
}
```

❌ **Backwards interval**:
```json
{
  "start": "2025-12-25T14:00:00",
  "end": "2025-12-25T09:00:00"  // End before start
}
```

## Testing Your JSON

Use Python to validate:

```python
from openhours import OpenHours
import json

# Load from file
with open('schedule.json') as f:
    data = json.load(f)

try:
    schedule = OpenHours.from_json(data)
    print("✓ Schedule is valid!")

    # Test a datetime
    from datetime import datetime
    dt = datetime(2025, 11, 10, 14, 0)
    print(f"Open at {dt}? {schedule.is_open(dt)}")

except Exception as e:
    print(f"✗ Error: {e}")
```

## JSON Schema (for validators)

For tools that support JSON Schema validation:

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "OpenHours Schedule",
  "type": "object",
  "required": ["version", "timezone"],
  "properties": {
    "version": {
      "type": "string",
      "const": "1"
    },
    "timezone": {
      "type": "string",
      "description": "IANA timezone name"
    },
    "weekly": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["weekdays", "start", "end"],
        "properties": {
          "weekdays": {
            "type": "array",
            "items": {
              "type": "string",
              "enum": ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
            },
            "minItems": 1,
            "uniqueItems": true
          },
          "start": {
            "type": "string",
            "pattern": "^([0-1][0-9]|2[0-3]):[0-5][0-9](:[0-5][0-9])?$"
          },
          "end": {
            "type": "string",
            "pattern": "^([0-1][0-9]|2[0-4]):[0-5][0-9](:[0-5][0-9])?$"
          }
        }
      }
    },
    "one_off_open": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["start", "end"],
        "properties": {
          "start": {
            "type": "string",
            "format": "date-time"
          },
          "end": {
            "type": "string",
            "format": "date-time"
          }
        }
      }
    },
    "closures": {
      "type": "array",
      "items": {
        "type": "string"
      }
    },
    "notes": {
      "type": "string"
    }
  }
}
```
