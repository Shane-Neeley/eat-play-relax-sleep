# Agentic music production

EPRS coordinates a producer working across musical tools. The agent makes
creative decisions; software renders them; evidence describes what happened.
Daily and on-demand work use the same front door. Once a build passes its
rights, privacy, metadata and technical checks, publication is the default;
non-hard creative uncertainty is disclosed in the release warnings.

Read [SOUL and musical memory](SOUL_AND_MEMORY.md) before authoring. Every
generation carries SOUL as headspace and uses relevant song lessons; keep the
current request authoritative and record what the comparison actually taught.

For an example of writing a lyric around a change the listener can hear, listen to the early pencil taps, the missing beat and the two-bar solo in [the “Keep That Part” production notes](../examples/keep-that-part/PRODUCTION.md).

## Start or resume

```sh
./scripts/eprs produce status --summary
./scripts/eprs produce brief --key 2026-09-05 --format short
./scripts/eprs new "A New Song"
./scripts/eprs produce start --key 2026-09-05 --owner my-producer \
  --song songs/a-new-song --concept songs/a-new-song/code/concept.json
```

For an authorized singer with a [local roster](VOICE_REFERENCE.md#cast-one-singer),
add `--voice-role lead` or `--voice-role reply` to a brief. Pin the requested
reference, register, treatment or tone. Compare the same phrase in two
arrangements, record the selected option under `vocals.cast` in the concept,
and keep secondary parts and any final substitutions in the vocal review.
The brief only reads enrolled prompts when a voice option is supplied.

When the next small musical move is better decided from the immediately
preceding state than authored in advance, ask the brief for the mid-roll lane:

```sh
./scripts/eprs produce brief --key 2026-09-19 --decision-mode mid-roll
./scripts/eprs produce start --key 2026-09-19 --owner my-producer \
  --song songs/a-new-song --concept songs/a-new-song/code/concept.json \
  --decision-mode mid-roll
```

This routes bounded local choices to the [JEV conductor lane](JEV.md). It is
especially useful for an uncertain transition, controlled variation in a
repeated passage, a small repair to a weak moment, a source gesture that may
earn its place only after the current state is known, or a fast sketch where
pre-authoring every micro-event would slow down learning. The run records the
mode, reason codes, tradeoffs, and fallback guardrails. JEV receives encoded
text state—not audio—so it does not choose the form, rights, final render, or
publication decision. Use the default `preplanned` mode when a hook, lyric,
large-form arc, exact entrance, repeatability, or audio-dependent decision
must be fixed before rendering.

New concepts also require `animal_audio: {"required": false}` for songs with
no animal subject, or `animal_audio: {"required": true, "sources": []}` while
planning an animal song. Every animal song needs real recorded animal audio;
fill its source evidence before packaging. See [the animal-source release
contract](ANIMAL_AUDIO_RELEASE.md). Compare multiple candidate recordings and
review the actual call before arrangement; metadata is not audible presence.
Use [phrase craft](PHRASE_CRAFT.md) to design a landing rather than fill bars.
Do not spend the animal source as a single cameo. Place several recognizable
animal moments in different parts of the form, and when the source supports it,
let chopped/gated/looped animal derivatives become part of the groove.

The concept is an object with six nonempty authored fields: `engine`,
`composition`, `groove`, `sound_world`, `form`, and `visual`. Describe actual
methods, not promotional genre labels. It may also carry
`"decision_mode": "preplanned"` or `"mid-roll"`; the CLI flag overrides that
field for a start command. `config/producer.json` contains an open menu of
starting lanes and quality questions. It is not a fixed song generator.

`status --summary` lists claims without private tokens or bulky evidence.
Full `status` stays available locally. Run `brief` before deciding on a new
concept. Choose `--format short` for a portrait reveal, `long` for a full
video, `album` for a motif that works without picture, or `song` for an open
arrangement. A repair can keep its existing choices.

`brief` draws up to three techniques with distinct rhythm starters, forms and
picture treatments where available. It checks installed tools without starting
them. It gives less weight to methods and tempi mentioned in the last twelve
completed concepts, including prose such as “SuperCollider offline NRT.”
These are hints from declarations. Confirm the actual engine, sources,
consent and playback route before rendering. Keep agent work silent with
offline renders and file-based listening review. Leave live performance to
an explicitly requested session.

Each candidate also carries `sketch.music`. Read the melody, phrasing,
harmony, bass and ensemble ideas together. Each comes from a separate draw
without replacement across the three sketches. Keep what fits the song.
An ensemble is a writing suggestion, never proof of an installed instrument.
Draw once for starting points. Once a hook works, let it repeat.

For a new song, start with the strongest 15–25 seconds. Write two hooks you
can distinguish on one unaccompanied voice or instrument. Change where
the line enters, the breath falls and the last note lands. Try a one-word
answer after a run-on line. Let an actual sound finish a joke. Give the
bass a figure somebody could sing back and leave a hole to hear it alone.
Play the groove with the vocal muted, then listen with the bass muted.
If the difference is only weight, give the bass something to say.

Try one band take using cleared performances or multisampled instruments.
For example, use an installed GarageBand or Logic instrument for finger bass,
a strummed guitar with mutes and a kit with ghost notes. Vary velocity,
articulation and the timing of specific players against a steady pulse.
Try a dry recording against an offline SuperCollider amp or small room.
Keep [common-start stems](DAW_INTERCHANGE.md) and document the actual
renderer. Change players and musical roles next time. Keep electronic and
other directions open when they serve the brief.

Save the returned `exploration.seed` and chosen sketch with the concept.
Record the IDs that actually survive in the optional `music_choices` object
in the concept. If the arrangement changes, supply the final selection in
`code/concept-final.json` before packaging. For example,

```json
{"music_choices": {"melody": "late-leap", "phrasing": "barline", "bass": "walk-in"}}
```

Only completed runs count. For axes without a selection, the producer looks
for IDs or aliases in `composition` (melody, phrasing, harmony), `groove`
(phrasing, bass, ensemble) and `sound_world` (bass, ensemble). Each mention reduces the odds of a
repeat without banning it. Leave the six authored descriptions substantive.

If you use a rhythm starter, include its pattern ID and actual tempo in
`groove`, for example “boom-bap at 92 BPM with brushed snare.” Record the
groove you actually performed when you take a different direction.
Use the [silent comparison guide](RENDER_COMPARISON.md) to find a recent
render worth comparing with the new sketch. For sung parts, check the
[reference against the score](VOICE_REFERENCE.md) before inference.
Use `--seed 42` to replay a draw with the same policy, history, tools and
format. Omit the seed for a fresh draw. Keep the user's constraints fixed
and adapt the open parts. For example, with a fixed vocal and lyric, try
two different answers underneath them. Take the pattern and tempo to
`eprs patterns write`. For a shader, use the suggested world, motif and seed
in a visual score, then render with `--renderer vgpu` and its suggested
orientation. See [visuals](VISUALS.md) for free exploration.

Check tool availability and choose on musical merit. Historical song
manifests remain important: absent new-run history is unknown, not proof a
method is unused. Favorites are discovered from real album folders, including
nested handoffs that stale album indexes miss. They may illustrate one useful
quality; they are not a style target, reward function, or mandatory comparison.
Explore unfamiliar music as well as developing established strengths.

An atomic filesystem lock serializes state changes on this Mac/Linux workflow.
Only one active production claim exists across schedulers and manual runs.
Duplicate run keys are refused even after completion. The returned owner token
is needed to advance or hold a run. A failed or abandoned run stays visible;
another agent must explicitly hold it with a reason before starting a new run.
There is no silent expiry and no implicit second upload on retry.

## Make the music

For a science song, try a [musical field test](LEARNING_VIDEOS.md#music-and-field-films).
Give the first chorus a question and the last one an answer the viewer can
check. Clear space for the real animal call before the band imitates its rhythm.
Keep a strong song intact when the explanation belongs in a companion Short.

Default to a familiar pocket. `eprs patterns list` and `eprs patterns write`
provide editable conventional drum/bass starters; see
[conventional rhythms](CONVENTIONAL_RHYTHMS.md). Keep the anchor stable while
developing the song, and treat repetition warnings as review prompts.

Search `eprs library search` for reusable material before acquiring more. Record
missing sounds with `eprs library need`; add new recordings with provenance and
song/goal links. After intake, `eprs library scan --workspace songs/SLUG` adds
new frozen references incrementally. iNaturalist intake can do this immediately
with `--library-root .`. See [the progressive library](LIBRARY.md). Existing
source review and clearance still apply; catalog membership is not approval.

1. Form an audience promise and a musical premise. Render two distinct short
   sketches, usually 15–30 seconds, before paying for a complete arrangement.
   Compare the actual artifacts; preserve the alternative and explain the choice.
   When continuity or variation is the goal, use a [structure study](STRUCTURE_STUDIES.md):
   name the phrase/texture to preserve, the dimension to vary, and the audible
   purpose. Keep the baseline and changed render; distinguish score facts from
   measured features and model observations.
2. Arrange the winner into a deliberate emotional arc. Default to accessible
   4/4; find diversity in genre, groove, harmony, instrumentation and form rather
   than unusual time signatures. Use the current public daily quote/thought and
   a new iNaturalist animal as daily seeds, then change the actual music. No
   universal four-section, UI panel, shader, or early-drop rule applies.
3. Use the actual tool selected. A Sonic Pi companion file beside a BeatScript
   render is not a Sonic Pi performance. Keep native sources, stems and receipts.
4. Revise the weak section. Check actual audio for clipping, bad joins, unwanted
   silence, masking and mono cancellation. Keep source material immutable.
5. Compose picture to the arrangement. Retain native projects, images, prompts,
   licenses and frame evidence. A different palette cannot substitute for a
   different musical method.

Untreated robotic TTS is not an acceptable vocal deliverable unless explicitly
requested. Write a melody and rhythm, produce singing or deliberately shape
pitch, retain raw/tuned audio and processing evidence, and review the result in
the mix. Autotune is a process, not proof of convincing vocal delivery. Rewrite,
regenerate or omit a failed voice. Instrumentals remain a full creative lane.

SuperCollider now has a bounded native offline route:

```sh
uv run python scripts/render_supercollider.py \
  songs/a-new-song/code/score.scd songs/a-new-song/audio/render-v1.wav
```

The trusted `.scd` script receives the new WAV path as `thisProcess.argv[0]`.
It should call `Score.recordNRT` and exit from its completion callback. The
wrapper refuses existing outputs, enforces a deadline, terminates the process
group, probes the WAV and records input/output checksums. It is execution of
trusted native code, not a sandbox. Sonic Pi, BeatScript, recorded performance,
DAW returns, sample instruments and optional model lanes remain available.

## Advance with evidence

```sh
./scripts/eprs produce advance --key 2026-09-05 --token TOKEN \
  --stage arrange --note "Two sketches rendered; the sparse response leaves room for the refrain." \
  --artifact audio/sketch-a.wav --artifact audio/sketch-b.wav
```

Stages are `sketch → arrange → mix → picture → package → complete`; `hold` is
available from any active stage. Each transition freezes nonempty song-relative
artifacts and verifies all prior evidence has not changed. A prior hold is
recoverable when the build is now complete; `produce package` can finish and
finalize it. This is coordination and audit, not proof of creative quality or
authorization. Publication still needs its platform receipt, including verified
visibility and media identity.

Review records must say who or what reviewed which bytes and by which method.
Score analysis, full decoding, measurements, frame sampling, model listening
and human listening are different evidence. Never claim human listening from a
render log or fill an old human-approval field with an agent's technical check.
Honor the current user's authorization for autonomous review/publication; when
their request authorizes an agent-reviewed test, preserve that distinction in
the release notes. Existing human-reviewed EPRS release contracts remain valid.

`produce package --key KEY --token TOKEN --review notes/review.json` supports
an explicitly attributed `eprs.producer-review/v1` record after the package
stage. It requires reviewer/type/method, a keep decision and specific note,
rights and limitations, and checksummed `master` and `video` records. It verifies
prior stage evidence, full decode, 24-bit PCM master, soundtrack presence,
duration agreement and low-band audio correlation against the master. It freezes
a new `eprs.producer-package/v1` under FINAL without inventing old human approvals.
This command never uploads, authorizes publication, or guarantees musical taste.

If packaging stops after installing the files, rerun the same command. EPRS
rechecks the review, media and package, then records completion only on an
exact match. An existing package is never overwritten. Use a new key for a
revision. Replace or reassess a rejected animal source or a passage marked
inaudible. Missing legacy listening evidence remains a warning.

Declare vocals in the concept as `vocals.mode`: `instrumental`,
`human-performance`, `synthetic-singing`, `processed-synthetic`, or
`spoken-requested`. All vocal modes require a song-relative `vocals.review`
record naming reviewer/method/delivery_note/keep decision and checksummed vocal
and complete-mix context. Processed synthetic speech additionally requires
`vocals.processing` pointing at an actual `eprs.autotune-render/v1` sidecar with
verified raw/output bytes; the review must cover the processed output. Requested
speech requires a preserved `vocals.request_evidence` file. Declarations and
assessments must be truthful; this gate catches missing evidence, not every
possible perceptual defect in a voice.

## Schedulers and learning

Keep scheduler prompts short. Include the repository location, run key and
owner, this workflow, delivery preferences and current publication authority.
Stagger scheduled productions. Give each release slot a distinct date and
slot key, workspace and receipts. All producers, including on-demand runs,
must claim through `produce start` and share the same lock.

On resume, check the slot's existing claim, the shared slate, both release
receipts and the channel's pending and public uploads. Finish only the
missing cut. A completed pair in another slot stays separate. At daily
close, count distinct verified public video IDs and check for repeated
exports within and across formats. Reconcile uncertain sends before retrying.

Separate production from weekly research and channel analysis. Daily work need
not discover a new paper, install a new model or modify the codebase. Record
non-hard uncertainty as release warnings and continue to package and publish.
Do not hold a completed build because a human/audio-model audition was
unavailable. Stop only for a concrete rights, privacy, authentication,
platform, policy, missing-file or decode failure, and preserve the exact
failure for the next run.

Before closing a YouTube song release, check for a matching Short in the
song folder and among the channel’s uploads, including private drafts.
When both cuts are authorized for public release, publish them together.
Reuse a matching upload after checking the cut and its credits. Track any
standalone science Short separately. [Link the Short to the full song](VIDEO_DISTRIBUTION.md#give-the-short-a-destination)
and verify that both IDs are public and processed, from the API or Studio.
Leave the public pages closed. They can start playing out loud. Save both URLs in the song’s release
record, or flag the missing cut and the specific blocker.

For releases, preregister one audience hypothesis and a comparable baseline.
Review at 48 hours and seven days using watch duration, retention, traffic
context and subscriber conversion. Small samples stay inconclusive. Do not
confuse views, engaged views, impressions or click-through rate, or treat a
format change as a controlled title test. Let evidence inform experiments
without dictating every creative choice.

When a run includes review for native X video, cut from a finished release.
Use the [video distribution playbook](VIDEO_DISTRIBUTION.md) to put the clue
and its source on screen and compare the result with earlier posts on that
account. Take the next available reading in the existing review window and
record the post's actual age. The operator's account-specific instructions
govern which reviewed clips may go out.

## Regional discovery and workbench briefs

Before daily seed selection, use `docs/WILDLIFE_SCOUT.md` to refresh a bounded
regional shortlist and a sound-specific query when useful. Use the current
request's region, or the operator's saved region. Retain uncertainty, avoid
recently selected taxa, and do not force rare species to have usable audio.
For a chosen taxon, run `eprs inaturalist candidates TAXON_ID --song SONG --out notes/auditions --seed SEED`
using the brief seed to shuffle eligible recordings on that page. Use
`--page 2` with a fresh output path to compare another page.
With `inat-agent` on PATH, the report keeps its dated query, the displayed identification grade,
and the individual recording credits. EPRS rechecks rights when it freezes each source. Listen
to a named preview before selecting the call. See the [media workflow](../.agents/skills/inaturalist-api/SKILL.md).
Read exported `eprs.workbench-brief/v1` files as authored production requests;
map their tunable musical, voice, album and picture directions into the concept.
For albums, declare the shared motif and each track's different groove,
instrumentation and form before rendering individual songs.

## Musical review for new runs

Method comparisons are advisory. Reusing a great groove or refining a familiar
engine is legitimate; string differences are not musical novelty. Lanes are an
open menu, and any available tool may serve the idea. If a desired capability
is missing, inspect `config/toolchain.json`, `eprs doctor`, adapter profiles and
`docs/OPTIONAL_MUSIC_LANES.md`; describe the actual limitation and choose a
musically credible alternative. Do not silently substitute a weaker imitation.

New claims carry `review_contract: eprs.musical-review/v1`. Packaging requires
`musical_review` inside the producer review, with that `schema` and authored
strings `intent`, `identity`, `development`, `source_role`, `delivery`,
`weakest_moment`, `revision_result`, and `assessment_basis`. These are decisions
about this song, not mandatory harmony, instruments, length, or section counts.
Include `candidates` with at least two distinct rendered audio records and
`revision: {before: AUDIO, after: AUDIO}`; each AUDIO contains song-relative
`path`, `sha256`, and a specific `note`. The revision's `after` must bind the
final reviewed master. Use `release_warnings` for unresolved identity,
audition, or other non-hard uncertainty; warnings are preserved in the package
and do not block packaging. The legacy `unresolved_release_blockers` field is
read as warnings for older reviews. Earlier runs/packages retain their contract.

Explain why the selected sketch serves the premise, where its musical identity
returns or changes, and what the final revision improved. Animal audio can be a
lead, environment, percussion, duet partner, continuous rhythmic layer or
narrative event; identify its actual role, verified raw window, and recurring
placements. A list of taxa alone is not integration.
For lyrics, follow a character, place, desire or turn in the story; scientific
facts can enrich the scene without turning it into an inventory. Singing and
cloning are available lanes when rights and consent are established.

State whether evidence comes from human listening, an audio-capable model,
score analysis, ASR, or signal checks. ASR tests intelligibility, not phrasing,
voice likeness or enjoyment. If no perceptual reviewer is available, say so;
never write imagined listening observations. Put that limitation in
`release_warnings` and disclose it where relevant; it is not a release blocker
by itself. The contract checks evidence continuity and a real revision; it
cannot guarantee that every future song is good. Keep publication casual,
truthful and selective.
