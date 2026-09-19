# JEV rate-ramp experiment

[Watch the public CashForClankers demo](https://youtu.be/6X14u_nG_xU).

The [example renderer and recorded decisions](../examples/jev-rate-ramp/README.md)
allow replay without another API call. The compact record retains selected
events, returned probability distributions, model identity and request timing.

Let the Current Choose is an original 120-second D-dorian instrumental with
five 24-second chapters. The sequential trace contains 24, 48, 96, 192 and 384
requests, replayed at 1, 2, 4, 8 and 16 decisions per song-second. These playback
rates are not claims about live HTTP throughput. The existing BeatScript
conductor's 8 Hz limit is unchanged; this experiment uses sample-accurate DSP.

`scripts/jev_ramp_demo.py` captures real JEV predictions with no provider
fallback. Failure stops the capture. The JSONL prefix is preserved for an
explicit resume. Keep API credentials outside the repository.

```sh
PYTHONPATH=src python scripts/jev_ramp_demo.py songs/MY-SONG \
  --key-file /private/path/jev-key.txt --trace-name jev-ramp-v2.jsonl
```

Each request carries song/beat time, phrase age, remaining time, recent selected
events, estimated note lifetimes, elapsed silence and the last transition.
Choice distributions cover gesture, pitch class, transition and visual motion.
Seeded sampling at fixed temperature 1.35 chooses from those probabilities;
the resulting choices, rather than only their most likely alternatives, become
the next request's state. Audio is never sent to JEV.

The authored backing has gain targets 0.85, 0.65, 0.45, 0.22 and zero, with
three-second boundary ramps. The visual meter reports gain relative to the
opening backing, not a percentage of creative authorship. JEV selects a
gesture at every tick, including rests. A local D-dorian palette, instruments,
bounded gains and delays preserve musical continuity. Visual direction follows
the same trace with 420ms smoothing; decision beads mark individual events.

## What the actual run showed

The first run, with less useful state and instructions emphasizing space,
selected rests on roughly 80% of its high-rate ticks. Faster requests alone did
not make an engaging pattern. The revised run added elapsed-silence and active
note information, development instructions and warmer probability sampling.
It contains 24, 42, 81, 143 and 292 non-rest events across the five chapters.
Gesture entropy is approximately 1.82, 2.03, 2.42, 2.46 and 2.39 bits.

This supports a denser event stream and broader gesture use through 8 Hz in
this take. It does not establish enjoyment, autonomy, live speed or a causal
benefit from rate alone. Backing level and arrangement also change. Both traces,
contrasting rhythm sketches, original and revised renders, and publication
evidence remain in the local song workspace.

Album references were inspected for compositional lessons: *Turn the Dial
Slowly* for clean subtraction and delayed payoff, and *Clear Signal, Small Glow*
for a clear motif and space. The new melody, audio and visuals are original.
