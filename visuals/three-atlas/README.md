# EPRS Three Atlas

Three Atlas is an optional GPU-accelerated visual layer for EPRS animal releases. It renders a transparent Three.js scene over the existing vGPU video. One EPRS control file drives both renderers, so audio timing stays deterministic in preview and offline capture.

## What it adds

- Three.js `WebGPURenderer` with its built-in WebGL2 fallback.
- A TSL tidal-veil field, deformed signal ribbons, and an optional WebGPU-compute pollen layer.
- A pluggable layer registry for new visual ideas.
- Score-driven animal chapters, chapter accents, explicit audio roles, and rights-aware image plates.
- A responsive preview with keyboard playback, seeking, chapter navigation, and renderer status.
- Transparent PNG sequence capture and an FFmpeg compositor that copies the original vGPU audio stream.

The open sample contains eight named animals and synthetic audio controls. It makes no claim that the fixture contains animal recordings. To reference real wildlife sound, set `audioRole` to `source-recording` and provide its HTTPS source URL and credit. Photo studies need a relative local file path, alt text, creator, license, HTTPS source URL, and file SHA-256. The renderer prints the chapter's source role in-frame.

Before rendering, the local image bytes are hashed and checked against the score. The render and composition sidecars keep each image's creator, license, source, and verified digest.

## Preview

From the repository root:

```sh
npm --prefix visuals run three-atlas:preview
```

Open the local URL printed at startup. To preview your own files, select
them at launch from the repository root. The server exposes only the viewer,
examples, selected score, controls and verified chapter images.

```sh
node visuals/three-atlas/server.mjs --score songs/my-release/visual.json --controls songs/my-release/video.controls.json
```

Without `controls`, the preview uses a quiet neutral signal. It does not analyze or play the audio itself.

## Render transparent frames

Install visual dependencies once with `npm --prefix visuals install`. Then render the score and its matching EPRS vGPU controls:

```sh
npm --prefix visuals run three-atlas:render -- \
  --score songs/my-release/visual.json \
  --controls songs/my-release/video.controls.json \
  --out songs/my-release/video/three-atlas/frames \
  --fps 24
```

The score includes its own optional extension:

```json
{
  "schema": "eprs.visual/v1",
  "title": "Animal All The Way",
  "threeAtlas": {
    "schema": "eprs.visual.three/v1",
    "output": {"width": 2560, "height": 1440, "fps": 30, "durationSeconds": 64},
    "layers": [
      {"id": "signal", "kind": "signal-ribbons", "bands": 6},
      {"id": "veil", "kind": "tidal-veil", "gain": 0.72},
      {"id": "dust", "kind": "pollen-drift", "count": 2200}
    ],
    "chapters": []
  }
}
```

The complete schema and chapter metadata are illustrated in `examples/animal-atlas.json`. Frame count defaults to the configured duration; `--from` and `--frames` are useful for smoke renders. Use `--backend webgl2` to explicitly exercise the fallback. Chrome or Chromium is detected automatically; set `CHROME_BIN` when it lives elsewhere.

For YouTube, render the vGPU base and Three Atlas sequence at matching native
2560 × 1440 dimensions. 1920 × 1080 is the minimum delivery size. Scale text
and credits for the 1920 × 1080 playback view, and inspect the exported PNGs at
that size before composition.

## Composite over vGPU output

```sh
npm --prefix visuals run three-atlas:compose -- \
  --base songs/my-release/video/base-vgpu.mp4 \
  --frames songs/my-release/video/three-atlas/frames \
  --out songs/my-release/video/eprs-three-atlas.mp4
```

The compositor reads the render manifest, overlays the transparent frames, and copies the source video's audio stream. It writes an `.eprs.json` provenance sidecar with score/control hashes. An existing output is protected; pass `--force` to replace it. Run the usual EPRS picture, sound, quality, and release checks on the composite before publishing it.

Typical flow:

```text
EPRS vGPU render -> video.mp4 + video.controls.json
                         -> Three Atlas PNG sequence + render.json
                         -> FFmpeg overlay + original video audio
                         -> EPRS quality and release checks
```

## Add a layer

Implement a factory in `layers/` that returns `{object, update(time, controls, context), dispose?}`. Register the kebab-case kind in `scene.js`. Read the shared EPRS controls instead of analyzing audio again. WebGPU-only compute must have a TSL vertex/material fallback and stay under a visible, configurable budget. Offline updates must be functions of absolute media time, not elapsed frame history.

## Check the contract

```sh
npm --prefix visuals run three-atlas:test
npm --prefix visuals run typecheck
npm --prefix visuals audit
```

Read [DESIGN.md](./DESIGN.md) for the visual rules and [RESEARCH.md](./RESEARCH.md) for the examples that shaped this integration.
