# Science explainers

For a mechanism or a musical field puzzle, try the [learning video method](LEARNING_VIDEOS.md).
Let the viewer make a prediction. Change one condition, show the consequence,
then revisit the same view. Keep the original record in sight when a drawing
takes over. A familiar tune can return with a different answer.

Use `eprs explainer` for a standalone, vertical science film. One JSON plan
connects each visible claim to evidence and sets the exact picture duration.
Checking a plan runs locally without fetching URLs or executing scene code.
Rendering requires FFmpeg with libx264 and ffprobe. No song workspace is required.

## Plan a visual test

Begin with a question the viewer can try to answer from the picture. Keep the
subject in view as the scene changes. Show the observation that might change
their answer, then revisit the opening with that clue visible. For example,
take a December dragonfly sighting below the waterline to see its life stage
before treating it as evidence about adult flight.

Save a plan like this as `plan.json`. Use distinct source IDs and a primary
HTTP or HTTPS link for each. Each beat names one source. The checker verifies
that references resolve within the plan. Verify the observations, dates,
numbers, interpretation and reuse rights separately.

```json
{
  "title": "Where are the wings?",
  "sources": [
    {"id": "nymph", "url": "https://www.inaturalist.org/observations/103070047"}
  ],
  "beats": [
    {"scene": "bank", "caption": "A dragonfly on December 14?", "seconds": 2.4, "source": "nymph"},
    {"scene": "underwater", "caption": "A nymph lives underwater.", "seconds": 3, "source": "nymph"}
  ]
}
```

```sh
eprs explainer check plan.json
eprs explainer render plan.json --renderer scenes.py --output build/pond.mp4
eprs explainer render plan.json --renderer scenes.py --voice voice.wav --output build/pond-spoken.mp4
```

## Show the real observation

Show what the animal or plant really looks like with real, credited
observation photos. An animation can explain a mechanism, but it can't teach
what an organism looks like. When the clue is a field mark, show it on real
photos, side by side if two species are involved, and keep each photo on screen
long enough to read the credit. Include music in the finished film.

For a stripe identification, let viewers compare the mark on photographs
before a drawing shows where to look. Time the answer to the song.

Use CC0 or CC BY photos (query with `photo_license=cc0,cc-by`). Keep the photo
ID, observation URL, attribution, license and retrieval date with the story's
evidence, show the credit on screen, and repeat it in the description. CC BY-NC,
CC BY-ND and all-rights-reserved photos need the observer's written permission
first. Ask through iNaturalist only with approval, and save the reply
with the evidence. Keep uncleared material out of the video and album art.

## Export an editable browser storyboard

```sh
./scripts/eprs explainer export-html examples/dragonfly/pond.json \
  --output build/storyboard/index.html
```

Open the HTML with `#preview` to step through the cards. The timed clips use
the same rounded 30 fps plan as the Python renderer. Each card carries an
evidence ID and URL; **Source** opens that card’s reference only when clicked.
The file is silent and self-contained. This is an editable starting point for an optional [HyperFrames](ANIMATION_STACK.md)
render, not a video conversion or a replacement for the authored film.
Nothing is installed, fetched, rendered, or published by the export command.

## Write and inspect the renderer

Supply an original, trusted local Python script as `scenes.py`. It runs with
the EPRS Python interpreter and receives the absolute plan path as
`sys.argv[1]`. Installations with optional drawing libraries should invoke
`python -m eprs.cli` from the environment containing those libraries and EPRS.
The script has normal local code permissions. A plan cannot select a script.

The script owns the pictures and all visible captions. Write consecutive
1080 × 1920 RGB24 frames to `sys.stdout.buffer` in row-major order, with
no headers, alpha or padding. Send logs to stderr. For each beat write
`round(beat["seconds"] * 30)` frames using Python rounding. The check report
lists these counts in `beat_frames` and gives the resulting total in frames
and seconds. The sample above lasts 162 frames at 30 fps.

A spoken WAV may end early. EPRS pads it with silence and rejects narration
longer than the picture. Omit `--voice` for a silent film. The encoder checks
the renderer exit status, decodes and counts frames, checks format and audio
presence, then creates a new H.264 MP4 without overwriting a prior cut.
Review motion, text legibility at phone size, source correspondence, narration
and the ending before distributing. Agents review silently, with decoded frames
and file-based listening. Rendering has no upload step.

## Bring back a picture from another renderer

```sh
./scripts/eprs explainer assemble-picture plan.json --picture external.mp4 \
  --voice approved.wav --output build/review.mp4 --reject-black-segments
```

EPRS decodes the portrait video to verify the exact frame count, time zero and
each 30 fps timestamp. It stream-copies H.264 picture, strips embedded guide
audio and subtitles, and compares every compressed video packet with the
input. Optional WAV narration is encoded and padded; without it the candidate
is silent. Omit the black-segment gate when a fade to black is deliberate.
Review image color, cut quality, narration sync, and source claims before
release. A verified assembly does not approve or publish a picture.

## Run the pond example

The [December pond](../examples/dragonfly/pond.json) shows a juvenile,
sorts five records by life stage, plots four timestamps and turns a blank
field into a recorded zero after a sample survey. The 91 minutes are the
span between the first and last adult records. The pond and survey are
illustrations. See the plan for the query, observation and anatomy sources.

From the checkout, use Python 3.11+ with Pillow and macOS supplemental
Arial, Georgia and DIN fonts. FFmpeg and ffprobe must be on PATH.

```sh
PYTHONPATH=src python -m eprs.cli explainer render examples/dragonfly/pond.json \
  --renderer examples/dragonfly/scenes.py --output build/dragonfly.mp4
```

The [scene code](../examples/dragonfly/scenes.py) draws a standalone silent
version with a simple landscape. For a production plate place an original
portrait pond.png beside the script with the waterline 40% down. The
release uses a local AI-illustrated plate and a separately reviewed spoken
track. The plan’s words are absolute seconds and phrase pairs. Retiming or
reordering these specific scenes requires adjusting the words and animation.
For a new subject use a fresh plan and renderer.
