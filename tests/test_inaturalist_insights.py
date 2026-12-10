from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlparse

from eprs.inaturalist_insights import (
    REGIONS,
    analyze_phenology,
    circular_month_distance,
    classify_vagrant,
    extract_commercial_sounds,
    generalize_place,
    load_seen_taxa,
    matched_baseline_windows,
    render_markdown_brief,
    run_insights_scan,
    save_report,
    score_insight,
    select_daily_regions,
    summarize_observer_independence,
    update_backlog,
)


class InaturalistInsightsTests(unittest.TestCase):
    def test_matched_baseline_windows_handles_leap_day(self):
        current, baselines = matched_baseline_windows(date(2024, 2, 29), days=7, baseline_years=3)
        self.assertEqual(current, (date(2024, 2, 23), date(2024, 2, 29)))
        self.assertEqual(baselines[0], (date(2023, 2, 22), date(2023, 2, 28)))
        self.assertEqual(len(baselines), 3)

    def test_daily_region_rotation_covers_oregon_and_global(self):
        day_a = select_daily_regions(date(2026, 12, 8), global_count=2)
        day_b = select_daily_regions(date(2026, 12, 9), global_count=2)
        self.assertEqual([r.slug for r in day_a[:2]], ["portland-metro", "oregon-coast"])
        self.assertNotEqual([r.slug for r in day_a[2:]], [r.slug for r in day_b[2:]])

    def test_phenology_detects_out_of_season_and_circular_wrap(self):
        self.assertEqual(circular_month_distance(12, 1), 1)
        self.assertEqual(circular_month_distance(12, 7), 5)
        hist = {"6": 40, "7": 60, "8": 35, "12": 1}
        res = analyze_phenology(hist, 12)
        self.assertTrue(res["out_of_season"])
        self.assertEqual(res["phenology_label"], "out-of-season")
        self.assertEqual(res["peak_month"], 7)
        self.assertEqual(res["months_from_peak"], 5)

        sparse = analyze_phenology({"12": 2}, 12)
        self.assertFalse(sparse["out_of_season"])
        self.assertEqual(sparse["phenology_label"], "sparse-baseline")

    def test_vagrant_and_novel_introduced_classification(self):
        vagrant = classify_vagrant(regional_total=4, global_count=12000, introduced=False)
        self.assertTrue(vagrant["regional_vagrant"])
        self.assertEqual(vagrant["status"], "regional-vagrant")

        obscure = classify_vagrant(regional_total=4, global_count=80, introduced=False)
        self.assertFalse(obscure["regional_vagrant"])

        invasive = classify_vagrant(regional_total=8, global_count=4000, introduced=True)
        self.assertTrue(invasive["novel_introduced"])
        self.assertFalse(invasive["regional_vagrant"])

    def test_observer_independence_flags_single_observer_cluster_and_redacts_sensitive(self):
        single_obs = [
            {
                "id": 100 + i,
                "observed_on": "2026-12-07",
                "place_guess": "123 Main St, Portland, OR 97209, USA",
                "user": {"id": 7, "login": "macrofan"},
                "taxon": {"threatened": False},
                "annotations": [{"controlled_attribute_id": 1, "controlled_value_id": 5}],
            }
            for i in range(4)
        ]
        summary = summarize_observer_independence(single_obs)
        self.assertTrue(summary["single_observer_cluster"])
        self.assertEqual(summary["distinct_observers"], 1)
        self.assertEqual(summary["observer_days"], 1)
        self.assertIn("Life Stage: Nymph (4)", summary["annotations"])
        self.assertNotIn("Main St", summary["generalized_place"])
        self.assertNotIn("97209", summary["generalized_place"])

        sensitive = summarize_observer_independence(
            [
                {
                    "id": 200,
                    "observed_on": "2026-12-08",
                    "place_guess": "Secret Nest Road, Oregon",
                    "coordinates_obscured": True,
                    "user": {"id": 9},
                    "taxon": {"threatened": True},
                }
            ]
        )
        self.assertTrue(sensitive["sensitive"])
        self.assertEqual(sensitive["generalized_place"], "region withheld")
        self.assertEqual(generalize_place("45.5123, -122.6789, Oregon"), "Oregon")

    def test_commercial_audio_filters_nc_and_missing_attribution(self):
        obs = [
            {
                "id": 500,
                "observed_on": "2026-07-04",
                "place_guess": "10 Trail Rd, Maine, USA",
                "sounds": [
                    {"id": 1, "file_url": "https://example.org/a.wav", "license_code": "cc-by-nc", "attribution": "A"},
                    {"id": 2, "file_url": "https://example.org/b.wav", "license_code": "cc-by", "attribution": ""},
                    {"id": 3, "file_url": "https://example.org/c.wav", "license_code": "cc-by", "attribution": "Rec"},
                    {"id": 4, "file_url": "https://example.org/d.wav", "license_code": "cc0", "attribution": None},
                ],
            }
        ]
        sounds = extract_commercial_sounds(obs)
        self.assertEqual([s["sound_id"] for s in sounds], [3, 4])
        self.assertNotIn("Trail Rd", sounds[0]["generalized_place"])

    def test_score_penalizes_single_observer_cluster_and_rewards_vagrant_plus_audio(self):
        phen = analyze_phenology({"6": 50, "7": 80, "12": 1}, 12)
        vag = classify_vagrant(regional_total=5, global_count=20000, introduced=False)
        multi = {"sample_count": 3, "distinct_observers": 3, "observer_days": 3, "single_observer_cluster": False}
        single = {"sample_count": 5, "distinct_observers": 1, "observer_days": 1, "single_observer_cluster": True}
        taxon = {"id": 55, "ancestor_ids": [1], "introduced": False, "threatened": False, "endemic": False}

        s_multi, tags_multi, _, _ = score_insight(
            current_count=3,
            baseline_sum=0,
            expected_count=0.0,
            enrichment_ratio=12.0,
            phenology=phen,
            vagrant=vag,
            observer=multi,
            taxon=taxon,
            commercial_audio_count=2,
        )
        s_single, tags_single, _, _ = score_insight(
            current_count=5,
            baseline_sum=0,
            expected_count=0.0,
            enrichment_ratio=20.0,
            phenology=analyze_phenology({"12": 100}, 12),
            vagrant=classify_vagrant(regional_total=500, global_count=5000, introduced=False),
            observer=single,
            taxon=taxon,
            commercial_audio_count=0,
        )
        self.assertGreater(s_multi, s_single)
        self.assertIn("regional-vagrant", tags_multi)
        self.assertIn("out-of-season", tags_multi)
        self.assertIn("cc-audio-ready", tags_multi)
        self.assertIn("single-observer-cluster", tags_single)

    def test_end_to_end_scan_backlog_and_save_refuses_overwrite(self):
        def fake_fetch(url: str) -> dict:
            parsed = urlparse(url)
            q = parse_qs(parsed.query)
            if parsed.path.endswith("/observations/species_counts"):
                if q.get("term_id") == ["17"]:
                    return {"total_results": 0, "results": []}
                if q.get("d1", [""])[0].startswith("2026"):
                    return {
                        "total_results": 1,
                        "results": [
                            {
                                "count": 3,
                                "taxon": {
                                    "id": 999,
                                    "name": "Setophaga caerulescens",
                                    "preferred_common_name": "Black-throated Blue Warbler",
                                    "iconic_taxon_name": "Aves",
                                    "rank": "species",
                                    "ancestor_ids": [1, 3],
                                    "observations_count": 30000,
                                    "introduced": False,
                                    "threatened": False,
                                    "endemic": False,
                                },
                            }
                        ],
                    }
                return {"total_results": 0, "results": []}
            if parsed.path.endswith("/observations/histogram"):
                return {"results": {"month_of_year": {"5": 2, "10": 1, "12": 3}}}
            if parsed.path.endswith("/observations"):
                if q.get("per_page") == ["0"]:
                    return {"total_results": 500, "results": []}
                if q.get("sounds") == ["true"]:
                    return {
                        "total_results": 1,
                        "results": [
                            {
                                "id": 888,
                                "observed_on": "2026-07-01",
                                "place_guess": "New York, US",
                                "sounds": [
                                    {
                                        "id": 777,
                                        "file_url": "https://example.org/warbler.wav",
                                        "file_content_type": "audio/wav",
                                        "license_code": "cc-by",
                                        "attribution": "Field Recorder",
                                    }
                                ],
                            }
                        ],
                    }
                return {
                    "total_results": 3,
                    "results": [
                        {"id": 1, "observed_on": "2026-12-04", "place_guess": "Portland, OR", "user": {"id": 10}, "taxon": {}},
                        {"id": 2, "observed_on": "2026-12-05", "place_guess": "Portland, OR", "user": {"id": 11}, "taxon": {}},
                        {"id": 3, "observed_on": "2026-12-06", "place_guess": "Portland, OR", "user": {"id": 12}, "taxon": {}},
                    ],
                }
            raise AssertionError(f"Unexpected URL: {url}")

        report = run_insights_scan(
            [REGIONS["portland-metro"]],
            end_date=date(2026, 12, 8),
            days=7,
            baseline_years=2,
            inspect_top=5,
            audio_check_top=5,
            fetch_json=fake_fetch,
            sleep_fn=lambda _: None,
        )
        self.assertEqual(len(report["top_insights"]), 1)
        top = report["top_insights"][0]
        self.assertEqual(top["taxon_id"], 999)
        self.assertIn("regional-vagrant", top["anomaly_tags"])
        self.assertIn("zero-baseline", top["anomaly_tags"])
        self.assertIsNone(top["enrichment_ratio"])
        self.assertIn("cc-audio-ready", top["anomaly_tags"])
        self.assertEqual(top["commercial_audio"]["count"], 1)

        md = render_markdown_brief(report)
        self.assertIn("Black-throated Blue Warbler", md)
        self.assertIn("CC audio ready", md)

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            out_json = root / "report.json"
            out_md = root / "report.md"
            backlog_path = root / "backlog.json"
            save_report(report, out_json, markdown_out=out_md)
            self.assertTrue(out_json.is_file() and out_md.is_file())
            with self.assertRaises(FileExistsError):
                save_report(report, out_json)

            backlog = update_backlog(backlog_path, report)
            self.assertEqual(len(backlog["entries"]), 1)
            # Mark shortlisted -> should enter seen_taxa within cooldown
            backlog["entries"][0]["status"] = "shortlisted"
            # A larger archived score may have used an estimated comparison.
            backlog["entries"][0].pop("score_schema")
            backlog["entries"][0]["best_score"] = 1000
            backlog_path.write_text(json.dumps(backlog), encoding="utf-8")
            refreshed = update_backlog(backlog_path, report, min_score=1000)["entries"][0]
            self.assertEqual(refreshed["best_score"], top["score"])
            self.assertEqual(refreshed["status"], "shortlisted")
            self.assertIn("Recheck the matched weeks", render_markdown_brief({**report, "schema": "eprs.wildlife-insights/v1"}))
            seen = load_seen_taxa(backlog_path, cooldown_days=14, today=date(2026, 12, 8))
            self.assertIn(999, seen)

    def test_no_observer_effort_in_comparison_year_does_not_establish_novelty(self):
        def fetch(url):
            route = urlparse(url)
            params = parse_qs(route.query)
            current = params.get("d2") == ["2026-12-09"]
            if route.path.endswith("/species_counts"):
                rows = [{"taxon": {"id": 42, "rank": "species", "name": "Test species"}, "count": 2}]
                return {"results": rows if current else [], "total_results": int(current)}
            if route.path.endswith("/histogram"):
                return {"results": {"month_of_year": {"12": 2}}}
            return {"results": [], "total_results": 2 if current else 0}

        report = run_insights_scan(
            [REGIONS["portland-metro"]], end_date=date(2026, 12, 9),
            baseline_years=1, include_mortality_probe=False, audio_check_top=0, fetch_json=fetch,
        )
        finding = report["top_insights"][0]
        self.assertEqual(finding["baseline_sum"], 0)
        self.assertIsNone(report["regions"][0]["effort"]["effort_ratio"])
        self.assertIsNone(finding["expected_count"])
        self.assertIsNone(finding["enrichment_ratio"])
        self.assertIn("no-baseline-effort", finding["anomaly_tags"])
        self.assertNotIn("zero-baseline", finding["anomaly_tags"])
        self.assertIn("no historical reporting effort", render_markdown_brief(report))

    def test_throttle_or_maintenance_stops_all_regions(self):
        for status in (429, 503):
            with self.subTest(status=status):
                unavailable = Mock(side_effect=RuntimeError(f"HTTP Error {status}"))
                with self.assertRaisesRegex(RuntimeError, str(status)):
                    run_insights_scan(
                        [REGIONS["portland-metro"], REGIONS["oregon-coast"]], fetch_json=unavailable
                    )
                unavailable.assert_called_once()

    def test_truncated_baseline_uses_only_counts_from_the_matching_weeks(self):
        def fake_fetch(url: str) -> dict:
            parsed = urlparse(url)
            q = parse_qs(parsed.query)
            if parsed.path.endswith("/observations/species_counts"):
                if q.get("term_id") == ["17"]:
                    return {"total_results": 0, "results": []}
                if q.get("d1", [""])[0].startswith("2026"):
                    return {
                        "total_results": 1,
                        "results": [
                            {
                                "count": 5,
                                "taxon": {
                                    "id": 22631,
                                    "name": "Eleutherodactylus planirostris",
                                    "preferred_common_name": "Greenhouse Frog",
                                    "iconic_taxon_name": "Amphibia",
                                    "rank": "species",
                                    "ancestor_ids": [1, 20978],
                                    "observations_count": 13573,
                                    "introduced": True,
                                    "threatened": False,
                                    "endemic": False,
                                },
                            }
                        ],
                    }
                # One truncated window included the frog and two omitted it.
                if q["d1"][0].startswith("2025"):
                    return {"total_results": 450, "results": [{"taxon": {"id": 22631}, "count": 4}]}

                return {"total_results": 450, "results": []}
            if parsed.path.endswith("/observations/histogram"):
                return {"results": {"month_of_year": {"8": 400, "12": 110}}}
            if parsed.path.endswith("/observations"):
                if q.get("per_page") == ["0"]:
                    if q.get("taxon_id") == ["22631"]:
                        year = q["d1"][0][:4]
                        self.assertEqual(q["d1"][0], year + "-12-03")
                        self.assertEqual(q["d2"][0], year + "-12-09")
                        return {"total_results": {"2023": 0, "2024": 3}[year], "results": []}
                    return {"total_results": 3000, "results": []}
                if q.get("sounds") == ["true"]:
                    return {"total_results": 0, "results": []}
                return {
                    "total_results": 5,
                    "results": [
                        {"id": i, "observed_on": f"2026-12-0{i}", "place_guess": "Miami, FL", "user": {"id": 100 + i}, "taxon": {}}
                        for i in range(1, 6)
                    ],
                }
            raise AssertionError(f"Unexpected URL: {url}")

        report = run_insights_scan(
            [REGIONS["florida-sargasso"]],
            end_date=date(2026, 12, 9),
            days=7,
            baseline_years=3,
            inspect_top=5,
            audio_check_top=0,
            fetch_json=fake_fetch,
            sleep_fn=lambda _: None,
        )
        top = report["top_insights"][0]
        self.assertEqual(top["baseline_sum"], 7)
        self.assertEqual(top["expected_count"], 2.33)
        self.assertEqual(top["enrichment_ratio"], 2.14)
        self.assertEqual(len(top["evidence_urls"]["baseline_count_queries"]), 2)
        self.assertNotIn("zero-baseline", top["anomaly_tags"])
        self.assertNotIn("baseline-surge", top["anomaly_tags"])


if __name__ == "__main__":
    unittest.main()
