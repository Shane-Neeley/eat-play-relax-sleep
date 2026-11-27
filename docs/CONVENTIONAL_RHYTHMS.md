# Familiar rhythms for EPRS

Start with an immediately legible groove. Keep its anchors while developing the
hook and arrangement. These are editable starting points, not complete songs or
exhaustive definitions of a genre.

```sh
./scripts/eprs patterns list
./scripts/eprs patterns write boom-bap --tempo 94 --bars 8 --bass-note E1 \
  --out songs/MY-SONG/code/pocket.beat
./scripts/eprs render songs/MY-SONG/code/pocket.beat \
  --out songs/MY-SONG/beats/pocket-audition.wav
```

Use `--drums-only` when writing your own bass line. Output refuses an existing
file. Bar counts are multiples of four, from 4 to 64. Every generated lane has
exactly 16 steps per bar. Examples live in `examples/beats/conventional/`.

| Starter | Default BPM | Anchor | Bass relationship |
| --- | ---: | --- | --- |
| rock | 104 | Snare on 2 and 4; eighth-note hats | Kick on 1 and 3, with a small phrase answer |
| boom-bap | 92 | Snare on 2 and 4, 9 ms late | Follows syncopated kick attacks |
| four-on-floor | 122 | Kick on every quarter; clap on 2 and 4 | Short offbeat notes between kicks |
| half-time | 140 | One strong snare on beat 3 | Spacious kick-linked notes |
| funk | 108 | Snare on 2 and 4 with quiet ghosts | Short notes follow syncopated kicks |

All five are straight 4/4. A ghost note is lower velocity, not a displaced main
backbeat. Hats carry authored accents; the generator doesn't scatter random
microtiming across the rhythm. Four-on-the-floor keeps its kick unchanged.
Other starters use a small kick answer every fourth bar. Two tom pickup notes
appear only at the eighth bar or the final bar; the main backbeat survives.

For a song, first choose the pocket that supports the hook. Hold it long enough
to be felt. Try a contrasting groove or tempo in a second short sketch. Add the
melody, harmony, animal call or vocal as an actual character, then shape entrances
and exits. The starter's root-note bass is deliberately simple; author the harmony
rather than treating it as a finished bass part.

Use a fill to point to something: a returning hook, a bass entrance, a verse.
A fill every bar makes the anchor harder to feel. Avoid restarting anticipation
when the listener expects the downbeat. Let a brief vacancy make the return clear.
A drop can intensify the existing groove instead of replacing it.

Eight or sixteen bars of a good pocket can be right. Repetition diagnostics are
prompts to review musical development, not commands to keep changing the drums.
The arrangement can develop above a steady rhythm. Quality analysis distinguishes
a long authored timeline from a short unchanged looping lane; one track name
throughout a song is not itself evidence of stagnation.

These studies use EPRS's deterministic synthesized BeatScript kit. Render/decode
checks establish functional output, not acoustic-kit realism or a listening verdict.
