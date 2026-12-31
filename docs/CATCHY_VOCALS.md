# Catchy Vocals & Using a Consented Baritone Voice Differently

This note records concrete failure modes diagnosed by listening directly to
early `stone-age-beatz-vol-3` candidates alongside the December 2026 science
songs, and defines repeatable vocal-production rules for making future EPRS
tracks genuinely catchy while preserving the speaker's natural voice.

## Why earlier tracks missed catchiness

Direct audio inspection surfaced four technical and songwriting bottlenecks:

1. **Quiet, flat-pitched SVS reference conditioning:** an earlier SoulX prompt
   was derived from a quiet conversational recording while feeding a hardcoded
   constant pitch (`48 48 48 48 48`) instead of measured per-word F0.
2. **Register stretch and sluggish word stretching:** songs such as
   `when-the-flocks-turn` scored words at `0.7–1.9 seconds` per word and pushed
   target notes to `MIDI 57–69` (12–23 semitones above the speaker's natural
   median) with `auto_shift=False`, turning the lead into a slow, warbly
   ballad instead of an upbeat hook.
3. **Robotic vocoded speech (`keep-that-part`, `make-no-mistakes`):** running
   spoken TTS takes through heavy Rubber Band stretching and PyWorld WORLD
   pitch quantization makes consonants stiff and mechanical.
4. **Thin procedural beds and abandoned voice identity:** the December 2026
   science songs (`the-december-dragonflies`, `a-whale-in-my-coffee`) jumped
   ahead in songwriting catchiness by switching to tight `110 BPM` syncopated
   pop hooks (`0.18–0.45 s/word`), but dropped the consented human timbre for a
   stock synthetic voice over bare FM-synth loops.

## Three vocal lanes to rotate on purpose

### Tone & lyrical personality (every track)

- Keep every science song and explainer **funny, concrete, dry-witted, and
  human** — follow the creator's personality and comedic instincts (concrete
  observation + surprising reversal, questioning your own premise, small
  physical details, plain American phrasing, never explaining the joke, and
  placing the joke right where it clarifies the real biology, in the spirit of
  *Sargasso // Eels*). Avoid stiff poetic dirges or robotic textbook recitals.

### Lane 1 — Baritone-Tenor Pop Hook (Upbeat SoulX-Singer)

- Derive a **gain-matched (`-18 dBFS` RMS), high-passed (`80 Hz`), real-F0
  aligned 4–6 s prompt** using `scripts/prepare_soulx_prompt.py` (never
  modifying the immutable raw reference).
- Write hooks at **108–126 BPM** with punchy **0.20–0.45 s** word durations,
  syncopated `<SP>` rests, and a memorable 2–5 word recurring title refrain.
- Keep target melodies inside the speaker's natural chest-voice sweet spot
  (`recommended_vocal_range(median_midi)`, typically **MIDI 47–59 / B2–B3**
  for a low baritone), or explicitly A/B `--auto-shift` on a 12-second hook
  before rendering a full song.
- Audit every score with `eprs.vocal_prompt.audit_score_catchiness()` before
  spending MPS inference time.

### Lane 2 — Deadpan Verse + Sung Chorus Hybrid (Sargasso / Cake / Gorillaz dynamic)

- Lean into the speaker's real conversational warmth and dry comedic timing
  on **verses**: short, punchy, *un-vocoded* Qwen3-TTS or CuteTTS rhythmic
  cadence locked tightly to the pocket (no robotic WORLD pitch stepping!).
- Snap into a **full SoulX-Singer melodic chorus** (and optional stacked
  octave/third harmony or call-and-response second voice) when the biological
  reveal or punchline hits, then drop the band for the verified CC0/CC-BY
  animal call.

### Lane 3 — Full-Band Groove + Pedalboard Vocal Polish

- Pair vocals with richer harmonic motion, chorus lift (sub-bass + wide chord
  voicing + rhythmic percussion counter-groove entering on the chorus), and
  Pedalboard vocal treatment (high-pass, gentle 2.5 kHz presence lift, 3:1
  compression, subtle 80–110 ms slapback delay or short room reverb, and
  automated chorus doubles) instead of dry bare sine/triangle beds.
- Always compare two contrasting 15–20 s hook sketches at matched loudness and
  verify diction with both a blind audio-capable listener and Whisper.
