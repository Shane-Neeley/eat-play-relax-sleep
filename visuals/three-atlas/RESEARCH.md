# Three.js and realtime visual research

Reviewed 2026-09-27. Three.js examples move quickly; check the installed version and official docs before using newer node or renderer APIs.

## Renderer and compute direction

The official `WebGPURenderer` reference describes a WebGPU-first backend that falls back to WebGL2 and accepts `forceWebGL` to test that path. TSL node materials can target WGSL or GLSL. This makes one renderer and one material vocabulary a useful bridge for EPRS, while compute remains an optional capability that the layer can detect. See the [renderer manual](https://threejs.org/manual/pages/webgpurenderer) and [API reference](https://threejs.org/docs/pages/WebGPURenderer.html).

Official examples now go past a single displaced plane: [TSL compute attractors](https://threejs.org/examples/webgpu_tsl_compute_attractors_particles.html), [300k GPU points](https://threejs.org/examples/webgpu_compute_points.html), and [MLS-MPM fluid particles](https://threejs.org/examples/webgpu_compute_particles_fluid.html). EPRS borrows the storage-buffer pattern at a deliberately smaller 2,200-particle default, and computes positions from absolute time so frame 400 can render independently of frame 399.

## Independent work

- Robert Borghesi's [ASTRODITHER](https://astrodither.robertborghesi.is/) mixes TSL/WebGPU with fluid motion, dithering, selective bloom, and time warp. The integration lesson is to compose a few recognizable signal layers, not stack undamped effects.
- Robert Aperios's [Run Rob Run breakdown](https://tympanus.net/codrops/2026/08/20/run-rob-run-building-a-music-reactive-goo-with-three-js-and-webgpu/) explains layered geometry and damped, weighted audio response. Its strongest lesson for animal visuals is that motion should have weight; each visual layer should listen to selected bands.
- The Three.js community's [Grassworks demo thread](https://discourse.threejs.org/t/i-built-a-real-time-grass-system-for-three-js-webgpu/94175) describes GPU deformation and wind across dense procedural foliage. Its useful EPRS pattern is a shared scene signal for wind-like movement; here, every layer receives the same deterministic vGPU bus.

## EPRS application

The Remotion and vGPU pipelines remain the audio/video authority. Three Atlas consumes `eprs.vgpu-audio-controls/v1`, reads optional `threeAtlas` metadata inside `eprs.visual/v1`, and exports alpha frames. FFmpeg layers those frames over the existing vGPU picture while copying its audio stream. That lets newer WebGPU work coexist with the current video Beautiful UI and keeps older visuals valid when `threeAtlas` is absent.

Animal pictures are evidence media, not shader input. The score asks for local path, alt text, creator, license, source link, and hash; photo-only and animal-audio chapters use separate visible labels. Unknown or synthetic visual fields should stay explicitly described as studies, and visual deformation must never suggest the animal itself is moving in response to the song.
