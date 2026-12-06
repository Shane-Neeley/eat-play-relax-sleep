# EPRS animation tools: one pipeline, several ways to make a shot

The [13-tool reference](https://x.com/flxrnc/status/2129319997876961320) suggests some good alternatives for making a shot, not thirteen production dependencies. Keep the [science explainer plan](EXPLAINERS.md), source approval, and [picture handoff](PICTURE.md) authoritative. Use one renderer for each shot and one final assembly pass.

| Tool | EPRS integration or decision |
| --- | --- |
| [HyperFrames](https://github.com/heygen-com/hyperframes) | `eprs explainer export-html` writes an editable, timed HTML composition following the documented clip schema. Use a reviewed local HyperFrames build for an optional HTML-to-video comparison. The export itself runs no external tool and is not proof of a HyperFrames video. |
| [Remotion](https://github.com/remotion-dev/remotion) | Keep the existing pinned editorial and audio-reactive renderer. Use its rights-aware photo route and confirm [license eligibility](https://www.remotion.dev/docs/license/pricing) before changing team usage. |
| [Three.js](https://github.com/mrdoob/three.js) | Use the [pinned Three Atlas](../visuals/three-atlas/README.md) for an explanatory 3D view or an overlay whose motion makes sense in three dimensions. General scene work does not need another 3D backend. |
| [Blender MCP](https://github.com/ahujasid/mcp-for-blender) | Keep Blender authoring manual unless a specific shot warrants a separately approved, isolated MCP trial. No background Python execution or seat-wide MCP installation. Import the finished picture through the existing handoff. |
| [OpenScreen](https://github.com/getopenscreen/openscreen) | Optional operator-controlled screen recording for walking through a public chart or showing the analysis. Review the capture for notifications, window chrome, credentials and other personal information. It is not on the default render path. |
| [anidoodle](https://github.com/alexgreensh/anidoodle) | Candidate for one original, drawn-on reveal. Keep its editable scene and export through its HTML, Remotion or HyperFrames route only if it improves one shot; don't add all three. |
| [Unslop](https://github.com/heydamir/unslop) | Use the review idea, not an installed rule set: diagnose the generic frame, set a concrete art direction, and compare the revised frame against the original. |
| [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) | Optional restoration for non-evidence material only. Keep the original and label derivatives. Do not infer an organism, texture, anatomy or measurement from newly synthesized pixels. |
| [Open Design](https://github.com/nexu-io/open-design) | Optional private storyboard exploration, not a second required render stack. Move an approved design back into the source-linked EPRS timeline. Don't assume bundled assets share the parent repo's license. |
| [FFmpeg Skill](https://github.com/kajisho5/ffmpeg-skill) | Reuse installed FFmpeg and ffprobe, not another runtime or agent skill. Verify dimensions, exact frame count, audio policy, codec, and resulting file. |
| [Impeccable](https://github.com/pbakaus/impeccable) | Use severity-ranked visual critique: fix evidence mismatch and readability before visual polish. Keep EPRS [DESIGN.md](../DESIGN.md) as the design authority. |
| [Taste Skill](https://github.com/Leonxlnx/taste-skill) | One deliberate design system, restrained effects, and an actual phone-size review. Treat flashy output as a candidate, not a default. |
| [Hallmark](https://github.com/Nutlope/hallmark) | Cold-review the first shot without explanation. Check contrast, motion, crop, accurate statistics, and whether a viewer can actually find the visual clue. |

## Use it on a science film

1. Keep one editable source-linked plan and preserve the existing master. Work on a separate candidate, not a revision of the released picture.
2. Compare a short segment at matching frames: first shot, evidence reveal, and source card. Judge what the motion teaches, phone legibility, rights, time to revise, and technical compatibility.
3. Scientific imagery and output from an enhancer are different kinds of evidence. Label illustration and reconstruction, preserve originals, and use a verified source for each nontrivial on-screen claim.
4. Use human picture review before assembly. No trial authorizes installation, publication, or edits to the active cut.

## Verified dragonfly round-trip

The tests below use only the public plan and authored graphics. They are
picture candidates, not replacements for the finished film. No image was
copied from iNaturalist.

| Lane | Local render proof |
| --- | --- |
| HyperFrames 0.10.15 | All 15 planned beats produced a 52.033-second, 1,561-frame 1080×1920 BT.709 draft. Independent video decoding found all 14 cuts at the expected frame boundaries. The static composition opts out of an animation registry using `data-no-timeline`. |
| Three Atlas / Three.js 0.186.1 | The [pond score](../examples/dragonfly/three-atlas.json) produced 60 native portrait frames using WebGL2. This is a procedural transition study, not anatomical evidence or a release-ready shot. |
| anidoodle 0.10.1 | The [wing-pad schematic](../examples/dragonfly/anidoodle/README.md) produced 110 native portrait frames. A two-worker trial returned a black picture despite passing its render probe. A one-worker retry passed decoded-frame and black-segment checks. |
| FFmpeg and ffprobe | EPRS assembled all three with exact frame clocks and matched every compressed video packet before and after. Narration replacement and near-black rejection have regression tests. |

These tools remain optional. No tool is installed by an EPRS command. Use a
vetted, pinned local release, and keep its scratch environment out of Git.
For HyperFrames, after creating the composition with `export-html`:

```sh
hyperframes render build/storyboard --output build/hyperframes-picture.mp4 \
  --workers 1 --fps 30 --quality draft --strict --refuse-outside-files --sdr
./scripts/eprs explainer assemble-picture examples/dragonfly/pond.json \
  --picture build/hyperframes-picture.mp4 --output build/hyperframes-review.mp4 \
  --reject-black-segments
```

For Three Atlas, use the existing portrait-compatible renderer and FFmpeg:

```sh
npm --prefix visuals run three-atlas:render -- \
  --score examples/dragonfly/three-atlas.json --out build/three-pond-frames --backend webgl2
ffmpeg -n -framerate 30 -i build/three-pond-frames/frame_%05d.png \
  -vf 'scale=out_color_matrix=bt709,format=yuv420p' -c:v libx264 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 build/three-pond-picture.mp4
./scripts/eprs explainer assemble-picture examples/dragonfly/three-atlas-plan.json \
  --picture build/three-pond-picture.mp4 --output build/three-pond-review.mp4
```
