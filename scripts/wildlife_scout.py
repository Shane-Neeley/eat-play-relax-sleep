#!/usr/bin/env python3
"""Discover regional wildlife and rights-labelled audio/image candidates."""
import argparse
from pathlib import Path

from eprs.wildlife_scout import save_report, scout


def hotspot_sample(value: str) -> int | str:
    if value == 'daily':
        return value
    if value.isdecimal() and 1 <= int(value) <= 49:
        return int(value)
    raise argparse.ArgumentTypeError("expected a map number from 1 to 49 or 'daily'")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    area = parser.add_mutually_exclusive_group(required=True)
    area.add_argument('--place-id', type=int, help='iNaturalist place ID (Oregon is 10)')
    area.add_argument('--hotspot-sample', type=hotspot_sample, metavar='1..49|daily',
                      help='Search one representative area by map number or daily rotation')
    parser.add_argument('--days', type=int, default=7)
    parser.add_argument('--limit', type=int, default=12)
    parser.add_argument('--sounds', action='store_true')
    parser.add_argument('--watch-taxon', type=int, action='append', default=[])
    parser.add_argument('--seen-taxon', type=int, action='append', default=[])
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = scout(place_id=args.place_id, hotspot_sample=args.hotspot_sample,
                   days=args.days, limit=args.limit,
                   sounds=args.sounds, watchlist=tuple(args.watch_taxon), seen=tuple(args.seen_taxon))
    save_report(report, args.out)
    print(args.out)


if __name__ == '__main__':
    main()
