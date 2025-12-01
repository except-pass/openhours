#!/usr/bin/env python3
"""Test examples from Schedule DSL spec v0.3."""

from datetime import datetime
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from openhours import Schedule


def test_example1_baseline():
    """Test baseline example from spec section 10.1."""
    print("\n=== Example 1: Baseline ===")

    dsl_path = Path(__file__).parent / "example1_baseline.dsl"
    dsl_text = dsl_path.read_text()

    schedule = Schedule.from_dsl(dsl_text, "America/New_York")

    # Query API (2025-07-02 09:00 local, Wed)
    dt = datetime(2025, 7, 2, 9, 0)
    print(f"as_of({dt}): {schedule.as_of(dt)}")
    assert schedule.as_of(dt) == "open"

    window = schedule.window_at(dt)
    print(f"window_at({dt}):")
    print(f"  state: {window['state']}")
    print(f"  start: {window['start']}")
    print(f"  end: {window['end']}")

    next_ch = schedule.next_change(dt)
    print(f"next_change({dt}):")
    print(f"  at: {next_ch['at']}")
    print(f"  from: {next_ch['from']}")
    print(f"  to: {next_ch['to']}")

    # Query on Independence Day (2025-07-04, Friday)
    dt_holiday = datetime(2025, 7, 4, 11, 0)
    print(f"\nas_of({dt_holiday}): {schedule.as_of(dt_holiday)}")
    assert schedule.as_of(dt_holiday) == "closed"

    explain_result = schedule.explain(dt_holiday)
    print(f"explain({dt_holiday}):")
    print(f"  state: {explain_result['state']}")
    print(f"  matched_rule: {explain_result['matched_rule']}")

    # Render text
    print(f"\nrender_text('compact'):")
    print(schedule.render_text('compact'))


def test_example2_monthly_ordinal():
    """Test monthly ordinal example from spec section 10.2."""
    print("\n=== Example 2: Monthly Ordinal & Named Holidays ===")

    dsl_path = Path(__file__).parent / "example2_monthly_ordinal.dsl"
    dsl_text = dsl_path.read_text()

    schedule = Schedule.from_dsl(dsl_text, "America/New_York")

    # Query API (2025-07-16 17:30 local, 3rd Wed of July)
    dt = datetime(2025, 7, 16, 17, 30)
    print(f"as_of({dt}): {schedule.as_of(dt)}")
    assert schedule.as_of(dt) == "open"

    next_ch = schedule.next_change(dt)
    print(f"next_change({dt}):")
    print(f"  at: {next_ch['at']}")
    print(f"  from: {next_ch['from']}")
    print(f"  to: {next_ch['to']}")

    # Render text
    print(f"\nrender_text('monthly'):")
    print(schedule.render_text('monthly'))


def test_example3_wrapping_midnight():
    """Test wrapping midnight example from spec section 10.3."""
    print("\n=== Example 3: Wrapping Midnight (Two Windows) ===")

    dsl_path = Path(__file__).parent / "example3_wrapping_midnight.dsl"
    dsl_text = dsl_path.read_text()

    schedule = Schedule.from_dsl(dsl_text, "America/New_York")

    # Query API (2025-07-02 23:30 local, Wed)
    dt = datetime(2025, 7, 2, 23, 30)
    print(f"as_of({dt}): {schedule.as_of(dt)}")
    assert schedule.as_of(dt) == "open"

    next_ch = schedule.next_change(dt)
    print(f"next_change({dt}):")
    print(f"  at: {next_ch['at']}")
    print(f"  from: {next_ch['from']}")
    print(f"  to: {next_ch['to']}")

    # Render text
    print(f"\nrender_text('weekly'):")
    print(schedule.render_text('weekly'))


if __name__ == "__main__":
    test_example1_baseline()
    test_example2_monthly_ordinal()
    test_example3_wrapping_midnight()
    print("\n✓ All examples passed!")
