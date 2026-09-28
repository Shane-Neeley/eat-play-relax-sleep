# EPRS Three Atlas — Visual Design

## 1. Intent

Build a listening atlas with the editorial care of a small natural-history journal and the playfulness of an audio instrument. The score identifies each animal, tells viewers whether that chapter contains animal sound or image only, and keeps each contributor's credit close to the media.

## 2. Visual character

Quietly vivid, layered, tactile, and precise. Let one strong animal name and one fluid field carry the frame. Make the GPU work visible through depth, fine contour movement, particle drift, and color response; keep the image itself natural and undistorted.

## 3. Palette

Use the dark field `#07110F`, near-black green panels `#0C1916`, warm paper text `#F4F3E7`, secondary sage `#A8B9AD`, and mint signal `#5DE5B6`. Each chapter may add one accent, such as the amber `#F2BA69`, mist blue `#80C9D9`, or fox orange `#F48C63`. Give accents to signals and chapter marks, not to species claims.

## 4. Type

Use Inter or the system sans for labels and headings, with a restrained Georgia italic for scientific names. Use a small monospaced face for times, study numbers, and source metadata. Keep a clear scale jump between the animal name and its source line.

## 5. Layout

Compose over the existing EPRS video with a transparent canvas. Keep GPU ribbons and pollen in broad negative space. Place one compact study plate in the right third, leave a 4% frame-safe margin, and keep credits legible in the rendered 1280 × 720 frame. Preview controls stay outside the render frame.

## 6. Animal media

Never distort, recolor, crop away identifying context, or animate a photograph as if it were the animal. A photo must include alt text, creator, license, source URL, local path, and SHA-256 in the score. A visual-only chapter carries a visible photo-study label. Source sound is identified only when the score provides its source URL and credit; generated music never stands in for the animal.

## 7. Motion and signal

All visual layers read the same deterministic EPRS vGPU frame controls. Bass expands the large ribbons and lens; mids bend the woven field; highs add finer particle shimmer; onset gives a brief, damped emphasis. Chapter transitions ease in and out. Never make every layer answer every band at the same strength.

## 8. GPU and accessibility

Prefer `WebGPURenderer`, TSL node materials, and compute for a bounded particle layer. Keep a WebGL2 path through the same `WebGPURenderer` and TSL materials. Preserve deterministic absolute-time updates for offline video capture. Preview includes keyboard-accessible transport, a chapter rail, source status, and reduced-motion handling.

## 9. Open extension points

Register new visual layer factories by kebab-case kind. Keep layer configuration inside the optional `threeAtlas` extension of `eprs.visual/v1`. Use the existing signal bus and chapter metadata; avoid adding a second audio analysis path or changing the base EPRS visual schema for experimental layers.
