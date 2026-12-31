# Learning videos

Ask an agent with the [learning-videos skill](../.agents/skills/learning-videos/SKILL.md) to “make eduslop about a 1994 Subaru Legacy turbo”, “show me how chestnuts work” or “make a musical learning video from today's animal research”. The agent researches and directs. The CLI checks the plan, times the captions and renders the film. It has no account or network research step.

## Teach one principle

Try this with a chestnut and a turbo. A roasting chestnut needs somewhere for steam to go. A turbo needs a way to let some exhaust miss the turbine. Draw the original path, keep the input the same, then open a second path. Can a viewer predict what happens next? Now point to where the analogy breaks. The chestnut has a fixed vent. The wastegate moves, controlling how much power reaches a rotating shaft.

This is the teaching move to borrow from David Macaulay's *The Way Things Work*. Start with an object someone knows. Open it up, trace a physical relationship, let the viewer play with it, then find that relationship in an unlikely second object. A detail can reward pausing. Sequence the explanation so the viewer can discover it first.

- In the [sugarcane press](https://x.com/nbaschez/status/2129345324418310653), the first attempt loses juice. By about 12 seconds there's a tray. At 18 seconds a roller is singled out. At 24 seconds you can follow the liquid. By 65 seconds the whole layout makes sense. Keep the result of each fix in the next shot.
- The [trash chute](https://x.com/JonahDispatch/status/2137902145437331497) returns to the same building between problems. Around 10–25 seconds it's about speed and impact. Around 35–50 it's about airflow. Return to a recognizable landmark before posing the next problem.
- In the [metal detector](../examples/learning/metal/plan.json), let a magnet find a nail and miss gold. A changing field makes a conductor answer. Let the viewer hear the same tone over two different targets. Moving to orbit changes the measurement entirely. [EMIT](https://earth.jpl.nasa.gov/emit/system/downloadable_items/49_EMIT_Fact_Sheet_FINAL_%281%29.pdf) maps surface minerals. The meteorite is an imagined punchline. A beep can't authenticate it.

Use the directness of the references. Keep the narration, diagrams and score original. A photographed machine may supply dimensions or relationships without supplying reusable footage. These visual observations don't identify the creators' tools or narrators.

## The build-up

Start here for a machine. [The turbo that needs six inventions](../examples/learning/turbo-buildup) is the worked example. We took it from [the skyscraper trash chute](https://x.com/Arch_Dokun77/status/2137629646288208221), which runs 440 words in 146 seconds.

1. Open on the version anyone would build. “A straight steel pipe.” “Aim a leaf blower at it.”
2. Break it, loudly, with a real failure. Bolt on one part that fixes that failure and nothing else. Then name it. “That's the wastegate.”
3. Let the fix cause the next failure where that's true. Do it six or seven times. Every part stays on screen, so the machine grows.
4. Turn once. “You might think one gigantic turbo would beat them all.”
5. Finish on the ordinary thing seen fresh, with every part still working.

Aim for two to two and a half minutes at about 185 words a minute, with gaps under a quarter of a second. Slower than 160 drags. Set the plan's `"shape"` to `open` and `"look"` to `story`.

Fill the frame. The first cuts floated small objects on dark blue and looked like slides. Build one bright place with a sky, a road and people who live there, saw it open and never leave it. [`visuals/learning-toon.mjs`](../visuals/learning-toon.mjs) is served as `./toon.mjs`.

- `toon(THREE)` returns `paint(color)` for flat, softly shaded materials. Pass it to `person` as `paint`.
- `inked(THREE, renderer)` returns `draw(scene, camera)` and puts an ink line around everything. Put smoke, fire and arrows on layer 1 to keep them clean. Set `userData.ink = 0` on distant scenery.
- `trough(THREE, curve, radius)` is a pipe with its near half sawn off. `chevrons` sends bold arrows along the same curve.
- In the story look, `draw` can return tags such as `{text, x, y, to, grow}` for a big yellow name with an arrow, or inked photo cards `{image, x, y, w, h, rot, grow, label, badge, to}` when `--assets DIR` passes a directory of cleared local photos (such as trip photos or CC0/CC-BY field photos). Captions get rounder and credits move to the description, so list the sources there.
- Keep transparent layers (glass, liquid, glow) on layer 1 or separated by at least `0.04` units from solid meshes so `inked()` depth-jump detection never produces black Z-fighting speckling.
- **Story and comic-manual films (`shape: "open"`, `look: "story"`):** True personal stories, travel arcs, and deadpan operating manuals (like [How to operate your dad](../examples/learning/ride-your-dad)) perform best around 75 to 105 seconds (~175 to 185 WPM). Fill the frame from frame 0 with an active multi-room or layered cutaway (avoid starting on a tiny wide house above empty green lawn), plant a visual payoff early that pays off at the end, and mix real photo cards (`--assets`) with the 3D cutaway when real photographs prove the gag or field mark. Space public uploads apart and vary premise, setting, palette, and score between releases rather than uploading a rapid burst of near-identical parodies.

Work out when each event happens from the spoken words, then make the whole scene a function of that clock. Give the background something to do. A cow that overtakes the car explains two engines better than a number.

## People and camera

[`visuals/learning-stage.mjs`](../visuals/learning-stage.mjs) is served to every Three.js scene as `./stage.mjs`.

- `person(THREE, colors)` returns a one-unit-tall character with `root`, `pose(values, seconds)`, `reach(prop, x, y, z)` for holding things and `hand(side)` for tying a string to them. Scale the root to fit the set. `POSES` has rest, shrug, cheer, think and slump. `blend` moves between them. `doubleTake` times a look back.
- `cues(beat)` returns `said(word, nth)`, the second a word is spoken. A new take carries the action with it. A rewrite that drops the word stops the render, so nothing drifts quietly.
- `follow(beat, marks, seconds)` maps action blocked in fixed seconds onto a new read. Mark the words that matter, as the chestnut does, and the burst still follows “burst”. A mark can wait a moment after its word. A bang under the word that names it gets lost, so give it the silence.
- `framing(shots, seconds)` eases through a list of `[second, x, y, z, zoom, move]`.

Give the character a job in the explanation. In the metal film they pogo on the probe, look pleased with a clod of dirt and celebrate a meteorite while the ring sits under their feet. The viewer has known where it is since the first shot, so nobody needs to say it. In the turbo film they run on the shaft like a log-roller until the boost gets away from them. In the chestnut film the same tug fails on one slit and works on two.

Watch what the popular ones do, then make your own. In [the coffee train](https://x.com/Nail_Beth/status/2138288018221936763) someone wants to hand a friend a coffee between two towers. Nearly every step starts with “so” or “but”. No part is named before it's needed. The lid caught at the start goes on the cup at the end. In [Why Pigeons Bob Their Heads](https://www.youtube.com/shorts/1ARd_Ap53xc) the pigeon goes on a treadmill, so one thing changes and the answer shows. Both push the camera in on the part that matters. A single wide shot reads as a diagram.

Letting people try before they're told has support in classrooms. A [review of 53 studies](https://www.research-collection.ethz.ch/entities/publication/087241d3-ca0e-469e-a7f3-df9c122e2585) found a moderate benefit for problem solving before instruction. Those were lessons rather than one-minute videos. Treat it as a reason to pause after the question. It doesn't prove a film teaches.

## Make a first cut

From a source checkout with Python 3.11+, the check needs only the standard library. Rendering needs FFmpeg with libx264 and ffprobe. For 3D use Node 22, the locked [visuals](../visuals/package.json) dependencies (`npm ci --prefix visuals` for a new environment) and Chrome or Chromium with WebGL2. Set `CHROME_BIN` if necessary. For 2D use Pillow 11+. The example scores use NumPy. Use existing environments on a managed machine. No model, API key or personal recording is required.

```sh
topic=metal
demo=examples/learning/$topic
work=.eprs-local/learning-videos/$topic
./scripts/eprs learning check "$demo/plan.json"
./scripts/eprs explainer export-html "$demo/plan.json" --output "$work/board.html"
python3 examples/learning/score.py "$topic" "$work/audio"
./scripts/eprs learning render "$demo/plan.json" --scenes "$demo/scene.mjs" \
  --mix "$work/audio/mix.wav" --out "$work/take-1"
# Optional cleared photo cards/textures and x264 quality (default --crf 18):
./scripts/eprs learning render "$demo/plan.json" --scenes "$demo/scene.mjs" \
  --assets "$work/photos" --crf 18 --mix "$work/audio/mix.wav" --out "$work/take-2"
```

To check gestures and framing without a full render, draw a contact sheet.

```sh
./scripts/eprs learning peek "$demo/plan.json" --scenes "$demo/scene.mjs" \
  --every 1.5 --out "$work/sheet.png"
```

`--start`, `--end` and `--width` zoom in on a moment. Use a new destination per attempt. Open `board.html#preview` for a silent timing board. Its text cards cannot verify motion. Inspect `take-1/film.mp4`, `still.png`, `captions.srt`, `sources.txt` and the saved plan. The example command scores the film without narration. Omit `--mix` for a silent draft. Use `topic=turbo` or `topic=chestnut` for the other films. Both also take `--scenes "$demo/scenes.py"` for the lighter illustrated version.

For a new story, author new scenes, captions, music and cues. Use a new ignored folder. Record what the viewer predicts, what visibly contradicts it, the single changed variable, the event to hear and where to hold. Compare opening stills. Check the whole plan with a source in hand before investing in animation. If a board export fails, report that step and inspect the actual scene samples. A local plan check alone proves no artwork was rendered.

### Plan and drawing contract

Use the [explainer plan](EXPLAINERS.md) plus the following fields. The three example directories are executable fixtures.

- Each source has an `id`, HTTP(S) `url`, short `supports` note and optional on-screen `label`. Include the specific figure or page where useful. Keep private notes, personal paths, secrets and unpublished media out. A credit for an actual photo or recording belongs on screen and in the description too.
- Each beat has `scene`, `caption`, `source`, `seconds` and `role`. The progression is `hook attempt failure fix retest landing`. Repeat failure and fix pairs as needed, with intermediate retests where useful. One final failure can show a remaining limit. Set the plan's `"shape": "open"` for any other order. It needs a `hook` first, a `landing` last and a `failure` or `turn` between them, because something should overturn the first guess. Not every topic is a repair. A channel of identical arcs is dull, and YouTube's [monetization policy](https://support.google.com/youtube/answer/1311392) covers repetitive, template-made uploads.
- Optional `starts` gives one beat-relative onset in seconds per whitespace-separated word, strictly increasing at 30 fps. The first phrase shows from frame zero of the beat, the last holds to its end. Optional `phrases` is an array of strings that must read back as the exact script. Without it the renderer groups up to three words. Check the pace report, especially orphan words and premature answers. Missing starts yield estimates. Align them again after changing a take.
- In a trusted, self-contained `.mjs` file export `create(THREE, renderer, plan)`. Return a function `draw(step, progress, seconds)` that calls `renderer.render(scene, camera)`. Step is zero-based, progress runs from zero to just below one and seconds is absolute. Use a stable seed and this clock. The local server exposes the selected module, checked clock, player and Three.js modules on a temporary loopback address. It uses a fresh, muted browser profile.
- Alternatively, a trusted `.py` file defines `frames(plan)` yielding 1080 × 1920 RGB Pillow images. Write exactly `round(beat["seconds"] * 30)` frames per beat. Leave the bottom 29 percent for captions, source and player controls. Both scene types execute code. Review them first. Only the explicit CLI flag selects code.
- Check two frames either side of the reveal and the pullback. Keep a real pivot fixed. Make the hidden face visible by moving the camera or removing a layer. Show arrows in the correct direction, keep the same physical scale during a comparison and label any schematic exaggeration. Freeze the view during a tricky read. A Blender or other external picture can return through [assemble-picture](EXPLAINERS.md#bring-back-a-picture-from-another-renderer) with captions already drawn.

### Voice, score and mix

Cast for this question. Compare the same opening and payoff at matched levels. Try a dry conversational read, a patient guide or a curious newcomer. Give the quieter question room to land. Check names, numbers, the beat before a joke, speaker continuity and the last consonant. Choose the take that makes the listener want to see the next move. A requested performer stays pinned. Keep other casting open across episodes. A small voice model can come back as a different narrator on the next line. Compare the pitch of the lines side by side. If it wanders, use its best line as the reference for the whole script.

Use a cleared microphone recording or a [local voice](VOICE_POLICY.md). The optional [Qwen runner](../scripts/qwen3_tts_voice.py) supports preset speakers, designed voices and explicitly consented local references. Some small checkpoints ignore style prompts. Verify the audible result. Save raw takes, chosen settings, license and consent privately. No private references in the public examples. Separate script personality from audio identity.

Record or render one file per beat, named in order, and let the read set the clock.

```sh
./scripts/eprs learning fit "$demo/plan.json" --takes takes/ --out "$work/timed" \
  --whisper whisper
./scripts/eprs learning mix --voice "$work/timed/voice.wav" \
  --bed "$work/audio/score.wav" --bed "$work/audio/effects.wav" --out "$work/mix.wav"
```

`fit` levels each take, sizes the beats, times the words and writes a new plan. Add `"hold": 1.2` to a beat for quiet after a question or joke. Words in `listen_for` differ between the caption and the transcript, so listen there first. `mix` ducks the beds under the voice at -14 LUFS. Neither command has listened to anything. Place each cue at the sum of preceding frame counts divided by 30. For these examples add `--voice path/to/voice.wav` to the score command with a 48 kHz mono PCM16 voice stem exactly 1,600 samples per video frame. It writes separate music, effects and mix WAVs. For your own arrangement use any cleared mixed WAV that fits the film. For a picture-only revision use the same mix. For a sound-only revision use `explainer assemble-picture` with the first cut as picture and the replacement mix as voice.

Use a blind transcript to spot slips, then listen. A transcription can silently skip an unwanted breath or groan. Audit substitutions like “whole” and “hole”, dates, dropped contractions and hyphenated words before copying word timings. A detector beep, the shell cracking or a change in rotor pitch should be heard at the event. Let the music stop for the failed attempt. Bring one recognizable phrase back with the new result. Keep a new score's creative choices in the [producer workflow](PRODUCER.md).

## Music and field films

Borrow the experiment inside a regular film when it earns the time. Preserve the song's form, real observation photos and required, credited animal recording.

1. Let the verse make a guess. Show the actual record long enough to find the clue. Let viewers hear the unmasked call before the instrument answers.
2. Keep the animal, time scale or instrument fixed while one observation changes. A wingless pond nymph can upset a winter flight story. Return to the same records and count adults separately. A missing report tells you little about search effort.
3. Bring back the same bass figure or chorus with a changed line. Land it on the frame that resolves the question. For a long film, ask whether the same explanation predicts a second case. Stop at the limits of the evidence.
4. Review muted, then audio only. Can someone point to the clue? Can someone hear the return? Save the actual answer and any counterexample in the existing song notes. A musical analogy is an illustration. Apply [animal audio requirements](ANIMAL_AUDIO_RELEASE.md) independently.

## Handoff

Review the final encode at phone size, inspect the fastest labels and check a mono mix. Agents do this silently, with contact sheets or a muted headless browser for the picture and a file-based listening tool for the sound. Show someone a finished file with `open -R`, which doesn't play it. Check all claims and credits, decode the entire file, then write a standalone YouTube title and source-linked description and a separate short X line. Prepare a useful still and record the exact export hash. Follow [publication](PUBLICATION.md) and [distribution](VIDEO_DISTRIBUTION.md). Use private operator settings for accounts. A personal channel can require approval of the exact post. Resolve any outstanding upload before trying again.

## Further craft references

[Motion Educator](https://github.com/zeative/motion-educator) pairs a model sheet with pinned labels and separate visual and audio critique. [Machine cutaway](https://github.com/doorlessai/explainer-video/blob/main/styles/machine-cutaway-3d/STYLE.md) and [industrial flow](https://github.com/doorlessai/explainer-video/blob/main/styles/industrial-flow-cutaway/STYLE.md) offer different ways to follow a part or a stream. [Explainroo](https://github.com/vincentsch/explainroo) illustrates aligning to the spoken take. [OneTake](https://github.com/feitangyuan/onetake) is useful for thinking through camera continuity. These are reading references. EPRS uses its own scene code and [existing animation stack](ANIMATION_STACK.md).
