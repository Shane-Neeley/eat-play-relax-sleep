# Structure studies for a sonic goal

Use structure when it helps a sound remain recognizable while something else
changes. A phrase can keep its contour while its instrument changes; a rhythm
can keep its spacing while becoming softer; a texture can grow denser without
covering the singer. Start with the desired listening result.

Goodfire’s BSF work motivates looking beyond a single feature direction to
variation within a concept. Its vision-model findings do not establish the
right representation for music or animal calls. EPRS applies the compositional
question now; it does not implement BSF inference. Read the
[paper trail and limitations](research/structural-interpretation-20260907.md).

## Make one controlled comparison

Copy [the structure-study template](../templates/structure-study.json) into a
song’s experiments directory. It uses the existing `eprs.experiment/v2` shape;
the structure fields are planning conventions, not newly enforced validation.

1. **Goal:** state what the listener should gain, such as recognizing a refrain
   through a timbre change, or hearing a vocal without losing rhythmic motion.
2. **Unit:** choose an event, intact phrase, sequence or texture. Bind the source
   hash and exact raw window, or an authored score. A source’s identity and
   listening status remain separate from this choice.
3. **Preserve:** name the relationship that matters: contour, ordered intervals,
   accent hierarchy, rise/pause/return, or a section’s density pattern.
4. **Vary:** first change one thing against a baseline. A freer third study can
   combine changes, but it cannot isolate which change caused the result.
5. **Measure and compare:** use existing `eprs rhythm`, source studies and audio
   checks as appropriate. Keep authored expectations separate from measurements.
   A tempo hint is not a detected meter; a whole-mix attack count includes all
   instruments. Different sources/windows need their own context and controls.
6. **Decide:** preserve every rendered comparison and write the actual review
   method. Signal checks can confirm an edit; a listening claim needs listening
   evidence. Keep unknowns and failed variants useful to the next session.

## Where this helps EPRS

| Point in the workflow | Practical use | Evidence to retain |
| --- | --- | --- |
| Library discovery | Search for a useful role or gesture family, then link a study to the existing sound ID | Source facts, research goal and study path; no inferred biological meaning in tags |
| Missing-sound needs | Request variations such as a softer strike with similar decay or a full phrase with a quieter background | What must remain recognizable and why the existing sample fails |
| Source review | Keep intact phrases and context before selecting a hit | Exact window, reviewer/method, uncertainty; existing verification remains authoritative |
| Sketch comparison | Render baseline, one controlled variation, and optional free response | Editable score, source hashes, settings and contrasting WAVs |
| Arrangement and mix | Change density/register/timbre while protecting a hook or making room for singing | Before/after mix and an explicit masking, continuity or contrast question |
| Library reuse | Add useful new originals and link derivatives to their parent source and study | Transformation lineage and rights; no automatic derivative sweep |
| Release learning | Record what carried through to the final song and what stayed speculative | Actual released media and honest musical memory; publication is not a taste verdict |

No server, vector database or mandatory model is needed. If an optional learned
representation later earns its place, preserve checkpoint/layer/preprocessing,
held-out sessions and cross-seed stability. Groups can split or rotate; raw block
numbers should not become permanent semantic labels.

## First production case: Same Hands, New Fire

The session authored three 20-second synthetic studies: a wooden mallet phrase,
a brighter electronic version with added bass pulses, and a version with wider
spacing. The latter changes spacing by a factor of 1.32 within each phrase;
the electronic version deliberately changes several factors and is exploratory.
The shared contour is a score fact, not a recovered animal feature. Existing
`eprs rhythm` measurements are retained alongside those scores.

A major-key adaptation of the wooden phrase becomes the song’s introduction.
Two separately rendered whole-song candidates test different musical contexts;
these are not controlled BSF experiments. The final revision includes a complete documented real chimp pant-hoot at
natural speed; the initial chimp-free draft was rejected. Ambiguous iNaturalist
candidates remain reference-only. This is how a useful structural question can influence a song
without turning a research analogy into a claim about animal communication.
