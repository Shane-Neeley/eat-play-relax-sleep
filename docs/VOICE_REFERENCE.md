# Bring your own voice to EPRS

Use a spoken take for a spoken part. For a sung hook, record a short phrase
near the notes you want to hear. EPRS can compare the take with your actual
melody locally, before spending time on a clone or a pitch correction pass.

Only analyze or condition on recordings you have permission to use. Permission
to analyze a voice does not imply permission to synthesize or release it.
Keep recordings, transcripts, hashes, prompt scores, model outputs and consent
records private under the ignored `.eprs-local/` directory. See
[voice policy](VOICE_POLICY.md) and [vocal production](VOCALS.md).

## Record one minute

1. Record a dry mono WAV in a quiet room, ideally 48 kHz and 24-bit. Hold the
   mic position steady, leave headroom and skip effects. Use headphones for
   any guide melody. Leave two seconds of room tone at each end.
2. Speak a short line naturally. Then sing the same words first in an easy
   low register, then in the middle, then a little higher if comfortable.
   Change the key if needed. Make two 4–6 second takes at each level.
3. Give one vowel room to ring, finish the last consonant and leave space
   between takes. Preserve the original. Record the exact words and the
   intended use alongside it.

## Check the melody without playing audio

Use the [voice-processing environment](VOCALS.md#render-an-existing-voice)
with NumPy, SoundFile and PyWorld. From the repository root, compare the
recording with either a SoulX target score or a list of MIDI notes.

```sh
PYTHONPATH=src .eprs-local/voice-processing/bin/python -m eprs.voice_reference \
  .eprs-local/private-voice/take.wav --consent --score .eprs-local/private-voice/hook.json

PYTHONPATH=src .eprs-local/voice-processing/bin/python -m eprs.voice_reference \
  .eprs-local/private-voice/take.wav --consent --target-midi 50 52 55 57 59
```

The command accepts 0.25–300 seconds of solo voice at 16–96 kHz. It reads
mono or stereo, analyzes the channel with greater average power and writes
JSON to standard output. There is no playback, network call or model
download. For a video, make a local working copy of the first audio stream.
Preserve the original sample rate and avoid overwriting prior takes.

```sh
ffmpeg -nostdin -n -i .eprs-local/private-voice/take.mov -map 0:a:0 -vn \
  -map_metadata -1 -c:a pcm_f32le .eprs-local/private-voice/take.wav
```

Read `pitch_hz.p10`, `p50` and `p90` as the lower decile, median and upper
decile of the detected voiced frames. For each target, `longest_run_ms`
and `run_start_ms` locate the longest continuous stretch within one semitone.
A silence breaks the run. Neighboring target windows can overlap. A single
10 ms hit could be a passing syllable or an octave error. For a held note,
look for a vowel that lasts about as long as the planned note.

Speech pitch cannot determine someone's comfortable singing range. A missing
note means only that the estimator found no matching frame in this take.
It cannot judge identity, room noise, diction or musicality. Check the
source and the final mix with an authorized listener.

## Compare the performance

For a singing trial, pick one phrase with clear word boundaries. The
[prompt preparation script](../scripts/prepare_soulx_prompt.py) needs the
voice-processing dependencies plus SciPy and either CMUdict or a private
phoneme map. Give it a JSON array of `word`, `start` and `end` values with
non-overlapping times in seconds from the start of your source WAV.

```sh
uv pip install --python .eprs-local/voice-processing/bin/python scipy cmudict
.eprs-local/voice-processing/bin/python scripts/prepare_soulx_prompt.py --consent \
  --source .eprs-local/private-voice/take.wav \
  --words-json .eprs-local/private-voice/words.json \
  --out-dir .eprs-local/private-voice/prompt-a
```

Inspect the manifest for estimated words and warnings. The script rejects
unpitched prompts and preserves the original recording. Use the aligned
`prompt.wav` and `prompt.json` together with the
[SoulX runner](../scripts/render_soulx.py) only under explicit cloning consent.

Compare two references on the same short hook. Hold the score, seed, model,
key, tuning and backing constant, then match listening levels. Compare
the raw lead and tuned lead in context. Listen for the words, vowel motion,
final consonants and the joke's timing. Keep the original sung take as a
candidate too. A transcript check can flag a word worth revisiting. It cannot
decide which performance belongs on the record.

## Cast one singer

Keep separate aligned prompts for the **same consenting performer**. The
recording guide above covers preparation. Check pitch labels against held
notes, especially isolated octave jumps. Exclude private conversation, other
speakers, personal details and unrelated audio before preparation. Listen to
each candidate in the actual language, key and range. Disable any that fail.

Create a private `.eprs-local/voice-cast.json` after obtaining authorization.
The example median ranges overlap on purpose. Replace them with tested MIDI
ranges and the example folders with your own. Enable only reviewed entries
and set the consent flag only with permission. Keep the whole directory out
of Git. Use neutral aliases because they can appear in local briefs.

```json
{
  "schema": "eprs.voice-cast/v1",
  "single_performer_consent": false,
  "registers": {"low": [43, 52], "mid": [50, 56], "high": [55, 62]},
  "references": {
    "classic": {"folder": "private-voice/prompt-a", "enabled": false,
      "registers": ["low", "mid"], "preferred": ["lead", "character"], "tone": "raw"},
    "bright": {"folder": "private-voice/prompt-b", "enabled": false,
      "registers": ["mid", "high"], "preferred": ["reply", "double"], "tone": "smooth"}
  }
}
```

Each folder needs the prepared `prompt.wav`, `prompt.json` and
`prompt-manifest.json`. EPRS checks the enrollment, prompt consent, file
hashes and score structure. The agent still needs to check who sang and what
use they allowed. The roster cannot confer consent or publication authority.

```sh
./scripts/eprs produce brief --key refrain --voice-role reply --seed 42
./scripts/eprs produce brief --key gate --format short --seed 0 \
  --voice-role character --voice-reference classic --voice-register mid \
  --voice-treatment hard-step --voice-tone radio --voice-score hook.json
```

Omit the seed to explore. Each voice flag pins that choice. An omitted role
defaults to lead. Roles are lead, reply, double, character and duet. Compare
up to three suggestions under `exploration.voice.options`. Role preferences
and the last twelve completed concepts weight choices, with different
references presented first. A seed reproduces a brief with the same inputs,
roster, history and code. Save the selected option under `concept.vocals.cast`.
Keep the score, reference fingerprints and actual render settings privately.

Register filters the median of the scored notes, including slurs and
excluding rests. Check the extreme notes separately. Nothing transposes the
score. An unavailable pinned reference or incompatible register stops the
brief. Automatic casting skips unavailable entries and prompts with an isolated
octave jump. An explicit pin retains that pitch warning for review. A brief without
voice flags leaves local prompts alone.

In the [SoulX renderer](SOULX_SINGER.md), `--voice-id classic --consent`
replaces the reference pair. Pass the runtime, model, config, score and a
fresh output directory as usual. Audition the result before treating it.
Use the voice-processing environment with NumPy, SciPy and SoundFile.

```sh
PYTHONPATH=src .eprs-local/voice-processing/bin/python -m eprs.cli autotune \
  lead.wav --score hook.json --key C --scale major --preset hard-step \
  --intent 'The pilot sings the destination board' --out step.wav
PYTHONPATH=src .eprs-local/voice-processing/bin/python -m eprs.cli vocal-tone \
  step.wav --tone smooth --out smooth.wav
```

Use the **performed** score timing and key. Correct it first if you shifted
the render. Choose dry, transparent, tight, hard-step or gloopy independently
of raw, smooth or radio tone. Smooth attenuates excess 1.55–4.85 kHz energy
relative to the vowel body, with a shared stereo gain envelope. Radio narrows
bandwidth deliberately. Allow headroom on a working copy of floating-point
renders. The command writes a new 24-bit WAV and hash receipt and refuses
clipping. A lower measured ratio alone cannot establish quality. Compare
word endings, breath, sustained vowels and the punchline at matched loudness
in the mix. Re-sing unclear syllables before trying more processing.

For a one-off public model check, save a snapshot and compare it on the
next review. This reads metadata only. A revision can be a model-card edit.

```sh
python3 scripts/check_voice_models.py > .eprs-local/voices.json
python3 scripts/check_voice_models.py --compare .eprs-local/voices.json > .eprs-local/next.json
```
