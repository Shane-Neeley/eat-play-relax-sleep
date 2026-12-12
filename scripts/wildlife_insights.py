#!/usr/bin/env python3
"""Run multi-lens iNaturalist ecological anomaly discovery for Oregon and global sentinels."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from eprs.inaturalist_insights import (
    GLOBAL_SENTINEL_SLUGS,
    HOTSPOTS,
    REGIONS,
    RegionSpec,
    load_seen_taxa,
    run_insights_scan,
    save_report,
    select_daily_regions,
    update_backlog,
)


def _parse_bbox(raw: str) -> tuple[float, float, float, float]:
    parts = [float(x.strip()) for x in raw.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("--bbox must be swlat,swlng,nelat,nelng")
    swlat, swlng, nelat, nelng = parts
    if not (-90 <= swlat < nelat <= 90 and -180 <= swlng < nelng <= 180):
        raise argparse.ArgumentTypeError("Invalid bbox coordinates")
    return (swlat, swlng, nelat, nelng)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--list-regions",
        action="store_true",
        help="List built-in Oregon and global sentinel regions and exit.",
    )
    parser.add_argument(
        "--region",
        action="append",
        default=[],
        help="Named built-in region slug (repeatable). Use 'daily' for Oregon + rotating global sentinels.",
    )
    parser.add_argument(
        "--global-count",
        type=int,
        default=2,
        help="Global slots for daily scans (default 2, one hotspot sample and one regular sentinel).",
    )
    parser.add_argument(
        "--bbox",
        type=_parse_bbox,
        help="Custom bounding box swlat,swlng,nelat,nelng.",
    )
    parser.add_argument(
        "--place-id",
        type=int,
        help="Custom iNaturalist numeric place ID.",
    )
    parser.add_argument(
        "--label",
        default="Custom region",
        help="Human-readable label for --bbox or --place-id.",
    )
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Target end date YYYY-MM-DD (default: today).",
    )
    parser.add_argument("--days", type=int, default=7, help="Rolling window length in days (default: 7).")
    parser.add_argument(
        "--baseline-years",
        type=int,
        default=3,
        help="Number of matched prior-year baseline windows (default: 3).",
    )
    parser.add_argument(
        "--inspect-top",
        type=int,
        default=10,
        help="How many pre-ranked taxa per region receive full phenology/observer audits (default: 10).",
    )
    parser.add_argument(
        "--audio-check-top",
        type=int,
        default=6,
        help="How many top Animalia candidates per region receive CC0/CC-BY audio lookups (default: 6).",
    )
    parser.add_argument("--animals-only", action="store_true", help="Restrict queries to Animalia (taxon_id=1).")
    parser.add_argument("--no-mortality-probe", action="store_true", help="Skip Dead-organism perturbation probe.")
    parser.add_argument("--seen-taxon", type=int, action="append", default=[], help="Additional taxon IDs to skip.")
    parser.add_argument(
        "--backlog",
        type=Path,
        help="Optional persistent backlog JSON to read cooldowns from and update atomically.",
    )
    parser.add_argument("--cooldown-days", type=int, default=14, help="Backlog cooldown days (default: 14).")
    parser.add_argument("--min-backlog-score", type=float, default=35.0, help="Minimum score to enter backlog.")
    parser.add_argument(
        "--cache-dir",
        type=Path,
        help="Optional local directory to cache historical prior-year baseline responses.",
    )
    parser.add_argument("--out", type=Path, help="Output JSON path (refuses overwrite).")
    parser.add_argument("--markdown-out", type=Path, help="Optional Markdown editorial brief path (refuses overwrite).")
    args = parser.parse_args()

    if args.list_regions:
        print("Oregon regions:")
        for slug, spec in REGIONS.items():
            if spec.group == "oregon":
                print(f"  {slug:22s} {spec.label} — {spec.notes}")
        print("\nGlobal sentinel regions:")
        for slug in GLOBAL_SENTINEL_SLUGS:
            spec = REGIONS[slug]
            print(f"  {slug:22s} {spec.label} — {spec.notes}")
        print("\nBiodiversity hotspot samples (Liu et al., Figure 4):")
        for spec in HOTSPOTS.values():
            print(f"  {spec.slug:22s} {spec.hotspot_name} — {spec.label}")
        return 0

    if args.out is None:
        parser.error("--out is required unless --list-regions is specified")

    target_date = date.fromisoformat(args.date)
    selected_regions: list[RegionSpec] = []
    if args.bbox is not None:
        selected_regions.append(
            RegionSpec(slug="custom-bbox", label=args.label, group="custom", notes="Custom bbox", bbox=args.bbox)
        )
    elif args.place_id is not None:
        selected_regions.append(
            RegionSpec(slug=f"place-{args.place_id}", label=args.label, group="custom", notes="Custom place", place_id=args.place_id)
        )
    elif not args.region or "daily" in args.region:
        selected_regions.extend(select_daily_regions(target_date, global_count=args.global_count))
        for slug in args.region:
            if slug != "daily":
                if slug not in REGIONS:
                    parser.error(f"Unknown region slug: {slug}")
                if all(r.slug != slug for r in selected_regions):
                    selected_regions.append(REGIONS[slug])
    else:
        for slug in args.region:
            if slug not in REGIONS:
                parser.error(f"Unknown region slug: {slug}")
            selected_regions.append(REGIONS[slug])

    seen_taxa = set(args.seen_taxon)
    if args.backlog is not None:
        seen_taxa.update(load_seen_taxa(args.backlog, cooldown_days=args.cooldown_days, today=target_date))

    report = run_insights_scan(
        selected_regions,
        end_date=target_date,
        days=args.days,
        baseline_years=args.baseline_years,
        animals_only=args.animals_only,
        inspect_top=args.inspect_top,
        audio_check_top=args.audio_check_top,
        include_mortality_probe=not args.no_mortality_probe,
        seen_taxa=seen_taxa,
        cache_dir=args.cache_dir,
    )
    save_report(report, args.out, markdown_out=args.markdown_out)
    if args.backlog is not None:
        backlog = update_backlog(args.backlog, report, min_score=args.min_backlog_score)
        print(f"Updated backlog ({len(backlog['entries'])} total entries): {args.backlog}")
    print(f"Saved report ({report['requests_total']} requests, {len(report['top_insights'])} top insights): {args.out}")
    if args.markdown_out is not None:
        print(f"Saved brief: {args.markdown_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
