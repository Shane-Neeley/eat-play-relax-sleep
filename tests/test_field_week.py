from datetime import date
from unittest import TestCase

from scripts.field_week import observed_sample, window_end


class FieldWeekTests(TestCase):
    def test_one_observer_can_dominate_an_incomplete_page(self):
        def record(i, uid):
            return {"id": i, "user": {"id": uid}, "observed_on": "2026-12-02"}

        page = [record(1, 7), record(2, 7), record(2, 7), record(3, 8), record(4, None)]
        summary = observed_sample({"results": page, "total_results": 106})
        self.assertFalse(summary["complete_sample"])
        self.assertEqual(summary["other_accounts_reports_in_sample"], 1)
        self.assertEqual(summary["observer_days_in_sample"], 2)
        self.assertEqual(summary["sample_size"], 4)

    def test_empty_coverage_and_inconsistent_response(self):
        self.assertEqual(observed_sample({"results": [], "total_results": 0})["reports"], 0)
        with self.assertRaises(ValueError):
            observed_sample({"results": [], "total_results": 7})

    def test_leap_day_comparison(self):
        self.assertEqual(window_end(date(2024, 2, 29), 1), date(2023, 2, 28))
