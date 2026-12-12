import argparse
import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "scripts" / "youtube_analytics_report.py"
SPEC = importlib.util.spec_from_file_location("youtube_analytics_report", MODULE_PATH)
assert SPEC and SPEC.loader
REPORT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(REPORT)


class YouTubeAnalyticsReportTests(unittest.TestCase):
    def test_formats_are_opt_in_and_use_platform_dimensions(self):
        args = ["--start-date", "2026-12-01", "--end-date", "2026-12-10"]
        self.assertFalse(REPORT.parser().parse_args(args).formats)
        self.assertTrue(REPORT.parser().parse_args(args + ["--formats"]).formats)
        queries = REPORT.format_queries(args[1], args[3])
        self.assertEqual(queries["totals"]["dimensions"], "creatorContentType")
        self.assertIn("averageViewDuration", queries["totals"]["metrics"])
        for kind in ["shorts", "videoOnDemand"]:
            self.assertEqual(queries[kind]["dimensions"], "insightTrafficSourceType")
            self.assertEqual(queries[kind]["filters"], "creatorContentType==" + kind)
            self.assertEqual(queries[kind]["startDate"], args[1])
            self.assertEqual(queries[kind]["endDate"], args[3])

    def test_daily_dates_come_from_returned_rows_even_with_gaps(self):
        report = {"rows": [["2026-08-26", 12], ["2026-08-22", 9]]}
        self.assertEqual(
            REPORT.daily_row_bounds(report),
            {"first": "2026-08-22", "last": "2026-08-26"},
        )

    def test_empty_daily_report_has_no_observed_dates(self):
        for report in ({}, {"rows": []}):
            with self.subTest(report=report):
                self.assertEqual(REPORT.daily_row_bounds(report), {"first": None, "last": None})

    def test_summary_query_is_channel_owner_readback(self):
        query = REPORT.query_parameters(
            "2026-08-01",
            "2026-08-28",
            REPORT.SUMMARY_METRICS,
        )
        self.assertEqual(query["ids"], "channel==MINE")
        self.assertEqual(query["startDate"], "2026-08-01")
        self.assertIn("engagedViews", query["metrics"])
        self.assertNotIn("dimensions", query)

    def test_video_query_is_sorted_and_bounded(self):
        query = REPORT.query_parameters(
            "2026-08-01",
            "2026-08-28",
            REPORT.VIDEO_METRICS,
            dimensions="video",
            sort="-views",
            max_results=50,
        )
        self.assertEqual(query["dimensions"], "video")
        self.assertEqual(query["sort"], "-views")
        self.assertEqual(query["maxResults"], 50)
        self.assertIn("averageViewPercentage", query["metrics"])

    def test_retention_query_is_single_video_and_segmented(self):
        query = REPORT.retention_query_parameters(
            "2026-08-23",
            "2026-08-30",
            "rVODlMNRArU",
        )
        self.assertEqual(query["ids"], "channel==MINE")
        self.assertEqual(query["dimensions"], "elapsedVideoTimeRatio")
        self.assertEqual(query["filters"], "video==rVODlMNRArU")
        self.assertIn("audienceWatchRatio", query["metrics"])
        self.assertIn("stoppedWatching", query["metrics"])

    def test_retention_query_rejects_unsafe_video_id(self):
        with self.assertRaises(ValueError):
            REPORT.retention_query_parameters("2026-08-23", "2026-08-30", "not safe")

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            REPORT._iso_date("2026-02-30")


if __name__ == "__main__":
    unittest.main()
