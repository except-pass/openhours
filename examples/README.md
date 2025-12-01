# OpenHours Example Schedules

This directory contains example JSON schedules for common use cases.

## Available Examples

### 1. `retail_store.json`
Standard retail store with:
- Weekday hours: 10am-9pm
- Saturday: 10am-6pm
- Sunday: 12pm-5pm
- Holiday closures: Christmas, New Year's Day

**Use case**: Shopping mall stores, clothing retailers

### 2. `restaurant_late_night.json`
Restaurant with late-night weekend hours:
- Mon-Thu: 11am-10pm
- Fri-Sat: 11am-2am (overnight)
- Sunday: 10am-9pm (brunch hours)
- Special: New Year's Eve extended hours
- Closed: Christmas Day

**Use case**: Casual dining, bars & grills

### 3. `24_7_api_service.json`
24/7 availability with maintenance:
- Always open
- Scheduled maintenance: Dec 1 at 2am UTC
- UTC timezone (no DST)

**Use case**: API services, cloud platforms, monitoring systems

### 4. `office_building.json`
Office building access:
- Weekdays: 6am-8pm
- Weekends: Closed (except special events)
- Special event: Nov 16, 8am-2pm
- Holiday closures: Thanksgiving week, Christmas, New Year

**Use case**: Corporate offices, co-working spaces

### 5. `gym_split_hours.json`
Fitness center with peak hours:
- Weekday mornings: 5am-11am
- Weekday evenings: 4pm-10pm
- Weekends: 7am-7pm (continuous)
- Closed: Christmas, New Year's Day

**Use case**: Gyms, fitness studios

### 6. `customer_support.json`
Global customer support:
- Weekdays: 8am-8pm UTC
- Saturday: 10am-4pm UTC
- Sunday: Closed
- Holiday closures: Christmas, Boxing Day, New Year

**Use case**: International support teams, help desks

### 7. `library.json`
Public library:
- Mon-Thu: 10am-8pm (extended hours)
- Fri-Sat: 10am-5pm
- Sunday: 1pm-5pm
- Multiple holiday closures

**Use case**: Libraries, community centers

## Using These Examples

### Validate an Example

```bash
python openhours/cli.py validate openhours/examples/retail_store.json
```

### Test if Open Now

```bash
python openhours/cli.py test openhours/examples/restaurant_late_night.json
```

### Show Week View

```bash
python openhours/cli.py week openhours/examples/office_building.json
```

### Use in Python

```python
import json
from openhours import OpenHours

# Load example
with open('openhours/examples/retail_store.json') as f:
    data = json.load(f)

schedule = OpenHours.from_json(data)

# Check if open
from datetime import datetime
dt = datetime(2025, 11, 10, 14, 0)  # Monday 2pm
print(schedule.is_open(dt))  # True
```

## Customizing Examples

Copy any example and modify it for your needs:

```bash
# Copy and customize
cp openhours/examples/retail_store.json my_schedule.json

# Edit my_schedule.json
# Then validate
python openhours/cli.py validate my_schedule.json
```

## Creating From Templates

Use the CLI to create new schedules:

```bash
# Basic Mon-Fri 9-5
python openhours/cli.py create my_schedule.json --template basic

# Retail template
python openhours/cli.py create my_schedule.json --template retail

# 24/7 template
python openhours/cli.py create my_schedule.json --template 24-7

# Restaurant template
python openhours/cli.py create my_schedule.json --template restaurant
```

## Common Modifications

### Change Timezone

```json
{
  "timezone": "America/Los_Angeles"  // Change to your timezone
}
```

### Add Holiday Closures

```json
{
  "closures": [
    "2025-12-25",          // Christmas
    "2026-01-01",          // New Year
    "2025-07-04"           // July 4th
  ]
}
```

### Add Special Hours

```json
{
  "one_off_open": [
    {
      "start": "2025-12-24T09:00:00-05:00",
      "end": "2025-12-24T13:00:00-05:00"
    }
  ]
}
```

### Create Overnight Hours

```json
{
  "weekdays": ["FR", "SA"],
  "start": "22:00",
  "end": "02:00"  // Ends at 2am next day
}
```

## See Also

- [JSON Schema Reference](../JSON_SCHEMA_REFERENCE.md) - Complete specification
- [Main README](../../README_OPENHOURS.md) - Library documentation
