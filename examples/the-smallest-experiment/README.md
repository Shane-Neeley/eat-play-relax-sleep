# The Smallest Experiment

Make three musical science films from one score. Two drivers make a ripple cancel down the middle of a slab. Sand settles onto the quiet lines of a changing plate. A 2.51° change in the turn between successive seeds opens eight rows into a disc of spirals.

Each experiment runs for 32 seconds at 120 BPM. The example includes the original instrumental score, timed scripts, visual models, film and Short layouts, a field-footage opener and a sung signature arrangement. The instrumental suite runs for 96 seconds. All commands run from the checkout root.

## Start with the music and picture

Use Python 3.11 or higher with NumPy, SciPy, SoundFile and Pillow 10.1 or higher. Install FFmpeg and ffprobe with H.264 and AAC encoding support. The optional sung signature also uses the Rubber Band CLI and PyWorld. The [vocal-processing setup](../../docs/VOCALS.md#render-an-existing-voice) covers PyWorld and its Python dependencies.

```sh
example=examples/the-smallest-experiment
work=build/smallest-experiment
python "$example/score.py" final --output "$work"
for scene in waves plate seeds; do
  python procedural-motion/render.py "$scene" \
    --cues "$work/code/cues/$scene.json" --out "$work/pictures/$scene.mp4"
done
python "$example/finish_films.py" --pictures "$work/pictures" \
  --music "$work/audio" --output "$work/finished" --only suite
```

Open `build/smallest-experiment/finished/suite-instrumental.mp4` to play the three movements. The individual 48 kHz masters are under `audio/`, the 1080p30 silent pictures under `pictures/` and the time-aligned cue maps under `code/cues/`. Each visual receipt includes the hashes of its input score, renderer and result.

Edit the note, duration, velocity and placement in `score.py` to change the tune. Its final pass writes the WAVs and the `kick`, `snare`, `hook` and `bass` cues from the same performance schedule. The pictures sample those cues at their own frame time. For a single-frame audition or a smaller motion render, see the [scene guide](../../procedural-motion/README.md).

## Narrate the films

Read the lines in `films.json` using your own voice or a speaker who has agreed to this use. Save one recording per line under a directory of your choice. In script order, waves takes `narration-01.wav` through `narration-05.wav`, plate takes 06–09, and seeds takes 10–13. The finisher trims outer silence, places each line near its scripted time, ducks the music under speech and synchronizes the captions to the resulting recording. If the takes overrun the film, shorten the lines or perform them again.

```sh
python "$example/finish_films.py" --pictures "$work/pictures" \
  --music "$work/audio" --voice path/to/narration --output "$work/finished"
```

The output contains three 1920×1080 films, three 1080×1920 Shorts, sidecar SRT files and the instrumental suite. The videos include a captioned picture and a selectable English subtitle track. The Short keeps the whole experiment visible above a magnified detail. Choose one title with `--only plate` or one shape with `--format short`.

## Score your own sung signature

Record a clean, monophonic take of “Fort Rock Media.” Mark the onset of *Fort*, *Rock*, *Me*, *di*, *a* and the end of the last vowel in seconds. Replace the six example cut times below with those from your take. Run this from a Python environment containing SciPy, SoundFile and PyWorld, with `rubberband` on PATH.

```sh
python "$example/jingle.py" --voice path/to/my-take.wav \
  --cuts .10 .36 .59 .76 .87 1.11 --out "$work/signature"
```

`MELODY` defines the time, length and MIDI pitch of each syllable. The script shapes the five syllables with Rubber Band, uses the repository's autotune engine to settle them onto the score and mixes the result with synthesized tines. `fort-rock-media.wav` is the full 6.3-second cue. `film-signature.wav` is the 2.3-second closing phrase. The output also contains rhythmic and tuned voice stems and a tuning receipt. Choose a fresh output directory per take.

To audition a different correction on your own performance, activate the [voice-processing environment](../../docs/VOCALS.md#render-an-existing-voice) and run the autotune CLI. This example keeps the take in D natural minor. Edit `--strength` or `--retune-ms` to hear how quickly the pitch settles.

```sh
./scripts/eprs autotune path/to/my-take.wav --out "$work/my-tuned-take.wav" \
  --intent "Steady the pitched notes in the five-syllable tag." \
  --preset tight --key D --scale natural-minor
```

To append the completed signature and its matching card to each narrated film, add `--brand-audio "$work/signature/film-signature.wav"` to the finisher invocation.

## Turn six seconds of footage into eighteen beats

Supply a field recording you have permission to use, with its location and credit. The wave opener samples six seconds at three frames per second. A six-column, three-row contact sheet displays the 18 frames chronologically. An eighth-note cursor plays through the cells. Change between successive images near the waterline controls the strength and texture of synthesized percussion on a new wave mix.

```sh
python "$example/motion_phrase.py" --clip path/to/my-whale-footage.mp4 \
  --start 0 --music "$work/audio/waves.wav" --location "Recording location" \
  --credit "Footage credit" --output "$work/field"

python "$example/finish_films.py" --pictures "$work/pictures" \
  --music "$work/field" --voice path/to/narration --only waves \
  --waves-opener-wide "$work/field/waves-opener-wide.mp4" \
  --waves-opener-short "$work/field/waves-opener-short.mp4" \
  --brand-audio "$work/signature/film-signature.wav" --output "$work/field-finished"
```

The field directory contains the two finished six-second picture openers and the complete 32-second `waves.wav` with the added accents. Use `--start` to select a different six-second source window. The regular procedural wave film can be rendered using only the original score and narration.

## Check a change

```sh
python -m unittest discover -s tests -p test_procedural_motion.py -v
```

The tests check that reversing the wave driver quiets the bisector, plate grains converge on the modeled nodes, the seed angle changes the distribution while preserving the radii, and repeated seeks reproduce the same cue-responsive frames. The renderer uses NumPy and Pillow on the CPU.
