# EPRS Three Atlas — Visual Design

## 1. Intent

Build a listening atlas with the editorial care of a small natural-history journal and the playfulness of an audio instrument. The score identifies each animal, tells viewers whether that chapter contains animal sound or image only, and keeps each contributor's credit close to the media.

## 2. Visual character

Quietly vivid, layered, tactile, and precise. Let one strong animal name and one fluid field carry the frame. Make the GPU work visible through depth, fine contour movement, particle drift, and color response; keep the image itself natural and undistorted.

## 3. Palette

Use the dark field `#07110F`, near-black green panels `#0C1916`, warm paper text `#F4F3E7`, secondary sage `#A8B9AD`, and mint signal `#5DE5B6`. Each chapter may add one accent, such as the amber `#F2BA69`, mist blue `#80C9D9`, or fox orange `#F48C63`. Give accents to signals and chapter marks, not to species claims.

## 4. Type

Use Inter or the system sans for labels and headings, with a restrained Georgia italic for scientific names. Use monospaced type for times, study numbers, and source metadata. Keep a clear scale jump between the animal name and its source line. At a 1920 × 1080 playback size, keep animal names at least 64 px, scientific names and photo credits at least 24 px, and other meaningful labels at least 20 px. Do not use widely tracked small caps for required information. Check the text in an exported frame at playback size, not only in the browser preview.

## 5. Layout

Render the EPRS vGPU base and Three Atlas layer at the same native size. Deliver at least 1920 × 1080; prefer 2560 × 1440 for YouTube. Do not upscale a 1280 × 720 final render. Keep GPU ribbons and particles in negative space around the animal. Preserve each photograph's aspect ratio and identifying context; fit the complete source image into its plate instead of cropping it to a landscape window. Leave at least 6% frame-safe margins. Preview controls stay outside the render frame.

## 6. Animal media

Never distort, recolor, crop away identifying context, or animate a photograph as if it were the animal. Prefer the licensed original image file; size the plate so the image is not enlarged beyond its source dimensions at 1920 × 1080 playback. A photo must include alt text, creator, license, source URL, local path, and SHA-256 in the score. A visual-only chapter carries a visible photo-study label. Source sound is identified only when the score provides its source URL and credit; generated music never stands in for the animal.

## 7. Motion and signal

All visual layers read the same deterministic EPRS vGPU frame controls. Bass expands the large ribbons and lens; mids bend the woven field; highs add finer particle shimmer; onset gives a brief, damped emphasis. Chapter transitions ease in and out. Never make every layer answer every band at the same strength.

## 8. GPU and accessibility

Prefer `WebGPURenderer`, TSL node materials, and compute for a bounded particle layer. Keep a WebGL2 path through the same `WebGPURenderer` and TSL materials. Preserve deterministic absolute-time updates for offline video capture. Preview includes keyboard-accessible transport, a chapter rail, source status, and reduced-motion handling.

## 9. Open extension points

Register new visual layer factories by kebab-case kind. Keep layer configuration inside the optional `threeAtlas` extension of `eprs.visual/v1`. Use the existing signal bus and chapter metadata; avoid adding a second audio analysis path or changing the base EPRS visual schema for experimental layers.
