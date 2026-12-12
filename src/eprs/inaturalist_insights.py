"""Multi-lens iNaturalist ecological anomaly and insight discovery.

Combines effort-normalized multi-year baseline divergence, regional monthly
phenology histograms, local-vs-global vagrant/invasive screening, observer-
independence audits, event-term probes, and commercial-compatible audio checks.

Community records establish what observers logged, where (generalized), and
when; they never guarantee live presence or prove biological absence.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
import json
import math
from pathlib import Path
import re
import time
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.parse import urlencode, urlparse

from .inaturalist_audio import INATURALIST_API, _sound_request
from .inaturalist_media import has_named_credit, is_sensitive_observation
from .system import utc_now

SCHEMA = "eprs.wildlife-insights/v3"
SCORE_VERSIONS = {"eprs.wildlife-insights/v1": 1, "eprs.wildlife-insights/v2": 2, SCHEMA: 3}
BACKLOG_SCHEMA = "eprs.wildlife-backlog/v1"
DEFAULT_USER_AGENT = "EPRS-wildlife-insights/1.0 (read-only ecological anomaly research)"
MIN_REQUEST_INTERVAL_SECONDS = 1.85
ANIMALIA_TAXON_ID = 1
HOTSPOT_STUDY = "https://doi.org/10.1126/sciadv.aeg8389"

# English terms from https://api.inaturalist.org/v1/controlled_terms?locale=en
# Keep attribute/value pairs together so an invalid combination cannot become evidence.
CONTROLLED_TERMS = {
    1: ("Life Stage", {
        2: "Adult", 3: "Teneral", 4: "Pupa", 5: "Nymph", 6: "Larva",
        7: "Egg", 8: "Juvenile", 16: "Subimago",
    }),
    9: ("Sex", {10: "Female", 11: "Male", 20: "Cannot Be Determined"}),
    12: ("Flowers and Fruits", {
        13: "Flowers", 14: "Fruits or Seeds", 15: "Flower Buds", 21: "No Flowers or Fruits",
    }),
    17: ("Alive or Dead", {18: "Alive", 19: "Dead", 20: "Cannot Be Determined"}),
    22: ("Evidence of Presence", {
        23: "Feather", 24: "Organism", 25: "Scat", 26: "Track", 27: "Bone", 28: "Molt",
        29: "Gall", 30: "Egg", 31: "Hair", 32: "Leafmine", 35: "Construction",
    }),
    33: ("Established", {34: "Not Established"}),
    36: ("Leaves", {37: "Breaking Leaf Buds", 38: "Green Leaves", 39: "Colored Leaves", 40: "No Live Leaves"}),
}

STREET_LEVEL_PATTERN = re.compile(
    r"\b(?:avenue|ave|boulevard|blvd|court|ct|drive|dr|highway|hwy|lane|ln|"
    r"parkway|pkwy|place|plaza|road|rd|route|street|st|stop|trail|trl)\b",
    re.IGNORECASE,
)
COORDINATE_PATTERN = re.compile(
    r"(?:\b(?:GPS|lat(?:itude)?|lon(?:gitude)?|lng)\b|[-+]?\d{1,3}\.\d{3,}|(?:[NSEW]\s*)?\d{1,3}\s*°)",
    re.IGNORECASE,
)
POSTAL_PATTERNS = (
    re.compile(r"\b\d{5}(?:-\d{4})?\b"),
    re.compile(r"\b\d{3}-\d{4}\b"),
    re.compile(r"\b[A-Z]\d[A-Z]\s*\d[A-Z]\d\b", re.IGNORECASE),
    re.compile(r"\b[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b", re.IGNORECASE),
)

FetchJson = Callable[[str], dict[str, Any]]
SleepFn = Callable[[float], None]


@dataclass(frozen=True)
class RegionSpec:
    slug: str
    label: str
    group: str  # oregon, global, hotspot or custom
    notes: str
    place_id: int | None = None
    bbox: tuple[float, float, float, float] | None = None  # swlat, swlng, nelat, nelng
    hotspot_id: int | None = None
    hotspot_name: str | None = None

    @property
    def editorial_weight(self) -> float:
        if self.group == "oregon":
            return 1.30 if self.slug == "portland-metro" else 1.15
        return 1.05 if self.hotspot_id is not None else 1.0

    def query_params(self) -> dict[str, str]:
        if self.bbox is not None:
            swlat, swlng, nelat, nelng = self.bbox
            return {
                "swlat": f"{swlat:.4f}",
                "swlng": f"{swlng:.4f}",
                "nelat": f"{nelat:.4f}",
                "nelng": f"{nelng:.4f}",
            }
        if self.place_id is not None:
            return {"place_id": str(self.place_id)}
        raise ValueError(f"Region {self.slug!r} must specify bbox or place_id")

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "slug": self.slug,
            "label": self.label,
            "group": self.group,
            "notes": self.notes,
            "editorial_weight": self.editorial_weight,
        }
        if self.hotspot_id is not None:
            payload["hotspot_sample"] = {
                "id": self.hotspot_id, "name": self.hotspot_name,
                "sample": self.label, "study_url": HOTSPOT_STUDY,
            }
        if self.place_id is not None:
            payload["place_id"] = self.place_id
        if self.bbox is not None:
            payload["bbox"] = {
                "swlat": self.bbox[0],
                "swlng": self.bbox[1],
                "nelat": self.bbox[2],
                "nelng": self.bbox[3],
            }
        return payload


REGIONS: dict[str, RegionSpec] = {
    # Oregon / Pacific Northwest home focus
    "portland-metro": RegionSpec(
        slug="portland-metro",
        label="Portland Metro, Western Gorge & N. Willamette",
        group="oregon",
        notes="Home basin: urban rivers, wetlands, Cascade foothills, and Gorge corridor.",
        bbox=(44.75, -123.40, 45.95, -121.65),
    ),
    "oregon-coast": RegionSpec(
        slug="oregon-coast",
        label="Oregon Coast & Estuaries",
        group="oregon",
        notes="Pacific upwelling, pelagic strandings, intertidal shifts, and coastal migrants.",
        bbox=(42.00, -124.75, 46.26, -123.55),
    ),
    "oregon-high-desert": RegionSpec(
        slug="oregon-high-desert",
        label="Oregon High Desert, Fort Rock & Malheur Basin",
        group="oregon",
        notes="Arid Great Basin steppe, alpine-desert edges, and inland flyway wetlands.",
        bbox=(42.00, -121.65, 45.60, -116.45),
    ),
    "oregon-state": RegionSpec(
        slug="oregon-state",
        label="Oregon Statewide",
        group="oregon",
        notes="Full state scan across coast, valley, Cascades, and high desert (place 10).",
        place_id=10,
    ),
    # Global climate & biodiversity sentinel stations
    "monterey-upwelling": RegionSpec(
        slug="monterey-upwelling",
        label="Monterey Bay & Central California Coast",
        group="global",
        notes="Eastern Pacific upwelling & marine heatwave barometer.",
        bbox=(35.40, -122.60, 37.30, -121.40),
    ),
    "alaska-subarctic": RegionSpec(
        slug="alaska-subarctic",
        label="Southcentral & Interior Alaska",
        group="global",
        notes="High-latitude warming, sea-ice edge, and boreal phenology frontier.",
        bbox=(59.50, -152.50, 65.20, -144.00),
    ),
    "london-uk": RegionSpec(
        slug="london-uk",
        label="Greater London & SE England",
        group="global",
        notes="Ultra-dense observer baseline for sharp phenology and European range shifts.",
        bbox=(51.15, -0.75, 51.85, 0.45),
    ),
    "cape-town": RegionSpec(
        slug="cape-town",
        label="Cape Floristic Region, South Africa",
        group="global",
        notes="Southern Hemisphere fynbos and Benguela/Agulhas ocean convergence.",
        bbox=(-34.45, 18.25, -33.55, 19.25),
    ),
    "sydney-eac": RegionSpec(
        slug="sydney-eac",
        label="Sydney & East Australian Current",
        group="global",
        notes="Rapidly warming boundary current; tropicalization of temperate reefs & bush.",
        bbox=(-34.30, 150.55, -33.40, 151.60),
    ),
    "tokyo-kuroshio": RegionSpec(
        slug="tokyo-kuroshio",
        label="Tokyo Bay & Kanto, Japan",
        group="global",
        notes="Kuroshio Current warming and dense urban-to-montane edge ecology.",
        bbox=(35.05, 138.95, 36.05, 140.40),
    ),
    "monteverde-cloud": RegionSpec(
        slug="monteverde-cloud",
        label="Monteverde & Cordillera, Costa Rica",
        group="global",
        notes="Tropical cloud-forest elevational shifts and Neotropical acoustics.",
        bbox=(9.85, -85.30, 10.75, -84.30),
    ),
    "quito-andes": RegionSpec(
        slug="quito-andes",
        label="Quito & Tropical Andes, Ecuador",
        group="global",
        notes="High-elevation Andean and cloud-forest biodiversity corridor.",
        bbox=(-0.70, -79.10, 0.35, -77.95),
    ),
    "florida-sargasso": RegionSpec(
        slug="florida-sargasso",
        label="South Florida, Keys & Sargasso Margin",
        group="global",
        notes="Subtropical storm vagrants, coral/pelagic perturbations, and invasive frontier.",
        bbox=(24.45, -82.00, 26.60, -79.90),
    ),
    "singapore-strait": RegionSpec(
        slug="singapore-strait",
        label="Singapore & Sunda Shelf",
        group="global",
        notes="Equatorial mangrove, reef, and rainforest urban-wildlife interface.",
        bbox=(1.12, 103.55, 1.52, 104.12),
    ),
}

GLOBAL_SENTINEL_SLUGS = tuple(
    slug for slug, spec in REGIONS.items() if spec.group == "global"
)

# Figure 4 numbers are identifiers. Each window is a local search of our own.
HOTSPOTS = {
    item["id"]: RegionSpec(
        slug=f"hotspot-{item['id']}", label=item["sample"], group="hotspot",
        notes=f"Local sample for {item['name']} (Liu et al., Fig. 4, no. {item['id']}).",
        bbox=tuple(item["bbox"]), hotspot_id=item["id"], hotspot_name=item["name"],
    )
    for item in json.loads(Path(__file__).with_name("hotspot-samples.json").read_text(encoding="utf-8"))
}
REGIONS.update({region.slug: region for region in HOTSPOTS.values()})


def hotspot_region(sample: int | str, target_date: date) -> RegionSpec:
    """Match the field scout for the same date. Step 17 visits all 49 before repeating."""
    if sample == "daily":
        day = (target_date - date(1970, 1, 1)).days
        sample = 1 + (day * 17) % len(HOTSPOTS)
    if type(sample) is not int or sample not in HOTSPOTS:
        raise ValueError("Choose a hotspot sample from 1 to 49 or daily")
    return HOTSPOTS[sample]


def select_daily_regions(
    target_date: date,
    *,
    include_oregon: tuple[str, ...] = ("portland-metro", "oregon-coast"),
    global_count: int = 2,
) -> list[RegionSpec]:
    """Keep Oregon first, sharing the global budget between samples and regular sites."""
    selected: list[RegionSpec] = []
    for slug in include_oregon:
        if slug not in REGIONS or REGIONS[slug].group != "oregon":
            raise ValueError(f"Unknown Oregon region slug: {slug}")
        selected.append(REGIONS[slug])
    if global_count < 0 or global_count > len(GLOBAL_SENTINEL_SLUGS):
        raise ValueError(f"global_count must be between 0 and {len(GLOBAL_SENTINEL_SLUGS)}")
    day = target_date.toordinal()
    # With only one slot alternate the two rotations, advancing each independently.
    sample_today = global_count >= 2 or (global_count == 1 and day % 2 == 0)
    if sample_today:
        selected.append(hotspot_region("daily", target_date))
    regular_count = global_count - int(sample_today)
    start = day // 2 if global_count == 1 else day * regular_count
    for offset in range(regular_count):
        slug = GLOBAL_SENTINEL_SLUGS[(start + offset) % len(GLOBAL_SENTINEL_SLUGS)]
        selected.append(REGIONS[slug])
    return selected


def _shift_year_safe(value: date, year: int) -> date:
    try:
        return value.replace(year=year)
    except ValueError:
        # Handle Feb 29 on non-leap baseline years safely.
        return value.replace(year=year, day=28)


def matched_baseline_windows(
    end_date: date,
    *,
    days: int = 7,
    baseline_years: int = 5,
) -> tuple[tuple[date, date], list[tuple[date, date]]]:
    """Return the inclusive current window and matched calendar windows in prior years."""
    if not 1 <= days <= 60:
        raise ValueError("days must be between 1 and 60")
    if not 1 <= baseline_years <= 10:
        raise ValueError("baseline_years must be between 1 and 10")
    current_start = end_date - timedelta(days=days - 1)
    baselines: list[tuple[date, date]] = []
    for delta_year in range(1, baseline_years + 1):
        base_end = _shift_year_safe(end_date, end_date.year - delta_year)
        base_start = base_end - timedelta(days=days - 1)
        baselines.append((base_start, base_end))
    return (current_start, end_date), baselines


def circular_month_distance(month_a: int, month_b: int) -> int:
    """Shortest distance in months (0..6) on the 12-month calendar circle."""
    if not (1 <= month_a <= 12 and 1 <= month_b <= 12):
        raise ValueError("Months must be integers from 1 to 12")
    diff = abs(month_a - month_b)
    return min(diff, 12 - diff)


def analyze_phenology(
    month_counts: dict[str, int] | dict[int, int],
    current_month: int,
) -> dict[str, Any]:
    """Evaluate how unusual the current month is in a taxon's regional monthly histogram."""
    if not 1 <= current_month <= 12:
        raise ValueError("current_month must be between 1 and 12")
    normalized = {month: 0 for month in range(1, 13)}
    for raw_key, raw_val in (month_counts or {}).items():
        try:
            month = int(raw_key)
            count = int(raw_val)
        except (TypeError, ValueError):
            continue
        if 1 <= month <= 12 and count > 0:
            normalized[month] = count

    total = sum(normalized.values())
    if total == 0:
        return {
            "regional_total": 0,
            "current_month": current_month,
            "current_month_count": 0,
            "current_month_share": 0.0,
            "peak_month": None,
            "peak_month_count": 0,
            "peak_month_share": 0.0,
            "months_from_peak": None,
            "out_of_season": False,
            "phenology_label": "no-regional-history",
            "month_histogram": {str(k): v for k, v in normalized.items()},
        }

    peak_month = max(range(1, 13), key=lambda m: (normalized[m], -circular_month_distance(m, current_month)))
    current_count = normalized[current_month]
    current_share = current_count / total
    peak_count = normalized[peak_month]
    peak_share = peak_count / total
    distance = circular_month_distance(current_month, peak_month)

    out_of_season = (
        total >= 15
        and (
            (current_share <= 0.03 and distance >= 2)
            or (current_share <= 0.055 and distance >= 3)
        )
    )
    if total < 15:
        label = "sparse-baseline"
    elif out_of_season:
        label = "out-of-season"
    elif current_share <= 0.08 and distance >= 2:
        label = "shoulder-season"
    else:
        label = "in-season"

    return {
        "regional_total": total,
        "current_month": current_month,
        "current_month_count": current_count,
        "current_month_share": round(current_share, 4),
        "peak_month": peak_month,
        "peak_month_count": peak_count,
        "peak_month_share": round(peak_share, 4),
        "months_from_peak": distance,
        "out_of_season": out_of_season,
        "phenology_label": label,
        "month_histogram": {str(k): v for k, v in normalized.items()},
    }


def classify_vagrant(
    regional_total: int,
    global_count: int,
    *,
    introduced: bool = False,
) -> dict[str, Any]:
    """Identify true vagrants / range-edge records vs obscure taxa or novel invasives."""
    safe_regional = max(0, int(regional_total))
    safe_global = max(0, int(global_count))
    vagrant_index = round(
        math.log10(max(safe_global, 1)) / math.log10(max(safe_regional + 1, 2)),
        3,
    )
    regional_vagrant = (
        not introduced
        and 0 < safe_regional <= 15
        and safe_global >= 500
    )
    regional_scarce = (
        not introduced
        and not regional_vagrant
        and 0 < safe_regional <= 45
        and safe_global >= 2000
    )
    novel_introduced = introduced and 0 < safe_regional <= 25
    if regional_vagrant:
        status = "regional-vagrant"
    elif novel_introduced:
        status = "novel-introduced"
    elif regional_scarce:
        status = "regional-scarce"
    elif safe_regional == 0:
        status = "first-or-unindexed"
    else:
        status = "established-local"
    return {
        "status": status,
        "regional_vagrant": regional_vagrant,
        "regional_scarce": regional_scarce,
        "novel_introduced": novel_introduced,
        "regional_total": safe_regional,
        "global_count": safe_global,
        "vagrant_index": vagrant_index,
    }


def generalize_place(place_guess: str | None, *, sensitive: bool = False) -> str:
    """Strip street-level, postal, and coordinate strings; withhold sensitive locations."""
    if sensitive:
        return "region withheld"
    if not place_guess:
        return "general region"
    raw = re.sub(r"[\x00-\x1f\x7f<>]", " ", str(place_guess)).strip()
    parts: list[str] = []
    for segment in raw.split(","):
        if COORDINATE_PATTERN.search(segment):
            continue
        cleaned = segment
        for pattern in POSTAL_PATTERNS:
            cleaned = pattern.sub("", cleaned)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        if not cleaned or re.fullmatch(r"\d[\d\s-]*", cleaned):
            continue
        parts.append(cleaned)
    if parts and STREET_LEVEL_PATTERN.search(parts[0]):
        parts = parts[1:]
    if not parts:
        return "general region"
    return ", ".join(parts[-3:])


def _annotation_counts(observations: list[dict[str, Any]]) -> dict[tuple[int, int], int]:
    """Count sampled records with each recognized attribute/value pair."""
    counts: dict[tuple[int, int], int] = {}
    for obs in observations:
        pairs: set[tuple[int, int]] = set()
        for ann in obs.get("annotations") or []:
            if not isinstance(ann, dict) or (ann.get("vote_score") or 0) < 0:
                continue
            attr = ann.get("controlled_attribute_id")
            value = ann.get("controlled_value_id")
            if attr in CONTROLLED_TERMS and value in CONTROLLED_TERMS[attr][1]:
                pairs.add((attr, value))
        for pair in pairs:
            counts[pair] = counts.get(pair, 0) + 1
    return counts


def _annotation_labels(counts: dict[tuple[int, int], int]) -> list[str]:
    labels = []
    for (attr, value), count in counts.items():
        term, values = CONTROLLED_TERMS[attr]
        labels.append((f"{term}: {values[value]}", count))
    labels.sort(key=lambda item: (-item[1], item[0]))
    return [f"{label} ({count})" for label, count in labels]


def extract_annotations(observations: list[dict[str, Any]]) -> list[str]:
    return _annotation_labels(_annotation_counts(observations))


def summarize_observer_independence(observations: list[dict[str, Any]]) -> dict[str, Any]:
    """Measure distinct accounts and observer-days to separate real events from upload bursts."""
    known_records: list[tuple[int | None, str, str]] = []
    ids_by_login: dict[str, int] = {}
    dates: set[str] = set()
    sensitive_any = False
    sample_obs: dict[str, Any] | None = None

    for obs in observations:
        if not isinstance(obs, dict):
            continue
        if sample_obs is None:
            sample_obs = obs
        sensitive = is_sensitive_observation(obs)
        sensitive_any |= sensitive
        user = obs.get("user") or {}
        user_id = user.get("id") or obs.get("user_id")
        if type(user_id) is not int or user_id <= 0:
            user_id = None
        login = user.get("login")
        login = login.strip().casefold() if isinstance(login, str) else ""
        obs_date = str(obs.get("observed_on") or "")[:10]
        if obs_date and not sensitive:
            dates.add(obs_date)
        if user_id or login:
            known_records.append((user_id, login, obs_date))
        if user_id and login:
            ids_by_login[login] = user_id

    accounts: set[int | str] = set()
    observer_days: set[tuple[int | str, str]] = set()
    for user_id, login, obs_date in known_records:
        key = user_id or ids_by_login.get(login) or login
        accounts.add(key)
        if obs_date:
            observer_days.add((key, obs_date))
    sample_count = len(observations)
    distinct_observers = len(accounts)
    unknown_observer_records = sample_count - len(known_records)
    single_observer_cluster = sample_count >= 3 and distinct_observers == 1 and not unknown_observer_records
    sample_id = sample_obs.get("id") if sample_obs else None
    sample_url = (
        f"https://www.inaturalist.org/observations/{sample_id}"
        if isinstance(sample_id, int) and sample_id > 0
        else None
    )
    sample_place = (
        generalize_place(sample_obs.get("place_guess"), sensitive=sensitive_any)
        if sample_obs
        else "general region"
    )
    annotation_counts = _annotation_counts(observations)
    return {
        "sample_count": sample_count,
        "distinct_observers": distinct_observers,
        "unknown_observer_records": unknown_observer_records,
        "observer_days": len(observer_days),
        "observation_dates": sorted(dates),
        "sensitive": sensitive_any,
        "single_observer_cluster": single_observer_cluster,
        "sample_observation_id": sample_id,
        "sample_observation_url": sample_url,
        "generalized_place": sample_place,
        "annotations": _annotation_labels(annotation_counts),
        "annotation_counts": {f"{attr}:{value}": count for (attr, value), count in sorted(annotation_counts.items())},
    }


def extract_commercial_sounds(observations: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Extract CC0 or attributed CC-BY sound candidates from iNaturalist observations."""
    found: list[dict[str, Any]] = []
    seen_sound_ids: set[int] = set()
    for obs in observations:
        obs_id = obs.get("id")
        if not isinstance(obs_id, int) or obs_id <= 0:
            continue
        sensitive = is_sensitive_observation(obs)
        for sound in obs.get("sounds") or []:
            if not isinstance(sound, dict) or sound.get("hidden"):
                continue
            sound_id = sound.get("id")
            url = sound.get("file_url")
            if not isinstance(sound_id, int) or sound_id in seen_sound_ids:
                continue
            if not isinstance(url, str) or urlparse(url).scheme != "https":
                continue
            license_code = (sound.get("license_code") or "").strip().lower()
            attribution = (sound.get("attribution") or "").strip()
            if license_code == "cc0" or (license_code == "cc-by" and has_named_credit(attribution)):
                seen_sound_ids.add(sound_id)
                found.append(
                    {
                        "observation_id": obs_id,
                        "observation_url": f"https://www.inaturalist.org/observations/{obs_id}",
                        "sound_id": sound_id,
                        "file_url": url,
                        "content_type": sound.get("file_content_type"),
                        "license_code": license_code,
                        "attribution": attribution or "CC0 contributor",
                        "observed_on": None if sensitive else obs.get("observed_on"),
                        "generalized_place": generalize_place(obs.get("place_guess"), sensitive=sensitive),
                        "audible_verified": False,
                    }
                )
    return found


def score_insight(
    *,
    current_count: int,
    baseline_sum: int,
    expected_count: float | None,
    enrichment_ratio: float | None,
    phenology: dict[str, Any],
    vagrant: dict[str, Any],
    observer: dict[str, Any],
    taxon: dict[str, Any],
    commercial_audio_count: int,
    event_flags: list[str] | None = None,
) -> tuple[float, list[str], list[str], list[str]]:
    """Compute a transparent ecological surprise and creative-readiness score."""
    score = 0.0
    tags: list[str] = []
    reasons: list[str] = []
    falsifications: list[str] = []

    is_animal = taxon.get("id") == ANIMALIA_TAXON_ID or ANIMALIA_TAXON_ID in (taxon.get("ancestor_ids") or [])
    introduced = bool(taxon.get("introduced"))
    threatened = bool(taxon.get("threatened"))
    endemic = bool(taxon.get("endemic"))

    # 1. Baseline divergence (effort-normalized)
    if expected_count is None:
        tags.append("no-baseline-effort")
        reasons.append("The region has no observations in the comparison weeks; relative change is unknown.")
    elif baseline_sum == 0 and current_count >= 1:
        score += 32.0 + min(12.0, (current_count - 1) * 4.0)
        tags.append("zero-baseline")
        reasons.append(f"{current_count} current record(s) vs 0 across matched prior-year windows")
        falsifications.append("Zero in matched baseline windows applies only to this query; check late uploads and wider dates.")
    elif enrichment_ratio is not None and enrichment_ratio >= 3.0 and current_count >= 2:
        score += min(28.0, 12.0 + 5.0 * math.log2(enrichment_ratio))
        tags.append("baseline-surge")
        reasons.append(
            f"{current_count} records vs {expected_count:.1f} effort-adjusted expected ({enrichment_ratio:.1f}x)"
        )
        falsifications.append("Verify whether elevated counts reflect a local event/bioblitz rather than regional abundance.")

    # 2. Phenology / seasonality shift
    if phenology.get("out_of_season"):
        score += 34.0
        tags.append("out-of-season")
        share_pct = phenology["current_month_share"] * 100.0
        reasons.append(
            f"Only {share_pct:.1f}% of {phenology['regional_total']} regional records occur in month {phenology['current_month']} "
            f"(peak month {phenology['peak_month']}, {phenology['months_from_peak']} mo away)"
        )
        falsifications.append(
            "Inspect life stage in photos (e.g., overwintering juvenile/nymph, dead remains, or lingering individual) before claiming seasonal shift."
        )
    elif phenology.get("phenology_label") == "shoulder-season":
        score += 12.0
        tags.append("shoulder-season")
        reasons.append(
            f"Tail of seasonal window ({phenology['current_month_share'] * 100:.1f}% of regional history in month {phenology['current_month']})"
        )

    # 3. Vagrant / range-edge / novel invasive
    if vagrant.get("regional_vagrant"):
        score += 38.0
        tags.append("regional-vagrant")
        reasons.append(
            f"Only {vagrant['regional_total']} all-time regional research-grade records vs {vagrant['global_count']:,} globally"
        )
        falsifications.append("Recheck diagnostic field marks and local rare-species bulletins to rule out misidentification or escapee.")
    elif vagrant.get("novel_introduced"):
        score += 30.0
        tags.append("novel-introduced")
        reasons.append(
            f"Introduced taxon with only {vagrant['regional_total']} all-time regional records (possible early range frontier)"
        )
        falsifications.append("Verify wild vs planted/captive status and check state invasive-species records.")
    elif vagrant.get("regional_scarce"):
        score += 18.0
        tags.append("regional-scarce")
        reasons.append(
            f"Scarce regionally ({vagrant['regional_total']} regional records vs {vagrant['global_count']:,} globally)"
        )

    # 4. Perturbation / event flags (e.g., mortality/stranding, winter bloom)
    for flag in event_flags or []:
        if flag == "mortality-event":
            score += 22.0
            tags.append("mortality-stranding")
            reasons.append("Flagged with Alive-or-Dead: Dead annotation (possible stranding or perturbation)")
            falsifications.append("Cross-check wildlife rehab/agency reports to distinguish isolated roadkill from a broader mortality event.")
        elif flag == "flowering-event":
            score += 16.0
            tags.append("flowering-phenology")
            reasons.append("Community annotation records flowers on a sampled plant")

    # 5. Conservation / endemism (only for native taxa)
    if not introduced:
        if threatened:
            score += 12.0
            tags.append("threatened")
            reasons.append("iNaturalist threatened flag (keep location generalized)")
        if endemic:
            score += 10.0
            tags.append("endemic")
            reasons.append("Regional endemic taxon")

    # 6. Observer-independence check
    distinct = observer.get("distinct_observers", 0)
    obs_days = observer.get("observer_days", 0)
    if observer.get("single_observer_cluster"):
        score -= 18.0
        tags.append("single-observer-cluster")
        reasons.append(
            f"Caution: {observer['sample_count']} records came from 1 account (possible macro/local blitz rather than regional surge)"
        )
        falsifications.append("All recent records are from a single observer; look for independent second-site confirmation.")
    elif distinct >= 3:
        score += 14.0
        tags.append("multi-observer")
        reasons.append(f"Sample includes {distinct} known accounts ({obs_days} observer-days)")
    elif distinct == 2:
        score += 8.0
        reasons.append(f"Sample includes 2 known accounts ({obs_days} observer-days)")
    elif current_count == 1:
        falsifications.append("Single sighting; verify photo/audio diagnostic marks independently before scripting.")

    # 7. EPRS audio readiness (bonus for song + explainer pairing)
    if is_animal and commercial_audio_count > 0:
        score += 14.0
        tags.append("cc-audio-ready")
        reasons.append(f"{commercial_audio_count} CC0/CC-BY iNaturalist audio record(s) found for companion EPRS song (audition required)")
    elif is_animal:
        tags.append("audio-needed")
    else:
        tags.append("non-animal-explainer")

    if not falsifications:
        falsifications.append("Confirm current sightings reflect real biological change rather than shifting observer effort or habitat focus.")

    return round(score, 2), tags, reasons, falsifications


class _RateLimitedFetcher:
    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        timeout: float = 30.0,
        min_interval: float = MIN_REQUEST_INTERVAL_SECONDS,
        fetch_json: FetchJson | None = None,
        sleep_fn: SleepFn = time.sleep,
        cache_dir: Path | None = None,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.min_interval = min_interval
        self._custom_fetch = fetch_json
        self._sleep = sleep_fn
        self.cache_dir = cache_dir
        self._last_request_monotonic: float | None = None
        self.request_count = 0
        self.cache_hits = 0

    def get(
        self,
        endpoint: str,
        params: dict[str, Any],
        *,
        cache_key: str | None = None,
    ) -> tuple[str, dict[str, Any]]:
        clean_params = {k: str(v) for k, v in params.items() if v is not None and str(v) != ""}
        url = f"{INATURALIST_API}/{endpoint.lstrip('/')}?{urlencode(clean_params)}"
        cache_path: Path | None = None
        if cache_key and self.cache_dir is not None:
            safe_key = re.sub(r"[^A-Za-z0-9._-]+", "_", cache_key)
            cache_path = self.cache_dir / f"{safe_key}.json"
            if cache_path.is_file():
                try:
                    cached = json.loads(cache_path.read_text(encoding="utf-8"))
                    if isinstance(cached, dict):
                        self.cache_hits += 1
                        return url, cached
                except (OSError, json.JSONDecodeError):
                    pass

        if self._custom_fetch is not None:
            self.request_count += 1
            payload = self._custom_fetch(url)
            if not isinstance(payload, dict):
                raise ValueError(f"Invalid JSON payload for {url}")
            return url, payload

        now = time.monotonic()
        if self._last_request_monotonic is not None:
            elapsed = now - self._last_request_monotonic
            if elapsed < self.min_interval:
                self._sleep(self.min_interval - elapsed)
        self._last_request_monotonic = time.monotonic()
        self.request_count += 1
        raw = _sound_request(url, self.user_agent, self.timeout)
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError(f"Invalid JSON payload for {url}")
        if cache_path is not None:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload), encoding="utf-8")
            tmp.replace(cache_path)
        return url, payload


def _pre_rank_species(
    current_species: list[dict[str, Any]],
    baseline_counts: dict[int, int],
    *,
    effort_ratio: float | None,
    baseline_years: int,
    seen_taxa: set[int],
    limit: int,
) -> list[dict[str, Any]]:
    """Pre-select diverse high-potential anomaly taxa before deep histogram/observer calls."""
    candidates: list[dict[str, Any]] = []
    for entry in current_species:
        taxon = entry.get("taxon") or {}
        taxon_id = taxon.get("id")
        count = int(entry.get("count") or 0)
        if not isinstance(taxon_id, int) or count <= 0 or taxon_id in seen_taxa:
            continue
        if taxon.get("rank") not in {"species", "subspecies", "variety", "hybrid", "complex"}:
            continue
        base_sum = baseline_counts.get(taxon_id, 0)
        expected = effort_ratio * base_sum / baseline_years if effort_ratio is not None else None
        enrichment = count / expected if expected else None
        global_count = int(taxon.get("observations_count") or 0)
        introduced = bool(taxon.get("introduced"))
        threatened = bool(taxon.get("threatened"))
        endemic = bool(taxon.get("endemic"))

        pre_score = 0.0
        if effort_ratio is not None and base_sum == 0:
            pre_score += 40.0 + min(15.0, count * 3.0)
        elif enrichment is not None and enrichment >= 2.5 and count >= 2:
            pre_score += min(35.0, 12.0 + 6.0 * math.log2(enrichment))
        if not introduced and (threatened or endemic):
            pre_score += 14.0
        if not introduced and 0 < global_count < 3000:
            pre_score += 10.0
        elif effort_ratio is not None and base_sum == 0 and global_count >= 5000:
            # High global abundance + zero local baseline is a prime vagrant / out-of-season hint!
            pre_score += 16.0
        if taxon.get("preferred_common_name"):
            pre_score += 4.0

        candidates.append(
            {
                "taxon": taxon,
                "taxon_id": taxon_id,
                "current_count": count,
                "baseline_sum": base_sum,
                "pre_score": round(pre_score, 2),
            }
        )

    # Diversity-aware greedy selection so one iconic group (e.g., Aves or Fungi) doesn't consume all slots.
    candidates.sort(key=lambda item: (item["pre_score"], item["current_count"], -item["baseline_sum"]), reverse=True)
    selected: list[dict[str, Any]] = []
    group_counts: dict[str, int] = {}
    pool = list(candidates)
    while pool and len(selected) < limit:
        best_idx = 0
        best_val = -math.inf
        for idx, item in enumerate(pool):
            group = str(item["taxon"].get("iconic_taxon_name") or "Other")
            diversity_adj = 8.0 if group_counts.get(group, 0) == 0 else -3.0 * group_counts.get(group, 0)
            val = item["pre_score"] + diversity_adj
            if val > best_val:
                best_val = val
                best_idx = idx
        winner = pool.pop(best_idx)
        group = str(winner["taxon"].get("iconic_taxon_name") or "Other")
        group_counts[group] = group_counts.get(group, 0) + 1
        selected.append(winner)
    return selected


def scan_region(
    region: RegionSpec,
    *,
    end_date: date | None = None,
    days: int = 7,
    baseline_years: int = 3,
    animals_only: bool = False,
    inspect_top: int = 10,
    audio_check_top: int = 6,
    include_mortality_probe: bool = True,
    seen_taxa: set[int] | None = None,
    fetcher: _RateLimitedFetcher | None = None,
) -> dict[str, Any]:
    """Run the 5-lens ecological insight scan for one region."""
    end = end_date or date.today()
    seen = set(seen_taxa or ())
    client = fetcher or _RateLimitedFetcher()
    start_requests = client.request_count

    (curr_start, curr_end), baseline_windows = matched_baseline_windows(
        end, days=days, baseline_years=baseline_years
    )
    region_params = region.query_params()
    base_filters: dict[str, Any] = {
        **region_params,
        "quality_grade": "research",
        "captive": "false",
    }
    if animals_only:
        base_filters["taxon_id"] = ANIMALIA_TAXON_ID

    # 1. Current window species counts + total observations
    curr_species_url, curr_species_payload = client.get(
        "observations/species_counts",
        {**base_filters, "d1": curr_start.isoformat(), "d2": curr_end.isoformat(), "per_page": 100},
    )
    curr_total_url, curr_total_payload = client.get(
        "observations",
        {**base_filters, "d1": curr_start.isoformat(), "d2": curr_end.isoformat(), "per_page": 0},
    )
    current_species = curr_species_payload.get("results") or []
    current_total_obs = int(curr_total_payload.get("total_results") or 0)

    # 2. Matched multi-year baseline windows (cache historical prior-year responses when cache_dir is set)
    baseline_counts: dict[int, int] = {}
    baseline_window_summaries: list[dict[str, Any]] = []
    baseline_totals: list[int] = []
    truncated_windows: list[tuple[dict[str, Any], set[int], str]] = []
    scope_tag = "animals" if animals_only else "all"
    region_key = region.slug
    if region.hotspot_id is not None or region != REGIONS.get(region.slug):
        region_key += "_" + "_".join(region_params.values())
    for base_start, base_end in baseline_windows:
        base_key = f"baseline_{region_key}_{scope_tag}_{base_start.isoformat()}_{base_end.isoformat()}"
        window_filters = {**base_filters, "d1": base_start.isoformat(), "d2": base_end.isoformat()}
        _, base_species_payload = client.get(
            "observations/species_counts",
            {**window_filters, "per_page": 200},
            cache_key=base_key,
        )
        base_results = base_species_payload.get("results") or []
        total_taxa_in_window = int(base_species_payload.get("total_results") or len(base_results))
        if total_taxa_in_window > len(base_results):
            listed = {entry["taxon"]["id"] for entry in base_results}
            truncated_windows.append((window_filters, listed, base_key))
        # Use the same observation denominator as the current week, including
        # observations identified above species rank.
        _, base_total_payload = client.get(
            "observations", {**window_filters, "per_page": 0}, cache_key=f"{base_key}_total"
        )
        win_total = base_total_payload.get("total_results")
        if type(win_total) is not int or win_total < 0:
            raise ValueError(f"Invalid matched-week observation total for {region.label}, {base_start}")
        baseline_totals.append(win_total)
        baseline_window_summaries.append(
            {"d1": base_start.isoformat(), "d2": base_end.isoformat(), "total_observations": win_total}
        )
        for entry in base_results:
            tid = (entry.get("taxon") or {}).get("id")
            if isinstance(tid, int):
                baseline_counts[tid] = baseline_counts.get(tid, 0) + int(entry.get("count") or 0)

    mean_baseline_obs = sum(baseline_totals) / max(1, len(baseline_totals))
    effort_ratio = current_total_obs / mean_baseline_obs if mean_baseline_obs > 0 else None

    # Optional mortality/stranding probe (Alive or Dead: Dead = term 17, value 19)
    mortality_taxa: set[int] = set()
    mortality_probe_summary: dict[str, Any] | None = None
    if include_mortality_probe:
        mort_url, mort_payload = client.get(
            "observations/species_counts",
            {
                **base_filters,
                "d1": curr_start.isoformat(),
                "d2": curr_end.isoformat(),
                "term_id": 17,
                "term_value_id": 19,
                "per_page": 20,
            },
        )
        mort_results = mort_payload.get("results") or []
        for entry in mort_results:
            tid = (entry.get("taxon") or {}).get("id")
            if isinstance(tid, int):
                mortality_taxa.add(tid)
        mortality_probe_summary = {
            "query_url": mort_url,
            "total_taxa": int(mort_payload.get("total_results") or len(mort_results)),
            "top_taxa": [
                {
                    "taxon_id": (e.get("taxon") or {}).get("id"),
                    "scientific_name": (e.get("taxon") or {}).get("name"),
                    "common_name": (e.get("taxon") or {}).get("preferred_common_name"),
                    "count": int(e.get("count") or 0),
                }
                for e in mort_results[:5]
            ],
        }

    # 3. Pre-select top candidates for deep phenology + observer + vagrant audit
    shortlist = _pre_rank_species(
        current_species,
        baseline_counts,
        effort_ratio=effort_ratio,
        baseline_years=baseline_years,
        seen_taxa=seen,
        limit=inspect_top,
    )

    # Also ensure any mortality taxon seen >= 2 times enters inspection if room
    shortlist_ids = {item["taxon_id"] for item in shortlist}
    if include_mortality_probe and mortality_taxa:
        for entry in current_species:
            taxon = entry.get("taxon") or {}
            tid = taxon.get("id")
            if isinstance(tid, int) and tid in mortality_taxa and tid not in shortlist_ids and tid not in seen:
                count = int(entry.get("count") or 0)
                if count >= 2:
                    base_sum = baseline_counts.get(tid, 0)
                    shortlist.append(
                        {
                            "taxon": taxon,
                            "taxon_id": tid,
                            "current_count": count,
                            "baseline_sum": base_sum,
                            "pre_score": 30.0,
                        }
                    )
                    shortlist_ids.add(tid)
                    break

    findings: list[dict[str, Any]] = []
    for item in shortlist:
        taxon = item["taxon"]
        tid = item["taxon_id"]
        hist_url, hist_payload = client.get(
            "observations/histogram",
            {
                **region_params,
                "taxon_id": tid,
                "date_field": "observed",
                "interval": "month_of_year",
                "quality_grade": "research",
                "captive": "false",
            },
        )
        month_hist = (hist_payload.get("results") or {}).get("month_of_year") or {}
        phenology = analyze_phenology(month_hist, curr_end.month)
        vagrant = classify_vagrant(
            phenology["regional_total"],
            int(taxon.get("observations_count") or 0),
            introduced=bool(taxon.get("introduced")),
        )

        obs_url, obs_payload = client.get(
            "observations",
            {
                **region_params,
                "taxon_id": tid,
                "d1": curr_start.isoformat(),
                "d2": curr_end.isoformat(),
                "quality_grade": "research",
                "captive": "false",
                "order_by": "observed_on",
                "order": "desc",
                "per_page": 30,
            },
        )
        observer = summarize_observer_independence(obs_payload.get("results") or [])
        event_flags: list[str] = []
        if tid in mortality_taxa or "17:19" in observer["annotation_counts"]:
            event_flags.append("mortality-event")
        if "12:13" in observer["annotation_counts"]:
            event_flags.append("flowering-event")

        # A species missing from a truncated page may still have been reported.
        # Query only the shortlisted taxa missing from each matched week.
        effective_baseline_sum = item["baseline_sum"]
        count_urls = []
        for window_filters, listed, base_key in truncated_windows:
            if tid in listed:
                continue
            url, counts = client.get(
                "observations",
                {**window_filters, "taxon_id": tid, "per_page": 0},
                cache_key=f"{base_key}_taxon_{tid}",
            )
            count = counts.get("total_results")
            if type(count) is not int or count < 0:
                raise ValueError(f"Invalid observation total for {url}")
            effective_baseline_sum += count
            count_urls.append(url)
        expected = effective_baseline_sum * effort_ratio / baseline_years if effort_ratio is not None else None
        effective_expected = round(expected, 2) if expected is not None else None
        effective_enrichment = round(item["current_count"] / expected, 2) if expected else None

        prelim_score, tags, reasons, falsifications = score_insight(
            current_count=item["current_count"],
            baseline_sum=effective_baseline_sum,
            expected_count=effective_expected,
            enrichment_ratio=effective_enrichment,
            phenology=phenology,
            vagrant=vagrant,
            observer=observer,
            taxon=taxon,
            commercial_audio_count=0,
            event_flags=event_flags,
        )
        is_animal = tid == ANIMALIA_TAXON_ID or ANIMALIA_TAXON_ID in (taxon.get("ancestor_ids") or [])
        findings.append(
            {
                "region_slug": region.slug,
                "region_label": region.label,
                "taxon_id": tid,
                "scientific_name": taxon.get("name"),
                "common_name": taxon.get("preferred_common_name") or taxon.get("name"),
                "iconic_taxon_name": taxon.get("iconic_taxon_name") or "Life",
                "is_animal": is_animal,
                "introduced": bool(taxon.get("introduced")),
                "threatened": bool(taxon.get("threatened")),
                "endemic": bool(taxon.get("endemic")),
                "global_observations_count": int(taxon.get("observations_count") or 0),
                "current_count": item["current_count"],
                "baseline_sum": effective_baseline_sum,
                "baseline_years": baseline_years,
                "expected_count": effective_expected,
                "enrichment_ratio": effective_enrichment,
                "phenology": phenology,
                "vagrant": vagrant,
                "observer": observer,
                "event_flags": event_flags,
                "commercial_audio": {"checked": False, "count": 0, "candidates": []},
                "score": prelim_score,
                "anomaly_tags": tags,
                "reasons": reasons,
                "falsification_checks": falsifications,
                "evidence_urls": {
                    "sample_observation": observer["sample_observation_url"],
                    "current_query": obs_url,
                    "baseline_count_queries": count_urls,
                    "phenology_histogram": hist_url,
                    "taxon_page": f"https://www.inaturalist.org/taxa/{tid}",
                },
            }
        )

    # 4. Check global CC0/CC-BY audio availability for top Animalia findings
    findings.sort(key=lambda f: (f["score"], f["observer"]["distinct_observers"], f["current_count"]), reverse=True)
    audio_checked = 0
    for finding in findings:
        if audio_checked >= audio_check_top:
            break
        if not finding["is_animal"]:
            continue
        audio_checked += 1
        audio_url, audio_payload = client.get(
            "observations",
            {
                "taxon_id": finding["taxon_id"],
                "sounds": "true",
                "sound_license": "cc0,cc-by",
                "quality_grade": "research",
                "captive": "false",
                "order_by": "votes",
                "order": "desc",
                "per_page": 3,
            },
        )
        sounds = extract_commercial_sounds(audio_payload.get("results") or [])
        total_audio = int(audio_payload.get("total_results") or len(sounds))
        finding["commercial_audio"] = {
            "checked": True,
            "total_matching_observations": total_audio,
            "count": len(sounds),
            "query_url": audio_url,
            "candidates": sounds[:3],
        }
        # Recompute score incorporating verified CC0/CC-BY audio availability
        taxon_stub = {
            "id": finding["taxon_id"],
            "ancestor_ids": [ANIMALIA_TAXON_ID] if finding["is_animal"] else [],
            "introduced": finding["introduced"],
            "threatened": finding["threatened"],
            "endemic": finding["endemic"],
        }
        new_score, tags, reasons, falsifications = score_insight(
            current_count=finding["current_count"],
            baseline_sum=finding["baseline_sum"],
            expected_count=finding["expected_count"],
            enrichment_ratio=finding["enrichment_ratio"],
            phenology=finding["phenology"],
            vagrant=finding["vagrant"],
            observer=finding["observer"],
            taxon=taxon_stub,
            commercial_audio_count=len(sounds),
            event_flags=finding["event_flags"],
        )
        finding["score"] = new_score
        finding["anomaly_tags"] = tags
        finding["reasons"] = reasons
        finding["falsification_checks"] = falsifications

    findings.sort(key=lambda f: (f["score"], f["observer"]["distinct_observers"], f["current_count"]), reverse=True)

    # Geography orders the reading list only, after the evidence and media checks.
    for finding in findings:
        finding["editorial_weight"] = region.editorial_weight
        finding["editorial_score"] = round(finding["score"] * region.editorial_weight, 3)

    return {
        "region": region.to_dict(),
        "window": {
            "d1": curr_start.isoformat(),
            "d2": curr_end.isoformat(),
            "days": days,
            "baseline_years": baseline_years,
        },
        "effort": {
            "current_total_observations": current_total_obs,
            "baseline_windows": baseline_window_summaries,
            "mean_baseline_observations": round(mean_baseline_obs, 1),
            "effort_ratio": round(effort_ratio, 3) if effort_ratio is not None else None,
        },
        "queries": {
            "current_species_counts": curr_species_url,
            "current_observations_total": curr_total_url,
        },
        "mortality_probe": mortality_probe_summary,
        "requests_used": client.request_count - start_requests,
        "findings": findings,
    }


def run_insights_scan(
    regions: list[RegionSpec],
    *,
    end_date: date | None = None,
    days: int = 7,
    baseline_years: int = 3,
    animals_only: bool = False,
    inspect_top: int = 10,
    audio_check_top: int = 6,
    include_mortality_probe: bool = True,
    seen_taxa: set[int] | None = None,
    cache_dir: Path | None = None,
    fetch_json: FetchJson | None = None,
    sleep_fn: SleepFn = time.sleep,
) -> dict[str, Any]:
    """Run the multi-lens scan across one or more Oregon/global regions.

    Stops cleanly on API errors (such as HTTP 429 throttling) without retrying
    in a loop, preserving any regions already completed before the error.
    """
    end = end_date or date.today()
    fetcher = _RateLimitedFetcher(fetch_json=fetch_json, sleep_fn=sleep_fn, cache_dir=cache_dir)
    region_reports: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for region in regions:
        try:
            region_reports.append(
                scan_region(
                    region,
                    end_date=end,
                    days=days,
                    baseline_years=baseline_years,
                    animals_only=animals_only,
                    inspect_top=inspect_top,
                    audio_check_top=audio_check_top,
                    include_mortality_probe=include_mortality_probe,
                    seen_taxa=seen_taxa,
                    fetcher=fetcher,
                )
            )
        except RuntimeError as exc:
            errors.append({"region": region.slug, "error": str(exc)})
            cause = exc.__cause__
            if ((isinstance(cause, HTTPError) and cause.code in {429, 503})
                    or re.search(r"\bHTTP (?:Error )?(?:429|503)\b", str(exc))):
                # One service-wide throttle or maintenance response covers every region.
                break
    if not region_reports and errors:
        raise RuntimeError(errors[0]["error"])

    # Keep the raw score for scientific comparisons and backlog admission.
    all_findings = [
        finding
        for rep in region_reports
        for finding in rep["findings"]
    ]
    all_findings.sort(
        key=lambda f: (f["editorial_score"], f["observer"]["distinct_observers"], f["current_count"]),
        reverse=True,
    )

    return {
        "schema": SCHEMA,
        "retrieved_at": utc_now(),
        "target_date": end.isoformat(),
        "parameters": {
            "days": days,
            "baseline_years": baseline_years,
            "animals_only": animals_only,
            "inspect_top": inspect_top,
            "audio_check_top": audio_check_top,
            "include_mortality_probe": include_mortality_probe,
            "regions": [r.slug for r in regions],
        },
        "requests_total": fetcher.request_count,
        "cache_hits": fetcher.cache_hits,
        "errors": errors,
        "boundary": (
            "Community-vetted research-grade iNaturalist evidence only. "
            "No precise coordinates exported; sensitive taxa locations withheld. "
            "Effort-normalized baselines flag anomalies for scientific verification, "
            "not proof of absence, abundance, or climate causation. "
            "Audio candidates require audible review before music production."
        ),
        "regions": region_reports,
        "top_insights": all_findings[:25],
    }


def render_markdown_brief(report: dict[str, Any]) -> str:
    """Render a concise Markdown editorial brief from an insights JSON report."""
    lines = [
        f"# Ecological Insight Radar · {report['target_date']}",
        "",
        f"Retrieved `{report['retrieved_at']}` · {report['requests_total']} API calls · "
        f"{report['parameters']['days']}-day window vs {report['parameters']['baseline_years']} matched prior-year "
        f"{'window' if report['parameters']['baseline_years'] == 1 else 'windows'}.",
        "",
        f"> {report['boundary']}",
        "",
        "## Regional effort baselines",
        "",
        "| Region | Group | Current obs | Mean baseline obs | Effort ratio | Findings |",
        "| --- | --- | ---: | ---: | ---: | ---: |",
    ]
    if report.get("schema") in (None, "eprs.wildlife-insights/v1"):
        lines[4:4] = [
            "> This archived scan could estimate missing weekly counts from monthly history. "
            "Recheck the matched weeks before using its counts, scores or ratios in a release.",
            "",
        ]
    if report.get("schema") != SCHEMA:
        lines[4:4] = [
            "> This archived scan could count records without a user as separate accounts. "
            "Verify observer identities before quoting its observer counts or ranking.",
            "",
        ]
    for reg in report.get("regions") or []:
        eff = reg["effort"]
        effort_label = "unavailable" if eff["effort_ratio"] is None else f"{eff['effort_ratio']:.2f}x"
        lines.append(
            f"| {reg['region']['label']} | {reg['region']['group']} | "
            f"{eff['current_total_observations']:,} | {eff['mean_baseline_observations']:,.1f} | "
            f"{effort_label} | {len(reg['findings'])} |"
        )
    samples = [r["region"]["hotspot_sample"] for r in report.get("regions", []) if r["region"].get("hotspot_sample")]
    if samples:
        lines.extend(["", f"Search areas chosen from [Liu et al., Figure 4]({HOTSPOT_STUDY}). "
                      "Counts apply only to each sample area.", ""])
        for sample in samples:
            lines.append(f"- Region {sample['id']} · {sample['name']} · {sample['sample']}")
    lines.extend(["", "## Ranked ecological anomalies", ""])
    for idx, f in enumerate(report.get("top_insights") or [], start=1):
        tags = ", ".join(f"`{t}`" for t in f["anomaly_tags"])
        audio_info = f["commercial_audio"]
        audio_badge = (
            f"CC audio ready ({audio_info['count']} sample(s))"
            if audio_info.get("count", 0) > 0
            else ("Animal — audio needed" if f["is_animal"] else "Non-animal explainer")
        )
        lines.append(
            f"### {idx}. {f['common_name']} (*{f['scientific_name']}*) — {f['region_label']} · Score {f['score']}"
        )
        if "editorial_score" in f:
            lines.append(f"Reading priority {f['editorial_score']} (score × {f['editorial_weight']} for geography).")
        lines.append("")
        lines.append(
            f"- **Group:** {f['iconic_taxon_name']} · **Tags:** {tags} · **Production lane:** {audio_badge}"
        )
        ratio = f["enrichment_ratio"]
        comparison = "no historical reporting effort"
        if f["expected_count"] is not None:
            fold_change = f"{ratio}x" if ratio is not None else "no fold change from zero"
            comparison = f"expected {f['expected_count']}, {fold_change}"
        lines.append(
            f"- **Counts:** {f['current_count']} current / {f['baseline_sum']} pooled baseline "
            f"({f['baseline_years']} yrs, {comparison}) · "
            f"**Observers:** {f['observer']['distinct_observers']} accounts, {f['observer']['observer_days']} observer-days"
        )
        if f["observer"].get("unknown_observer_records"):
            lines.append(f"- **Records with unknown observer:** {f['observer']['unknown_observer_records']} in this sample")
        if f["observer"].get("annotation_counts"):
            labels = ", ".join(f["observer"]["annotations"])
            lines.append(f"- **Annotations in the {f['observer']['sample_count']}-record sample:** {labels}")
        phen = f["phenology"]
        if phen["regional_total"] > 0:
            lines.append(
                f"- **Phenology & range:** {phen['current_month_share'] * 100:.1f}% of {phen['regional_total']} "
                f"regional records in month {phen['current_month']} (peak month {phen['peak_month']}); "
                f"global records: {f['global_observations_count']:,} (`{f['vagrant']['status']}`)"
            )
        lines.append(f"- **Why it surfaced:** {'; '.join(f['reasons'])}")
        lines.append(f"- **Falsification check:** {'; '.join(f['falsification_checks'])}")
        obs_url = f["evidence_urls"].get("sample_observation")
        taxon_url = f["evidence_urls"].get("taxon_page")
        link_bits = [bit for bit in (
            f"[Sample record]({obs_url})" if obs_url else None,
            f"[Taxon]({taxon_url})" if taxon_url else None,
        ) if bit]
        if audio_info.get("candidates"):
            best_audio = audio_info["candidates"][0]
            link_bits.append(
                f"[CC audio ({best_audio['license_code'].upper()})]({best_audio['observation_url']})"
            )
        lines.append(f"- **Evidence:** {' · '.join(link_bits)}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def load_seen_taxa(backlog_path: Path, *, cooldown_days: int = 14, today: date | None = None) -> set[int]:
    """Return taxon IDs recently produced or surfaced within the cooldown window."""
    if not backlog_path.is_file():
        return set()
    data = json.loads(backlog_path.read_text(encoding="utf-8"))
    ref_day = today or date.today()
    seen: set[int] = set()
    for entry in data.get("entries") or []:
        status = entry.get("status")
        tid = entry.get("taxon_id")
        if not isinstance(tid, int):
            continue
        if status in {"produced", "rejected"}:
            seen.add(tid)
            continue
        last_seen_raw = entry.get("last_surfaced_date")
        if status in {"shortlisted", "in-production"} and isinstance(last_seen_raw, str):
            try:
                last_seen = date.fromisoformat(last_seen_raw[:10])
            except ValueError:
                continue
            if (ref_day - last_seen).days <= cooldown_days:
                seen.add(tid)
    return seen


def update_backlog(backlog_path: Path, report: dict[str, Any], *, min_score: float = 35.0) -> dict[str, Any]:
    """Merge new findings into a persistent deduplicated research backlog atomically."""
    existing: dict[str, Any]
    if backlog_path.is_file():
        existing = json.loads(backlog_path.read_text(encoding="utf-8"))
    else:
        existing = {
            "schema": BACKLOG_SCHEMA,
            "created_at": utc_now(),
            "updated_at": utc_now(),
            "entries": [],
        }

    entries_by_key: dict[str, dict[str, Any]] = {
        str(e["key"]): e for e in existing.get("entries") or [] if isinstance(e, dict) and e.get("key")
    }
    target_date = report["target_date"]
    incoming_method = report.get("schema") or "eprs.wildlife-insights/v1"

    for finding in report.get("top_insights") or []:
        key = f"{finding['region_slug']}:taxon-{finding['taxon_id']}"
        current = entries_by_key.get(key)
        previous_method = (current or {}).get("score_schema") or "eprs.wildlife-insights/v1"
        replaces_legacy = current is not None and (
            SCORE_VERSIONS.get(incoming_method, 0) > SCORE_VERSIONS.get(previous_method, 0)
        )
        if not replaces_legacy and float(finding.get("score") or 0.0) < min_score:
            continue
        if current is None:
            entries_by_key[key] = {
                "key": key,
                "status": "new",
                "first_surfaced_date": target_date,
                "last_surfaced_date": target_date,
                "sightings_days": [target_date],
                "region_slug": finding["region_slug"],
                "region_label": finding["region_label"],
                "taxon_id": finding["taxon_id"],
                "scientific_name": finding["scientific_name"],
                "common_name": finding["common_name"],
                "iconic_taxon_name": finding["iconic_taxon_name"],
                "is_animal": finding["is_animal"],
                "best_score": finding["score"],
                "score_schema": incoming_method,
                "anomaly_tags": finding["anomaly_tags"],
                "reasons": finding["reasons"],
                "falsification_checks": finding["falsification_checks"],
                "commercial_audio_count": finding["commercial_audio"].get("count", 0),
                "commercial_audio_sample": (finding["commercial_audio"].get("candidates") or [None])[0],
                "sample_observation_url": finding["evidence_urls"].get("sample_observation"),
                "taxon_url": finding["evidence_urls"].get("taxon_page"),
                "notes": [],
            }
        else:
            current["last_surfaced_date"] = target_date
            if target_date not in current.get("sightings_days", []):
                current.setdefault("sightings_days", []).append(target_date)
            if replaces_legacy or (previous_method == incoming_method and finding["score"] > float(current.get("best_score") or 0.0)):
                current["best_score"] = finding["score"]
                current["score_schema"] = incoming_method
                current["anomaly_tags"] = finding["anomaly_tags"]
                current["reasons"] = finding["reasons"]
                current["falsification_checks"] = finding["falsification_checks"]
            if finding["commercial_audio"].get("count", 0) > int(current.get("commercial_audio_count") or 0):
                current["commercial_audio_count"] = finding["commercial_audio"]["count"]
                current["commercial_audio_sample"] = (finding["commercial_audio"].get("candidates") or [None])[0]

    # Archived entries retain their original evidence scores and eligibility.
    for entry in entries_by_key.values():
        region = REGIONS.get(entry.get("region_slug"))
        weight = region.editorial_weight if region else 1.0
        entry["editorial_weight"] = weight
        entry["editorial_score"] = round(float(entry.get("best_score") or 0.0) * weight, 3)
    ordered = sorted(
        entries_by_key.values(),
        key=lambda e: (
            e.get("status") not in {"produced", "rejected"},
            e["editorial_score"],
            len(e.get("sightings_days") or []),
        ),
        reverse=True,
    )
    updated = {
        "schema": BACKLOG_SCHEMA,
        "created_at": existing.get("created_at") or utc_now(),
        "updated_at": utc_now(),
        "entries": ordered,
    }
    backlog_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = backlog_path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(updated, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(backlog_path)
    return updated


def save_report(report: dict[str, Any], output: Path, *, markdown_out: Path | None = None) -> None:
    """Write report atomically and refuse to overwrite prior dated evidence."""
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing insights report: {output}")
    if markdown_out is not None and markdown_out.exists():
        raise FileExistsError(f"Refusing to overwrite existing markdown brief: {markdown_out}")
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_json = output.with_suffix(output.suffix + ".tmp")
    tmp_json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    tmp_json.replace(output)
    if markdown_out is not None:
        markdown_out.parent.mkdir(parents=True, exist_ok=True)
        tmp_md = markdown_out.with_suffix(markdown_out.suffix + ".tmp")
        tmp_md.write_text(render_markdown_brief(report), encoding="utf-8")
        tmp_md.replace(markdown_out)
