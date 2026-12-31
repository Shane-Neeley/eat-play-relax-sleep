# Field scout

The field scout looks for iNaturalist records that break a pattern. It is the
discovery step in front of CashForClankers explainers and EPRS science songs.
It finds leads and ranks them. It never decides what is true. Every lead goes
through the verification ladder below before it becomes a claim on screen or in
a lyric.

## Before choosing a daily story

Follow the [daily audience review](YOUTUBE_ANALYTICS.md#daily-audience-review)
before selecting the Short or recommending leads. Compare recent views and
attention for a strong and a weak release. Check current demand, then weigh a
fresh variation against a random wildcard or today's hunch. Either can win.
Put the evidence, uncertainty and specific test in the dated BRIEF.md before
writing the script. Look back at earlier briefs to see how those tests did.

## How it fits with the other discovery tools

- The matched-window slate (`~/Movies/<date>-Local-Nature/RANKED.md`) compares
  this week with the same week in the last five years inside the Portland box
  and pairs each lead with a film and song idea.
- [WILDLIFE_SCOUT.md](WILDLIFE_SCOUT.md) ranks one recent page of observations
  and finds rights-labelled audio and images.
- [The ecological radar](WILDLIFE_INSIGHTS.md) checks
  baselines, phenology histograms, local-versus-global vagrant ratios and
  rotating global sentinel regions.
- This scout is the JavaScript one. It runs in Node or straight from a browser
  page, which is how Claude's scheduled runs reach iNaturalist, and it adds
  checks the others do not make: off-season flowering, first research-grade
  record for an area plus a worldwide poleward-record test, dead-animal spikes
  measured against the same dates in earlier years with a location cluster,
  observer write-ups about leucistic, gynandromorph, hybrid or vagrant animals,
  worldwide first-ever or long-gap records, and a watch list of warm-water
  species turning up north of Point Conception.

All of them feed one queue, `.eprs-local/scout/QUEUE.md`, so the same animal is
not made twice. Pass taxa that are already planned with `--exclude`.

## Run it

Node 18+ on the Mac, from this checkout:

```sh
node scripts/inat-scout.mjs --profiles pnw,oregon,world,calcurrent \
  --out .eprs-local/scout/$(date +%F) --ledger .eprs-local/scout/ledger.jsonl
```

Options: `--detectors surge,die_off`, `--until YYYY-MM-DD`, `--days 8`,
`--creepDays 90`, `--creepYears 10`,
`--budget 450`, `--exclude <taxon ids already planned>`. A full run uses about
300 requests and takes six to eight minutes at iNaturalist's one-request-per-second
pace. It writes `leads.json` and `LEADS.md` and appends reported lead keys to
the ledger so tomorrow's run skips repeats for 21 days.

In a browser (how Claude's scheduled runs reach iNaturalist): open any
`https://api.inaturalist.org/v1/...` page, evaluate the file, then call
`InatScout.start({...})`, poll `InatScout.status()`, and read
`InatScout.result()` or `InatScout.markdown()`. The browser copy is cached in
that origin's localStorage under `inatScout:<version>`. Bump `VERSION` in the
script whenever it changes so cached copies refresh.

## Profiles

| Profile | Area | Detectors |
|---|---|---|
| `pnw` | Portland metro box (44.75 to 45.95 N, 123.40 to 121.65 W) | surge, off_season, off_season_flowering, first_for_area |
| `oregon` | Oregon (place 10), including the coast and high desert | all seven |
| `world` | Worldwide, plus one rotating local search after the regular profiles | die_off, oddity, rare_record worldwide |
| `hotspot-1` through `hotspot-49` | One local sample from [Liu et al., Figure 4](https://doi.org/10.1126/sciadv.aeg8389) | surge, off_season_flowering |
| `calcurrent` | Two bands north of Point Conception: 34.5 to 42 N and 42 to 62 N | latitude_creep, with a watch list of 32 warm-water species and six common residents as the effort basket |

Add a profile in `PROFILES` for a trip, a new home base or a region in the news.

The built-in `world` profile adds the [radar's daily sample](WILDLIFE_INSIGHTS.md#where-to-look)
even when a saved config lists the four original profiles. The sample runs
last under the same request cap, reserving requests for sound and photo checks.
Only the selected detectors run. Local-only scans stay local. To fix the area,
include a numbered profile such as `--profiles pnw,oregon,world,hotspot-26`.
To skip automatic sampling use `--no-hotspot` or `rotateHotspot: false`.
Use the same `--until` and radar `--date` to replay a day across time zones.

## Detectors

| Detector | Question | Main blind spot |
|---|---|---|
| `surge` | Is a species reported far more than in the same days of the last five years, after allowing for overall growth in reporting? | Bioblitzes, low tides, one keen photographer |
| `off_season` | Is an insect, spider, amphibian, reptile or mollusc showing up in a month that holds 2% or less of its regional records, or none before this year? | Life stage. Larvae and overwintering adults can be normal |
| `off_season_flowering` | Is a plant annotated as flowering in a month with few or no earlier flowering records here? | Annotations cover a minority of records. Garden escapes |
| `first_for_area` | Is this the first research-grade record for the area, and is it farther north than any earlier research-grade record worldwide? | iNaturalist is not a range map. Museum and eBird history |
| `die_off` | Are dead-annotated records of a species several times the usual share for these dates? | Several reports of one carcass, survey projects, molts annotated as dead |
| `oddity` | Does an observer describe a leucistic, melanistic, gynandromorph, hybrid, vagrant or first-record animal? | It is the observer's claim, not a community finding |
| `rare_record` | Is a popular recent record of a species with almost no iNaturalist history the first ever, or the first in eight or more years? | Rarely photographed is not the same as rare |
| `latitude_creep` | Did a watch species set a 90-day reporting high in this fixed band compared with the same dates over ten years, even after scaling by resident reports? | One animal may generate many records. Intertidal reporting can miss changes in dive effort. A peak alone cannot establish a range shift |

The coastal detector requires resident reports this season and at least one earlier year with a positive resident count at least 10% as large. It compares raw counts with all prior years and ratios with comparable years only. The observer and latitude summaries cover the 50 most recent reports at most.

A zero historical count has no fold change. For a mortality lead, check how many individual animals an independent source confirms. The scout omits hidden locations from maps, clusters and poleward tests. If iNaturalist returns HTTP 429, the run saves its completed detectors and stops querying the API.

The scout also checks the top animal leads for CC0 or CC BY sound recordings on
iNaturalist, because every EPRS animal song needs real, credited animal audio.
It checks the top leads for CC0 or CC BY photos too, and says whether the
example observation's own photo can be reused. Shane wants the real organism on
screen, so real credited photos of the actual organism carry every Short and
video, and every film gets a song or music. Silent animation-only cuts were
rated bad. Photos under CC BY-NC, CC BY-ND or all rights reserved need the
observer's written permission first (see the inaturalist-api skill's rights
notes).

Scores weigh the detector's strength, research grade, a common name, a group
people tend to care about, and the search area. With equal evidence, Portland
gets ×1.30, Oregon ×1.15, the California Current watch ×1.10, a hotspot
sample ×1.05 and worldwide ×1.00. Each lead gets one area weight from its
query. Geography never changes a detection threshold or establishes rarity.

## Verification ladder

Do these in order and stop at the first failure.

1. Open the observation. Confirm the ID, the date it was seen (not uploaded),
   wild status and life stage.
2. Recompute the central number from the linked query.
3. Look for the boring explanation: effort, an event, one observer, a project,
   a garden, a molt, a misread annotation.
4. Find an independent source: a state agency, a records committee, eBird,
   a museum, GBIF, a paper, or a news report quoting a scientist.
5. Write the one-sentence finding and the observation that could prove it wrong.
6. Check rights for every photo and sound you plan to show or sample.

For a press-related lead, count field observation dates and iNaturalist upload
dates separately against the publication date of the independent report.
State explicitly whether the cutoff includes the publication day. Use the
sample's `observed_on` and `created_on` fields. Older scout examples can lack
the upload date. Check the original record before counting it in that series.

A lead that fails stays in the ledger as `rejected` with the reason. That
history is how the scout gets better.

## From lead to Short, video and song

Use the Sargasso pattern from SOUL.md. Start with the mystery, give the viewer a
clue they can check, let each discovery change the question, and end with a
better question they can take outside. A strong lead can become:

- a Short (`eprs explainer`, 1080 by 1920) that asks the viewer to predict,
- a regular video built around an EPRS science song that explains the finding
  with real, credited animal audio, and
- a field test the audience can repeat and report back on iNaturalist.

Titles, narration, captions and lyrics follow Shane's voice (`~/VOICE.md` and the
voice skill): plain words, contractions, no em dashes, and humor that is dry,
folksy or delighted and helps explain the evidence. The joke can be big. The
facts underneath it stay exact.

## Keep scheduled work silent

Shane may be on a work call while this runs. Nothing plays through the Mac's
speakers, before or after an upload, and system volume stays where it is.

- If a task says to confirm public playback, confirm that the video is public
  and processed. Use the YouTube Data API, anonymous `oEmbed` or the text in
  Studio's Content list. Don't play it.
- Don't open a public Shorts or watch page, or a local film, in a live Chrome
  profile. Those pages can start with sound before anything can mute them. Don't
  press Play on Studio's preview.
- When only the rendered page will answer the question, such as a Related video
  link, use a separate headless Chromium with `--mute-audio`. If that isn't
  available, skip the check and say so in the receipt.
- Review films with an FFmpeg decode and a contact sheet, and sound with a
  file-based listening tool. Never use `open`, QuickTime, `afplay` or `ffplay`.

## Ledger and dogfooding

`.eprs-local/scout/ledger.jsonl` holds one line per reported lead with its
status: `new`, `verified`, `rejected` (with reason), `claimed` (with the story
folder), `published` (with the video ID). The weekly method review reads it and
tunes thresholds, terms and weights based on which detectors produced
publishable stories and which kept producing noise. Record each change and the
reason in `.eprs-local/scout/METHOD_LOG.md` and bump the script version.
