# Regional creative discovery

Start with Oregon (iNaturalist place 10) before the daily producer selects an animal seed. For a sound search, use the second command. Space requests by at least 1.1 seconds.

```sh
uv run python scripts/wildlife_scout.py --place-id 10 --days 7 \
  --out .eprs-local/producer/oregon-DATE.json
uv run python scripts/wildlife_scout.py --place-id 10 --days 30 --sounds \
  --out .eprs-local/producer/oregon-sounds-DATE.json
```

For an optional comparison, run one more search on the same day with matching `--days` and media filters. This example pairs with the first Oregon search.

```sh
uv run python scripts/wildlife_scout.py --hotspot-sample daily --days 7 \
  --out .eprs-local/producer/hotspot-DATE.json
```

Use `daily` to rotate by local date or a number from 1 to 49 to choose a region from [Liu et al., Figure 4](https://doi.org/10.1126/sciadv.aeg8389). These numbers identify regions and carry no priority order. Each sample searches one local box we chose. The report records the box and source under `region`. The box cannot establish that an observation falls within a study boundary or that a species is threatened.

Each run searches a single area and ranks one page using the same criteria. Resolve other place IDs through iNaturalist. Use unique output names. Failed requests preserve prior reports. The command sends no notifications.

`--watch-taxon` and `--seen-taxon` accept repeated taxon IDs; `--limit` controls the shortlist. Use recently selected taxa as seen, not every downloaded candidate: overflow must remain eligible. The ranking considers watchlists, community status flags, a global record-count proxy, identification quality and usable media. It excludes plants/captive observations and omits conservation/rarity bonuses for introduced taxa. It ranks only the latest 100 results, not the entire region; use narrower regional or sound queries when appropriate. Global counts do not establish biological rarity. The report exposes no precise locations.

Audio and images retain separate licenses and credits. CC0 and attributed CC BY are candidates for reuse, not proof of species identity or completed release clearance. Other media remain reference-only. The endpoint does not supply video assets. Field photos can inform separately credited video compositions; illustrations must be labelled as such.

Open `studio/lab.html` via `make studio`, import a report, select seeds and export a production brief. The brief is a producer input, not an execution or publication action. Read its intent, voice, tuning, album, picture and detailed instructions alongside `docs/PRODUCER.md`.

For actual sound use, freeze the source with `eprs inaturalist`, run study and audit, select a verified audible window, and preserve the original plus cut lineage. Keep classifications separate from detection timestamps. Use pulse-train, sustained-call or transient behavior based on the recording. Do not invent listening evidence.

For multi-year effort-normalized anomaly detection, out-of-season phenology histograms, local-vs-global vagrant screening, and rotating global sentinels, use [WILDLIFE_INSIGHTS.md](WILDLIFE_INSIGHTS.md) (`scripts/wildlife_insights.py`).

## Investigate a field week

Start with one local station and one overseas station. Animal Mode supports a named station, date range, radius and taxon. Check its query trace for the requested window and any fallback. Use a public town center. Rotate among different overseas stations and habitats, and compare each region with its own seasonal history. Check the producer claims and explainer receipts before selecting leads.

Choose one question before looking up the comparison. A late adult, a fresh gall exit hole, a mismatch between migration and flowering, or a storm-displaced visitor each suggests a different field test. Common species can reveal changes that a rarity ranking misses. Log the alternatives considered so an interesting result discovered after many searches is recognizable as exploratory.

Use the same seven observation dates, radius, quality grade and broader comparison taxon in each year. Choose the comparison group before counting. For example, for a rough-skinned newt question around Portland, use amphibians. From the repository root run the following with a fresh output path. Set the end date explicitly to replay an earlier window.

```sh
PYTHONPATH=src uv run --locked python scripts/field_week.py \
  --lat 45.5152 --lng=-122.6784 --radius 50 --species 27826 --group 20978 \
  --out .eprs-local/explainers/portland-newt-WEEK.json
```

Read the focal reports alongside all comparison-group reports. Inspect the yearly fractions and the number of accounts and observer-days. Remove the most prolific account and see how many reports survive. That diagnostic uses the first 100 focal records in ID order and is partial whenever `complete_sample` is false. Several accounts can photograph one animal. An empty comparison group leaves its fraction undefined. Recent uploads and IDs can arrive after a scan. The queries and retrieval time in the JSON make revisions checkable.

For a candidate climate or disturbance story, compare like habitat, life stage, access and survey effort. Find an independent local weather, tide, fire or streamflow series with the relevant timing. An unusual week can motivate a test. Climate attribution needs an appropriate long record and independent scientific support. For a failed hypothesis, try a biological mechanism visible in a confirmed record, or use a verified queued lead. Preserve the failed prediction.

In the existing dated explainer log, record the candidate, source, prediction, best rival explanation, result after the observer check, and the next observation that would change it. Rank by whether the evidence resolves a question, the viewer can make a prediction, and a musical gesture can express the mechanism. Retain one rejected lead and why. Every week revisit one past rejection and compare the latest IDs and backfill. Use audience retention and song replays when available to learn which openings and hooks work. Change one search or storytelling choice and check it on the next run.

For the Short, answer one visible question. For the regular video, develop the evidence or the original EPRS song in a separate landscape edit. A short reframed as widescreen gives returning viewers nothing new. Use the source audio checks above and the producer workflow for a song. Archive a particularly good hook for the album with its listening evidence. Keep the regular video and Short receipts separate so a partial delivery resumes at the missing format.
