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
