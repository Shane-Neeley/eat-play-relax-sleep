# EPRS documentation

This is the long-form map for [Eat Play Relax Sleep](../README.md). The root
README is intentionally short: it explains the project and sends each reader
to one useful next place.

## Start here

- [Science explainers](EXPLAINERS.md) — check a source-linked plan and render a vertical film with optional spoken narration.
- [Learning videos](LEARNING_VIDEOS.md) — animate a failed attempt, a fix and a replay in 3D, with timed captions and an original score.
- [Animation stack](ANIMATION_STACK.md) — choose a shot tool, export an editable storyboard, and verify the result.

- [Local audio search by description](LOCAL_AUDIO_SEARCH.md) — DigUp candidate retrieval, actual tests and misses; not listening or release approval.

- [Real animal audio in releases](ANIMAL_AUDIO_RELEASE.md) — standing source requirement and proof that the recording is present in the master.

- [Structure studies](STRUCTURE_STUDIES.md) — preserve a gesture, vary a dimension, and compare the rendered result for a sonic goal.

- [Structural interpretations of animal sounds](research/structural-interpretation-20260907.md) — BSF paper trail, audio evidence, and a proposed offline study.

- [Progressive sound library](LIBRARY.md) — local SQLite, immutable sounds,
  tags, song/goal references, and a needs list that grows with production.
- [Daily and on-demand producer](PRODUCER.md) — varied music, shared run ownership,
  actual engine renders, vocal checks and honestly attributed release review.
- [Album development inventory](ALBUM_LIBRARY.md) — a growing song pool,
  deduplicated field sources, integrity checks and separate editorial decisions.
- [Complete-word singing](SINGING.md) — consented voice references, validated
  SoulX scores, preserved phrase endings and intelligibility checks.
- [Getting started](GETTING_STARTED.md) — install the project, open Beat Lab,
  make the first song workspace, and understand the next safe action.
- [Ask an agent for a tune](AGENTIC_TUNE.md) — a copyable OpenClaw-style
  orchestration prompt plus the bounded EPRS commands it can call.
- [See the tools](TOOLS.md) — screenshots, roles, and handoff boundaries for
  BeatScript, Sonic Pi, Audacity, Shotcut, Remotion, and FFmpeg.

## Agent and orchestration layer

Read these when the work is being planned, delegated, or resumed by an agent:

- [Production requests](PRODUCTION_REQUESTS.md) — capture prompts, files,
  references, rights notes, and input routes.
- [Production plans](PRODUCTION_PLANS.md) — freeze a dependency-aware roadmap
  without silently executing it.
- [Bounded agent context](AGENT_CONTEXT.md) — prepare a verified handoff for a
  person, agent, or automation.
- [Agent work queue](AGENT_WORK.md) — claim, finish, release, and promote
  request-bound work.
- [Isolated agent runners](AGENT_RUNNERS.md) — packet/response execution with
  OS isolation and receipts.

The project-local agent skills live in
[`.agents/skills/`](../.agents/skills/README.md). Start with
[`produce-music-locally`](../.agents/skills/produce-music-locally/SKILL.md),
then read its [EPRS reference](../.agents/skills/produce-music-locally/references/eprs.md)
or [Sonic Pi reference](../.agents/skills/produce-music-locally/references/sonic-pi.md)
only when that route is relevant.

## Creative lanes

- [The Smallest Experiment](../examples/the-smallest-experiment/README.md) — score and render three narrated science films, their Shorts and a sung signature.

- [BeatScript](BEATSCRIPT.md) — compact, deterministic rhythm sources.
- [JEV conductor lane](JEV.md) — a producer-selectable mid-roll option for
  confidence-gated TypeSafe decisions that become bounded BeatScript events at
  a musical decision rate.
- [Sonic Pi in EPRS](SONIC_PI.md) — live-coded synthesis, sampling, cues, and
  bounded lossless auditions.
- [Recording](RECORDING.md) — human-operated capture and safe intake.
- [Source-aware sketches](SOURCE_SKETCHES.md) — the first reversible
  arrangement around a preserved performance.
- [Rhythm and musical observations](RHYTHM.md) and
  [groove development](GROOVE.md) — evidence before grid decisions.
- [Lyrics](LYRICS.md), [vocals](VOCALS.md), [catchier hooks](CATCHY_VOCALS.md), and [processing](PROCESSING.md) —
  source-bound writing and reversible sound work.
- [iNaturalist media](ANIMAL_SOUND_AI_2026.md) — attributed organism sound and
  photo references with release boundaries.

## Arrangement, picture, and release

- [Mixing](MIXING.md), [mastering](MASTERING.md), and
  [DAW interchange](DAW_INTERCHANGE.md) — editable audio and external-tool
  handoffs.
- [Visuals](VISUALS.md), [picture handoff](PICTURE.md), and
  [Shotcut](SHOTCUT.md) — renderer-neutral picture work.
- [Video delivery](VIDEO.md) and [YouTube assets](YOUTUBE_ASSETS.md) — assemble
  and review a listening video without publishing it.
- [X video and YouTube Shorts](VIDEO_DISTRIBUTION.md) — choose a musical hook,
  cut the portrait version, connect it to the full film and measure the release.
- [Release packages](RELEASES.md) and [publication](PUBLICATION.md) — rights,
  credits, checksums, offline upload inputs, and append-only receipts.
- [Distribution](DISTRIBUTION.md) — distributor-ready handoffs for streaming
  services; no account or upload authority is hidden here.

## Architecture, policy, and research

- [Architecture](ARCHITECTURE.md) — why intent, evidence, lineage, and review
  stay separate from the creative tool.
- [Toolchain registry](TOOLCHAIN.md) and [adapter profiles](ADAPTERS.md) —
  capability discovery without machine-specific credentials or paths.
- [Technology-gap review](TECHNOLOGY_GAPS_20260829.md) — optional OpenCV and
  SuperCollider pilots, plus explicit holds for heavier candidates.
- [Randomness](RANDOMNESS.md), [experiments](EXPERIMENTS.md), and
  [evidence bindings](EVIDENCE_BINDINGS.md) — replayability without turning
  creative work into a fixed vending machine.
- [Song method manifests](SONG_METHOD_MANIFESTS.md) and the
  [method-space audit](METHOD_AUDIT.md) — compare what a song used, considered,
  rejected, and left unexplored, including prompts, settings, software, and
  loose creative notes.
- [Quality gaps](QUALITY_GAPS.md), [research](RESEARCH.md), and
  [visual methods](VISUAL_METHODS.md) — current evidence and unresolved work.
- [Contributing](../CONTRIBUTING.md) and the root [agent contract](../AGENTS.md)
  — public contribution rules and non-negotiable safety boundaries.

## How to use this map

Start shallow, follow one route, and return to the song's `NOW.md` or
`_LISTEN.*` handoff before opening another branch. A document can explain a
capability; it does not grant permission to browse, process, upload, publish,
or claim a creative decision.
- [Regional wildlife scout and production workbench](WILDLIFE_SCOUT.md)
- [Workbench visual system](../DESIGN.md)
