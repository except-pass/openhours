#!/usr/bin/env python3
"""Unit tests for Schedule DSL grammar parsing."""

import unittest
from datetime import datetime
from openhours import Schedule
from openhours.parser import parse_schedule


class TestGrammarParsing(unittest.TestCase):
    """Test cases for DSL grammar parsing, especially the 'otherwise' default rule syntax."""

    def test_default_rule_otherwise(self):
        """Test that 'otherwise' syntax is correctly parsed as default rule."""
        dsl = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed otherwise
"""
        schedule_ir = parse_schedule(dsl, "America/New_York")
        
        # Verify default state is set
        self.assertEqual(schedule_ir.default_state, "closed")
        
        # Verify rules are parsed
        self.assertEqual(len(schedule_ir.rules), 1)
        self.assertEqual(schedule_ir.rules[0].state, "open")

    def test_default_rule_otherwise_with_multiple_rules(self):
        """Test 'otherwise' syntax with multiple rules."""
        dsl = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed on US holidays
- closed otherwise
"""
        schedule_ir = parse_schedule(dsl, "America/New_York")
        
        # Verify default state is set
        self.assertEqual(schedule_ir.default_state, "closed")
        
        # Verify all rules are parsed
        self.assertEqual(len(schedule_ir.rules), 2)
        self.assertEqual(schedule_ir.rules[0].state, "open")
        self.assertEqual(schedule_ir.rules[1].state, "closed")

    def test_default_rule_otherwise_evaluation(self):
        """Test that default rule works correctly in schedule evaluation."""
        dsl = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed otherwise
"""
        schedule = Schedule.from_dsl(dsl, "America/New_York")
        
        # Test weekday during open hours (should be open)
        dt_weekday_open = datetime(2025, 7, 2, 10, 0)  # Wednesday 10am
        self.assertEqual(schedule.as_of(dt_weekday_open), "open")
        
        # Test weekday outside open hours (should be closed - default)
        dt_weekday_closed = datetime(2025, 7, 2, 20, 0)  # Wednesday 8pm
        self.assertEqual(schedule.as_of(dt_weekday_closed), "closed")
        
        # Test weekend (should be closed - default)
        dt_weekend = datetime(2025, 7, 5, 10, 0)  # Saturday 10am
        self.assertEqual(schedule.as_of(dt_weekend), "closed")

    def test_default_rule_otherwise_case_insensitive(self):
        """Test that 'otherwise' keyword is case-insensitive."""
        dsl_upper = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed OTHERWISE
"""
        dsl_mixed = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed Otherwise
"""
        
        schedule_upper = Schedule.from_dsl(dsl_upper, "America/New_York")
        schedule_mixed = Schedule.from_dsl(dsl_mixed, "America/New_York")
        
        # Both should parse successfully
        self.assertEqual(schedule_upper._ir.default_state, "closed")
        self.assertEqual(schedule_mixed._ir.default_state, "closed")

    def test_default_rule_must_be_last(self):
        """Test that default rule can appear last in the schedule."""
        dsl = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed on US holidays
- closed otherwise
"""
        schedule_ir = parse_schedule(dsl, "America/New_York")
        
        # Default should be set
        self.assertEqual(schedule_ir.default_state, "closed")
        
        # Rules should be parsed in order
        self.assertEqual(len(schedule_ir.rules), 2)

    def test_multiple_states_with_otherwise(self):
        """Test 'otherwise' with multiple states."""
        dsl = """schedule for available and busy and offline:
- available on weekdays from 9am to 5pm
- busy on weekdays from 12pm to 1pm
- offline on weekends
- offline otherwise
"""
        schedule_ir = parse_schedule(dsl, "America/New_York")
        
        # Verify default state
        self.assertEqual(schedule_ir.default_state, "offline")
        
        # Verify all rules are parsed
        self.assertEqual(len(schedule_ir.rules), 3)

    def test_otherwise_not_confused_with_state_name(self):
        """Test that 'otherwise' is not confused with a state name."""
        # This should parse correctly - 'otherwise' should be recognized as keyword, not state
        dsl = """schedule for open and closed:
- open on weekdays from 8am to 6pm
- closed otherwise
"""
        schedule_ir = parse_schedule(dsl, "America/New_York")
        
        # Should have default state 'closed', not 'otherwise'
        self.assertEqual(schedule_ir.default_state, "closed")
        self.assertNotEqual(schedule_ir.default_state, "otherwise")


if __name__ == "__main__":
    unittest.main()

