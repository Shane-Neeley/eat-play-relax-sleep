# Let the Current Choose renderer

Original NumPy synthesis and Pillow/FFmpeg film renderer used for the JEV
rate-ramp experiment. Requires NumPy, Pillow, FFmpeg and macOS Arial/Georgia
fonts. No model weights, samples or voices are required. This is an example
production renderer, not an audio device or live API throughput benchmark.

Create an EPRS song workspace, create its `audio/` and `masters/` directories,
then use `scripts/jev_ramp_demo.py` to capture `notes/jev-ramp-v2.jsonl`.
Alternatively, copy `recorded-decisions.jsonl` to that song-relative path to
replay the published take without credentials or new API calls. The record
retains the actual selected fields and JEV probability distributions; private
credentials and machine paths are absent. Full ongoing-state traces remain
in the producer's local song evidence.
Run from the repository root:

```sh
python examples/jev-rate-ramp/render.py audio --version 2 --song songs/MY-SONG
python examples/jev-rate-ramp/render.py preview --song songs/MY-SONG
python examples/jev-rate-ramp/render.py thumbnail --song songs/MY-SONG
```

Review and master `audio/candidate-v2.wav` to a new 48 kHz, 24-bit stereo
`masters/master-v2.wav`, then render the 1080p60 film:

```sh
python examples/jev-rate-ramp/render.py film --song songs/MY-SONG
```

The audio and film write new outputs and refuse overwrites. Preview PNGs and
thumbnail artwork are working files. The first published run retained an
earlier sparse trace/candidate and two rhythm sketches for comparison.
See [experiment notes](../../docs/JEV_RATE_RAMP.md) for results and limitations.
