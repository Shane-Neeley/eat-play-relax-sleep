# JEV conductor lane

EPRS can use TypeSafe Jev as a fast, bounded conductor for a song. Jev is not a
music generator: its documented System One API accepts text or JSON state and
returns typed `Choice`, `Score`, and `Noul` answers. It does not accept audio or
video and it does not return free-form explanations.

That boundary is useful. EPRS describes the current musical state as JSON,
asks three questions in one request, and turns the typed answers into local
BeatScript events:

- `next_move` chooses `anchor`, `pulse`, `noise`, `call`, `lift`, `space`, or
  `rest`;
- `energy_move` scores whether the next moment should retreat, hold, lift, or
  surge;
- `include_call` returns a probability for whether a documented animal source
  should appear as a short musical gesture.

The decision clock is deliberately not an audio-rate feedback loop. The
default is 1 Hz, which is fast enough to make a song feel responsive while
keeping each request inspectable and the arrangement musical. The `--decision-hz`
flag supports 0.25–8 Hz for bounded experiments. Every question is batched in
the same request, following TypeSafe's speculative fan-out pattern.

## Why use JEV mid-roll?

JEV is an option for the moments where deciding the next small move is more
useful than freezing every micro-event before the roll starts. Choose the
`mid-roll` decision mode when:

- the next transition is still ambiguous and a current anchor, pocket, lift, or
  texture can create better contrast than a fixed answer;
- a repeated passage needs controlled variation without losing its identity;
- a local weak moment can be repaired without rewriting the whole score;
- a documented animal/source gesture may earn its place only after the current
  phase and recent events are known; or
- fast sketching has more value than authoring every small event up front.

The shared producer front door exposes this choice instead of treating JEV as a
special one-off command:

```bash
./scripts/eprs produce brief --key 2026-09-19 --decision-mode mid-roll
./scripts/eprs produce start --key 2026-09-19 --owner producer \
  --song songs/a-new-song --concept songs/a-new-song/code/concept.json \
  --decision-mode mid-roll
```

The resulting run records `decision_route.mode`, the reason codes, the tradeoffs,
and the guardrails. A concept can also carry `"decision_mode": "mid-roll"` so
the choice survives a handoff. Omit it, or use `preplanned`, when the hook,
lyric, large-form arc, exact transition, or repeatability should be authored
before rendering.

This is sequential stateful decision-making, not a claim that JEV listens to
the mix. EPRS passes the clock, phase, energy, recent events, and source labels
as JSON; JEV does not receive audio or video. The offline renderer captures the
trace and then produces deterministic BeatScript, so the distinction is about
when the next musical choice is made, not about bypassing the normal listening,
rights, technical, or publication gates. If the provider fails or confidence is
too low, the run records that fact and continues with the bounded local
fallback.

## Run a candidate

Keep the API key outside the checkout. Use `TYPESAFE_API_KEY` or pass an
explicit private key file; EPRS never records the key in a song manifest,
decision trace, log, or BeatScript source.

```bash
./scripts/eprs new "Jev Chooses the Wild Pulse"
./scripts/eprs jev render songs/jev-chooses-the-wild-pulse \
  --key-file /private/path/jev_api_key.txt \
  --animal-sample recordings/raw/bell-miner/original.wav \
  --decision-mode mid-roll \
  --decision-hz 1.0 \
  --bars 24
```

For a no-network control render:

```bash
./scripts/eprs jev render songs/jev-chooses-the-wild-pulse \
  --animal-sample recordings/raw/bell-miner/original.wav \
  --offline
```

The render writes an editable BeatScript source under `code/`, a WAV candidate
under `beats/`, and a JEV trace under `notes/jev/`. If the provider fails, EPRS
records the error and switches the rest of that run to the explicit local
fallback; it never pretends those decisions came from JEV. For this creative
demo, Choice confidence below the local `0.10` floor routes to the bounded
fallback. The lower floor keeps the demo JEV-heavy while preserving a visible
guardrail for genuinely uncertain answers.

## JSON song lane

The richer `jev json-render` lane batches seven typed fields on every request:
`event`, `note`, `tone`, `voice`, `lyric`, `energy`, and `wild`. At 2 Hz, JEV
can select drums, bass, chords, arpeggios, tone color, lyric cells, synthetic
voice roles, and a documented animal gesture while EPRS remains the local
renderer and safety boundary.

```bash
./scripts/eprs jev json-render songs/jev-writes-the-json-garden \
  --key-file /private/path/jev_api_key.txt \
  --decision-mode mid-roll \
  --decision-hz 2.0 \
  --bars 16 \
  --tempo 100 \
  --voice-a-dir audio/voices/voice-a \
  --voice-b-dir audio/voices/voice-b \
  --animal-sample recordings/raw/bell-miner/original.wav
```

The JSON trace stores the raw typed answer and the bounded musical result for
each request. `json-run.json` aggregates input, output, and total token counts
plus an estimated input cost. The current demo uses the operator-supplied
TypeSafe console rate of `$0.042/M input` and records output as free; this is an
estimate, not a billing receipt.

The demo voice banks are original synthetic VoiceDesign/CustomVoice renders.
They are intentionally not presented as a human clone. A properly consented
voice reference can be added later as an explicitly documented replacement.

## When not to use it

For a separately rendered 1→2→4→8→16 Hz demonstration with ongoing state and
probability sampling, see the [rate-ramp experiment](JEV_RATE_RAMP.md).

Keep the score pre-planned when the next choice depends on actually hearing a
mix, when a precise hook or lyric entrance must land identically on every run,
when a live performance cannot tolerate network uncertainty, or when the main
question is the song's large-form architecture. JEV can help explore those
questions, but it should not silently become the release authority.

## Musical and rights boundary

JEV sees measurements and authored labels, not private recordings. The animal
recording must already be documented and rights-cleared for the intended use.
The call is treated as source material and a compositional gesture, never as a
translation of animal meaning. The resulting WAV is still a candidate: it must
pass the ordinary EPRS listen, mix, master, rights, and publication gates.

## Provider references

- [TypeSafe quick start](https://docs.typesafe.ai/introduction/quickstart)
- [System One](https://docs.typesafe.ai/concepts/system-one)
- [State](https://docs.typesafe.ai/concepts/state)
- [Primitives](https://docs.typesafe.ai/primitives)
- [API reference](https://docs.typesafe.ai/api)
- [Speculative fan-out](https://docs.typesafe.ai/patterns/fan-out)
- [Confidence-gated routing](https://docs.typesafe.ai/patterns/confidence-routing)
