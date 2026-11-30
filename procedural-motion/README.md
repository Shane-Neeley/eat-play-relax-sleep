# Procedural science films

Three 32-second studies score a visible experiment to four musical event lanes. Each scene generates its own material, lighting and geometry in Python. The output is a silent picture suitable for a separate sound mix or the [EPRS picture handoff](../docs/PICTURE.md).

## Render

Run from the checkout root with Python 3, NumPy, Pillow and an FFmpeg build that provides libx264. A still uses the same camera, seed, clock and cue sampler as the corresponding movie frame.

```sh
python3 procedural-motion/render.py waves --study --still 14 --size 960x540 \
  --out build/procedural-motion/wave-study.png

python3 procedural-motion/render.py waves --cues path/to/waves.json \
  --out build/procedural-motion/waves.mp4
```

Choose `waves`, `plate` or `seeds`. The default is 1920×1080 at 30 progressive frames per second, seed 17. Use `--size 960x540 --fps 15` for a motion draft. An MP4 contains 32 seconds of H.264/yuv420p in BT.709. Its adjacent JSON receipt records the output, cue and source checksums, settings, engine versions and elapsed render time. Each render stages its output before replacing the destination.

## Musical score

The cue clock starts with the approved soundtrack at zero. Export onsets from the actual arrangement in seconds with velocities between zero and one. This small example lights the sources at the opening and introduces a snare half a second later.

```json
{
  "duration": 32,
  "events": [
    {"time": 0.0, "kind": "kick", "velocity": 0.9},
    {"time": 0.0, "kind": "hook", "velocity": 0.7, "note": 74},
    {"time": 0.5, "kind": "snare", "velocity": 0.8}
  ]
}
```

The four lanes are `kick`, `snare`, `hook` and `bass`. Each lane takes the most recent onset and decays exponentially. Duplicate notes on a lane at the same timestamp use the strongest velocity. Additional fields such as MIDI pitch can travel with the score. Use `--study` when auditioning just the physical motion.

## Scene design

- **Waves** places one brass driver on a cut surface of volcanic glass. Copper and green show opposing wave displacement. A second driver begins at 8 seconds and its waves travel into the first field. The final camera holds the spacing fixed as the second source reverses at 24 seconds. The change reaches the midpoint about 1.9 seconds later. A silver exposure draws the low-amplitude bands of the final field.
- **Plate** projects individual grains onto the zero contours of three pairs of square-plate mode functions. An oblique camera follows the loose grains, the release between modes and the final settled figure. The grain paths and timing are choreographed.
- **Seeds** holds the radial spacing law and the count of 377 seeds fixed. A 3/8 turn places seeds on eight spokes. The same seeds placed at the golden angle fill the disc, and the original eight-spoke disc stays in view. Two traces follow index steps of 21 and 34 through the finished distribution.

In the wave model each source contributes a radial sinusoid of wavelength 0.18 model units moving at 0.234 units per second, attenuated by distance. The renderer sums the signed displacements before applying color. The closing exposure uses the peak amplitude of that sum over a cycle. The slab, patina and illumination are artistic choices. The model assumes coherent free-field waves and omits edge reflections.

To edit a scene, implement `Scene(width, height, seed)` and `frame(t, cues)` in its module under `scenes/`. Evaluate geometry from elapsed seconds. Return a height × width × 3 array of 8-bit RGB pixels. Independent frame evaluation makes stills and out-of-order review reproducible.
