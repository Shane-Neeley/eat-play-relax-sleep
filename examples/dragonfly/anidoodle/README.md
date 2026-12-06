# Before flight · anidoodle test scene

An original schematic for a three-second classroom reveal, not a species
illustration used for identification. The drawing uses six legs and highlights
wing pads to distinguish an aquatic juvenile from a winged adult. The
[plan](wing-pads-plan.json) points to the observation and anatomy reference; it
does not copy their images. No animal call or voice is part of the scene.

The scene targets [anidoodle v0.10.1](https://github.com/alexgreensh/anidoodle/releases/tag/v0.10.1)
(commit `9c20e77467be393e54c7193611eeec2f7bfb8cc7`). In an already provisioned,
isolated checkout of that version, put [eprsWingPads.ts](eprsWingPads.ts) in
`skills/anidoodle/engine/src/canvas-core/`. From the upstream engine
directory, render to a scratch path:

```sh
node tools/render.mjs eprsWingPads --workers 1 --out "$SCRATCH/wing-pads.mp4"
```

Run back in EPRS:

```sh
./scripts/eprs explainer assemble-picture examples/dragonfly/anidoodle/wing-pads-plan.json \
  --picture "$SCRATCH/wing-pads.mp4" --output build/wing-pads-review.mp4 \
  --reject-black-segments
```

The verified output was silent H.264/yuv420p, 1080×1920, 30 fps and exactly 110
decoded frames. No color-space tag was reported by FFprobe; do not assume a
tag or release color validation that does not exist. Use one worker and
inspect the decoded picture even when the upstream runner reports success.
