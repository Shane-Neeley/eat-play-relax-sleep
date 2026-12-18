# Multi-lens Ecological Insights Radar

For daily CashForClankers picks, follow the
[daily audience review](YOUTUBE_ANALYTICS.md#daily-audience-review) before
ranking leads or producing a cut. Consider a fresh take on a top performer
and a random wildcard or hunch. Keep audience demand separate from evidence
of an ecological anomaly. Record the choice and test in the existing handoff.

Use `scripts/wildlife_insights.py` to discover surprising, effort-checked
ecological anomalies in Oregon and across a rotating network of global climate
and biodiversity sentinels. It complements `scripts/wildlife_scout.py` (which
ranks one recent page of observations) by testing each candidate across five
distinct statistical and biological lenses:

1. **Effort-normalized multi-year baseline divergence** (`/v1/observations/species_counts`):
   compares the current rolling window against matched calendar windows across
   the prior 3–5 years, normalizing by total regional observation volume so
   the two counts can be compared as shares of regional reports. A survey or
   a change in observers can still change that share.
2. **Observer-independence audit**: counts distinct accounts and observer-days
   for every top candidate, flagging `single-observer-cluster` bursts (such as
   one macro photographer logging ten tiny invertebrates in one afternoon) and
   summarizing community annotations for the sampled organisms. A track, scat
   or bone can explain why a species has reports outside its usual season.
3. **Regional phenology & seasonality shift** (`/v1/observations/histogram`):
   measures the historical monthly distribution of each species in that region
   to catch out-of-season arrivals (`current_month_share <= 3%` and `>= 2`
   months from peak), warming-winter persistence, and life-stage puzzles.
4. **Vagrant & novel-invasive range-edge ratio**: contrasts all-time regional
   records against global iNaturalist records. Tiny regional totals (`<= 15`)
   paired with high global totals (`>= 500`) flag a species for a regional
   range check. A museum specimen may document an earlier local occurrence.
5. **Perturbation probes & CC0/CC-BY audio readiness**: checks `Alive or Dead:
   Dead` (`term_id=17&term_value_id=19`) for stranding/mortality events and
   probes global research-grade iNaturalist audio licensed `cc0` or attributed
   `cc-by` so EPRS knows immediately which anomalies can pair a Science
   Explainer Short with a companion EPRS song.

## Where to look

The daily scan starts with Portland metro and the Oregon coast. One global
slot visits a local sample from [Liu et al., Figure 4](https://doi.org/10.1126/sciadv.aeg8389)
and the other cycles through the ten existing sentinel sites. With
`--global-count 0` only Oregon runs. With one slot the two rotations alternate.
With two or more slots one goes to the sample and the rest to regular sites.
The [field scout](FIELD_SCOUT.md) uses the same sample for a given date.

Liu and colleagues used rare vascular plant records and checked coverage of
terrestrial vertebrates. Their final map includes the 36 previously recognized
hotspots, with 21 boundaries revised, plus 13 new ones. Each number identifies
a region. Stepping 17 places through the list each day covers all 49 in 49
days and spreads consecutive searches across continents.

We chose [one local rectangle](../src/eprs/hotspot-samples.json) per region
and checked that each fits inside its named area in [Data S5](https://pmc.ncbi.nlm.nih.gov/articles/PMC13860331/).
Search the same rectangle across comparison years. Report the locality,
dates and effort. One window cannot represent the entire region. The map
cannot establish a particular observation's location, threat status, rarity
or habitat quality. Marine leads still need independent marine evidence.

For the combined list and backlog, `editorial_score` multiplies the original
`score` by one search-area weight. Portland gets ×1.30, other Oregon scans
×1.15, the rotating or explicitly named hotspot sample ×1.05 and other
searches ×1.00. The weights express production preferences. Anomaly tags,
backlog admission, media checks and the regional evidence score keep their
existing rules. A strong lead anywhere can still finish first.

## Usage

```sh
# List built-in Oregon and global sentinel regions
uv run python scripts/wildlife_insights.py --list-regions

# Daily scan with two home regions, one hotspot sample and one regular global site
uv run python scripts/wildlife_insights.py \
  --region daily --days 7 --baseline-years 3 \
  --backlog .eprs-local/wildlife-insights/backlog.json \
  --out .eprs-local/wildlife-insights/insights-DATE.json \
  --markdown-out .eprs-local/wildlife-insights/insights-DATE.md

# Compare Oregon with the Overberg sample of the Cape Floristic Region
uv run python scripts/wildlife_insights.py --region oregon-state --region hotspot-26 \
  --out .eprs-local/wildlife-insights/oregon-overberg-DATE.json

# Focused scan of Oregon High Desert + Monterey Upwelling + Alaska Subarctic
uv run python scripts/wildlife_insights.py \
  --region oregon-high-desert --region monterey-upwelling --region alaska-subarctic \
  --days 10 --baseline-years 4 \
  --out .eprs-local/wildlife-insights/focused-DATE.json \
  --markdown-out .eprs-local/wildlife-insights/focused-DATE.md
```

Use `hotspot_sample` with the same number in iNaturalist Agent when its
schema supports it. To refresh both the Python package and standalone browser
script after a catalog change, run
`python3 scripts/sync_hotspot_samples.py ../inaturalist-agent/src/hotspot-samples.json`,
bump the scout version and run the scout tests. The study polygons stay
outside the packages.

## Boundaries and scientific honesty

- Each network read uses the radar’s request interval (`MIN_REQUEST_INTERVAL_SECONDS`)
  with a descriptive `User-Agent`, never overwriting prior dated reports.
- Only known user IDs or logins contribute accounts and observer-days. Check
  `unknown_observer_records` for the rest of the sample. Earlier v1/v2
  reports could count an unidentified report as a separate account. A fresh
  scan replaces its older score in the backlog.
- The JSON observer audit preserves annotation counts by iNaturalist
  `attribute_id:value_id`. The Markdown brief labels them for the most recent
  sample of up to 30 records. A record contributes at most once per pair.
  Annotations with negative vote scores are excluded from these sample counts.
  Leaves describe the focal plant. A host tree's foliage and a fern
  growing on its trunk require separate evidence. [iNaturalist controlled terms](https://api.inaturalist.org/v1/controlled_terms?locale=en)
- In archived summaries without `annotation_counts`, the old labels “Track,”
  “Scat” and “Feather” represented Scat (22:25), Track (22:26) and Bone
  (22:27), respectively. Check the original records before using those labels.
- Reports identify the public search region. The observer audit withholds
  place labels for sensitive records and leaves out individual coordinates.
- A zero in matched prior-year windows applies only to that exact query and
  never proves historical absence. Always inspect life stage, diagnostic marks,
  and primary regional bulletins/literature before making a climate or vagrancy
  claim.
- A species can fall below the first historical page of 200 taxa. For each
  shortlisted species missing from a truncated page, the radar retrieves the
  count for that species, region and exact week. The JSON preserves those
  query URLs. A zero baseline has no defined fold change. When the whole region
  has no reports in the comparison weeks, the reporting trend is unknown.
  The monthly histogram answers a separate question about seasonality.
  Reports marked `eprs.wildlife-insights/v1` could estimate a missing weekly
  count from that histogram. Recheck those older leads before quoting a trend.
- Discovering a `cc0` or `cc-by` sound URL does not prove the target animal is
  audible. Freeze with `eprs inaturalist`, audit, and audition before composing.
