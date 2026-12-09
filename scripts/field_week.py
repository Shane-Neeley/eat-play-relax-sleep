#!/usr/bin/env python3
"""Compare one wildlife lead against the same local field week in earlier years."""
import argparse
from calendar import monthrange
from collections import Counter
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import time
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from eprs.inaturalist_audio import INATURALIST_API, _sound_request
from eprs.system import utc_now
from eprs.wildlife_scout import save_report


def request(route, parameters):
    url = f"{INATURALIST_API}/{route}"
    if parameters:
        url += "?" + urlencode(parameters)
    payload = json.loads(_sound_request(url, "EPRS field-week/1.0 (wildlife editorial research)", 30))
    if not isinstance(payload.get("results"), list):
        raise ValueError(f"Invalid iNaturalist results for {url}")
    time.sleep(1.1)
    return payload, url


def window_end(day, years_back):
    year = day.year - years_back
    return date(year, day.month, min(day.day, monthrange(year, day.month)[1]))


def observed_sample(payload):
    records = {row["id"]: row for row in payload["results"]}
    total = payload["total_results"]
    if not isinstance(total, int) or total < len(records) or (total > 0 and not records):
        raise ValueError("Invalid observation count")
    reports = Counter()
    observer_days = set()
    dates = set()
    for row in records.values():
        dates.add(row["observed_on"])
        uid = (row.get("user") or {}).get("id")
        if uid is not None:
            reports[uid] += 1
            observer_days.add((uid, row["observed_on"]))
    return {
        "reports": total,
        "sample_size": len(records),
        "complete_sample": len(records) == total,
        "accounts_in_sample": len(reports),
        "observer_days_in_sample": len(observer_days),
        "dates_in_sample": sorted(dates),
        "other_accounts_reports_in_sample": sum(reports.values()) - max(reports.values(), default=0),
        "examples": [f"https://www.inaturalist.org/observations/{oid}" for oid in list(records)[:3]],
    }


def compare(args):
    taxa, source = request(f"taxa/{args.species}", {})
    taxon, = taxa["results"]
    if taxon["id"] != args.species or args.group not in taxon["ancestor_ids"]:
        raise ValueError("Use a comparison group that contains the focal taxon")
    windows = []
    for back in range(args.years + 1):
        end = window_end(args.end, back)
        params = dict(lat=args.lat, lng=args.lng, radius=args.radius, captive="false",
                      quality_grade="research", d1=end - timedelta(days=6), d2=end)
        focus, url = request("observations", dict(params, taxon_id=args.species, per_page=100,
                                                  order_by="id", order="asc"))
        group, group_url = request("observations", dict(params, taxon_id=args.group, per_page=1))
        summary = observed_sample(focus)
        denominator = group["total_results"]
        if not isinstance(denominator, int) or denominator < summary["reports"]:
            raise ValueError("Inconsistent group count; preserve previous evidence")
        windows.append(dict(summary, start=str(params["d1"]), end=str(end),
                            group_reports=denominator, focal_query=url, group_query=group_url))
    return dict(taxon=taxon["name"], taxon_source=source, group_id=args.group,
                retrieved_at=utc_now(), windows=windows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lat", type=float, required=True, help="Public regional center")
    parser.add_argument("--lng", type=float, required=True)
    parser.add_argument("--radius", type=int, default=50)
    parser.add_argument("--species", type=int, required=True)
    parser.add_argument("--group", type=int, required=True, help="Enclosing comparison taxon ID")
    parser.add_argument("--years", type=int, choices=range(1, 11), default=3)
    parser.add_argument("--end", type=date.fromisoformat,
                        default=datetime.now(ZoneInfo("America/Los_Angeles")).date())
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if not (-90 <= args.lat <= 90 and -180 <= args.lng <= 180 and 1 <= args.radius <= 200):
        parser.error("Invalid public center or radius (1–200 km)")
    if args.out.exists():
        parser.error("Choose a fresh path or use the saved evidence")
    save_report(compare(args), args.out)
    print(args.out)


if __name__ == "__main__":
    main()
