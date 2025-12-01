#!/usr/bin/env python3
"""OpenHours CLI - Validate, test, and build schedules from JSON."""

import sys
import json
import argparse
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

try:
    from zoneinfo import ZoneInfo
except ImportError:
    from backports.zoneinfo import ZoneInfo  # type: ignore

from openhours import OpenHours, OpenHoursError


def validate_schedule(json_path: str) -> bool:
    """Validate a schedule JSON file.

    Args:
        json_path: Path to JSON file.

    Returns:
        True if valid, False otherwise.
    """
    try:
        with open(json_path) as f:
            data = json.load(f)

        schedule = OpenHours.from_json(data)

        print(f"✓ Schedule is valid!")
        print(f"  Timezone: {schedule.tz}")
        print(f"  Weekly windows: {len(schedule._schedule.weekly)}")
        print(f"  One-off opens: {len(schedule._schedule.one_off_open)}")
        print(f"  Closures: {len(schedule._schedule.closures)}")

        if schedule._schedule.notes:
            print(f"  Notes: {schedule._schedule.notes}")

        return True

    except FileNotFoundError:
        print(f"✗ File not found: {json_path}")
        return False
    except json.JSONDecodeError as e:
        print(f"✗ Invalid JSON: {e}")
        return False
    except OpenHoursError as e:
        print(f"✗ Invalid schedule: {e}")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def test_schedule(json_path: str, test_datetime: Optional[str] = None) -> bool:
    """Test a schedule with a specific datetime.

    Args:
        json_path: Path to JSON file.
        test_datetime: ISO datetime string or "now". Defaults to "now".

    Returns:
        True if successful, False otherwise.
    """
    try:
        with open(json_path) as f:
            data = json.load(f)

        schedule = OpenHours.from_json(data)

        # Parse test datetime
        if test_datetime is None or test_datetime == "now":
            dt = datetime.now(schedule.tz)
            print(f"Testing with current time: {dt}")
        else:
            dt = datetime.fromisoformat(test_datetime)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=schedule.tz)
            print(f"Testing with: {dt}")

        # Check if open
        is_open = schedule.is_open(dt)
        print(f"\n{'OPEN' if is_open else 'CLOSED'} at {dt.strftime('%Y-%m-%d %H:%M %Z')}")

        # Show next transitions
        if is_open:
            next_close = schedule.next_close(dt)
            if next_close:
                duration = next_close - dt
                hours = duration.total_seconds() / 3600
                print(f"  Next close: {next_close.strftime('%Y-%m-%d %H:%M %Z')}")
                print(f"  Time until close: {hours:.1f} hours")
        else:
            next_open = schedule.next_open(dt)
            if next_open:
                duration = next_open - dt
                hours = duration.total_seconds() / 3600
                print(f"  Next open: {next_open.strftime('%Y-%m-%d %H:%M %Z')}")
                print(f"  Time until open: {hours:.1f} hours")

        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def show_week(json_path: str, start_date: Optional[str] = None) -> bool:
    """Show schedule for a week.

    Args:
        json_path: Path to JSON file.
        start_date: ISO date string. Defaults to today.

    Returns:
        True if successful, False otherwise.
    """
    try:
        with open(json_path) as f:
            data = json.load(f)

        schedule = OpenHours.from_json(data)

        # Parse start date
        if start_date:
            start_dt = datetime.fromisoformat(start_date).replace(tzinfo=schedule.tz)
        else:
            start_dt = datetime.now(schedule.tz).replace(hour=0, minute=0, second=0, microsecond=0)

        print(f"\nSchedule for week starting {start_dt.strftime('%Y-%m-%d')}:")
        print("-" * 60)

        # Show each day
        for day_offset in range(7):
            day_start = start_dt + timedelta(days=day_offset)
            day_end = day_start + timedelta(days=1)

            # Get open intervals for this day
            intervals = list(schedule.open_intervals(day_start, day_end))

            day_name = day_start.strftime("%A, %b %d")

            if not intervals:
                print(f"{day_name:<25} CLOSED")
            else:
                first = True
                for interval_start, interval_end in intervals:
                    time_range = f"{interval_start.strftime('%H:%M')} - {interval_end.strftime('%H:%M')}"
                    if first:
                        print(f"{day_name:<25} {time_range}")
                        first = False
                    else:
                        print(f"{'':<25} {time_range}")

        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def create_template(output_path: str, template_type: str = "basic") -> bool:
    """Create a template schedule JSON file.

    Args:
        output_path: Path to output JSON file.
        template_type: Type of template (basic, retail, 24-7, restaurant).

    Returns:
        True if successful, False otherwise.
    """
    templates = {
        "basic": {
            "version": "1",
            "timezone": "America/New_York",
            "weekly": [
                {
                    "weekdays": ["MO", "TU", "WE", "TH", "FR"],
                    "start": "09:00",
                    "end": "17:00"
                }
            ],
            "one_off_open": [],
            "closures": [],
            "notes": "Basic Mon-Fri 9-5 schedule"
        },
        "retail": {
            "version": "1",
            "timezone": "America/New_York",
            "weekly": [
                {
                    "weekdays": ["MO", "TU", "WE", "TH", "FR"],
                    "start": "10:00",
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
            "closures": ["2025-12-25", "2026-01-01"],
            "notes": "Retail store hours"
        },
        "24-7": {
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
            "closures": [],
            "notes": "24/7 availability"
        },
        "restaurant": {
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
                },
                {
                    "weekdays": ["SU"],
                    "start": "10:00",
                    "end": "21:00"
                }
            ],
            "one_off_open": [],
            "closures": ["2025-12-25"],
            "notes": "Restaurant hours with late night Friday/Saturday"
        }
    }

    if template_type not in templates:
        print(f"✗ Unknown template type: {template_type}")
        print(f"  Available: {', '.join(templates.keys())}")
        return False

    try:
        with open(output_path, 'w') as f:
            json.dump(templates[template_type], f, indent=2)

        print(f"✓ Created {template_type} template: {output_path}")
        return True

    except Exception as e:
        print(f"✗ Error: {e}")
        return False


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="OpenHours CLI - Validate, test, and build schedules",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate a schedule
  openhours validate schedule.json

  # Test if open now
  openhours test schedule.json

  # Test at specific time
  openhours test schedule.json --datetime "2025-12-25T14:00:00"

  # Show week view
  openhours week schedule.json

  # Create template
  openhours create schedule.json --template retail
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to execute')

    # Validate command
    validate_parser = subparsers.add_parser('validate', help='Validate a schedule JSON file')
    validate_parser.add_argument('file', help='Path to JSON file')

    # Test command
    test_parser = subparsers.add_parser('test', help='Test schedule at a specific time')
    test_parser.add_argument('file', help='Path to JSON file')
    test_parser.add_argument('--datetime', '-d', help='ISO datetime or "now" (default: now)')

    # Week command
    week_parser = subparsers.add_parser('week', help='Show schedule for a week')
    week_parser.add_argument('file', help='Path to JSON file')
    week_parser.add_argument('--start', '-s', help='Start date (YYYY-MM-DD)')

    # Create command
    create_parser = subparsers.add_parser('create', help='Create a template schedule')
    create_parser.add_argument('file', help='Output JSON file path')
    create_parser.add_argument('--template', '-t', default='basic',
                               choices=['basic', 'retail', '24-7', 'restaurant'],
                               help='Template type (default: basic)')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    # Execute command
    success = False

    if args.command == 'validate':
        success = validate_schedule(args.file)
    elif args.command == 'test':
        success = test_schedule(args.file, args.datetime)
    elif args.command == 'week':
        success = show_week(args.file, args.start)
    elif args.command == 'create':
        success = create_template(args.file, args.template)

    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())
