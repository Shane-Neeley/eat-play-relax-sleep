"""Shared checks for iNaturalist photos, recordings and discovery cards."""

import re
from urllib.parse import urlparse


def has_named_credit(attribution: object) -> bool:
    """Reject empty credit templates and EPRS's legacy missing-credit placeholder."""
    if not isinstance(attribution, str) or not attribution.strip():
        return False
    boilerplate = re.fullmatch(
        r"Attribution not supplied by iNaturalist|no rights reserved|"
        r"(?:(?:\(c\)|©)\s*)?,?\s*(?:some rights reserved\s*)?"
        r"(?:(?:photo|sound) licensed\s+)?\(?cc[- ]by(?: 4\.0)?\)?", attribution.strip(), re.IGNORECASE,
    )
    return boilerplate is None


def is_sensitive_observation(observation: dict) -> bool:
    """Honor the privacy flags in both v1 observations and iNaturalist Agent cards."""
    taxon = observation.get("taxon")
    return bool(
        observation.get("sensitive") or observation.get("obscured") or observation.get("coordinates_obscured")
        or (isinstance(taxon, dict) and taxon.get("threatened"))
        or any(observation.get(key) not in (None, "open") for key in ("geoprivacy", "taxon_geoprivacy"))
    )


def requested_observation(payload: object, observation_id: int) -> dict:
    results = payload.get("results") if isinstance(payload, dict) else None
    if not isinstance(results, list) or len(results) != 1 or not isinstance(results[0], dict):
        raise ValueError(f"iNaturalist observation was not found: {observation_id}")
    if type(results[0].get("id")) is not int or results[0]["id"] != observation_id:
        raise ValueError(f"iNaturalist returned a different observation than requested: {observation_id}")
    return results[0]


def is_observation_url(value: object, observation_id: int) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return (
        parsed.scheme == "https" and parsed.netloc in {"www.inaturalist.org", "inaturalist.org"}
        and parsed.path == f"/observations/{observation_id}"
    )
