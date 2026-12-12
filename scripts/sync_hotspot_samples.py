"""Refresh the packaged radar catalogue and the standalone browser scout from iNaturalist Agent."""
import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogue", type=Path, help="inaturalist-agent/src/hotspot-samples.json")
    args = parser.parse_args()
    source = args.catalogue.read_text(encoding="utf-8")
    rows = json.loads(source)
    if [row["id"] for row in rows] != list(range(1, 50)):
        parser.error("Expected Liu et al. Figure 4 numbers 1–49 in order")
    root = Path(__file__).resolve().parents[1]
    scout = root / "scripts/inat-scout.mjs"
    code = scout.read_text(encoding="utf-8")
    start = code.index("  const HOTSPOT_SAMPLES = ") + len("  const HOTSPOT_SAMPLES = ")
    end = code.index("];", start) + 1
    embedded = source.strip().replace("\n", "\n  ")
    scout.write_text(code[:start] + embedded + code[end:], encoding="utf-8")
    (root / "src/eprs/hotspot-samples.json").write_text(source, encoding="utf-8")


if __name__ == "__main__":
    main()
