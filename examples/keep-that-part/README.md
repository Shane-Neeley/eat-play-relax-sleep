# Keep That Part

A yellow desk pencil becomes the band's percussionist. This two-format music video is drawn in ink, cream paper and vermilion. The pencil drops onto a desk, erases a note, leaves a hole, lands on a beat grid and leads a small percussion section. During “Play it again” the same pencil becomes a record needle.

The production notes explain how the pencil part, the sung hook and four full mixes became the song. [How we made “Keep That Part”](PRODUCTION.md)

## Render the graphics

Run from the checkout root with Python, Pillow, NumPy and an FFmpeg build with libx264.

```sh
python3 examples/keep-that-part/film.py landscape \
  --out build/keep-that-part/landscape-graphics.mp4
python3 examples/keep-that-part/film.py portrait \
  --out build/keep-that-part/portrait-graphics.mp4
```

The landscape plate contains 2,703 frames at 1920×1080. The portrait plate contains 703 frames at 1080×1920, with its own composition and room below and beside the subject for player controls. Both are silent, progressive 30 fps H.264 with limited-range BT.709 color. Mux the original audio master at time zero. Use the jingle master for the portrait cut, which begins at bar 31 of the song. Exact audio lengths are 90.088896 and 23.422229 seconds. Each picture rounds up to the frame covering the final sample.

To change a shot, edit its drawing method in `film.py`. The editable [cue sheet](cues.json) holds the bar number, sung phrase, arrival beat for each line of type and the instrument events exported from the performance score. Event pairs contain master time in seconds and velocity. The pencil tip, membrane, cymbal and keys each follow their respective hits. The first and final title frames use the single sleeve's lettering and palette.

For a fast frame check, supply the edit-local time in seconds. A portrait still at 5 seconds samples the full score at 71⅔ seconds.

```sh
python3 examples/keep-that-part/film.py portrait --height 960 \
  --still 5 --out build/keep-that-part/portrait-still.png
```

## Field-footage edit

Replace the following frame ranges with separately supplied and credited field footage. Frame numbering starts at zero. End frames are exclusive.

| Cut | Wide master frames | Portrait jingle frames |
| --- | --- | --- |
| Opening | 0–60 | 0–101 |
| Cutaways | 1067–1127 | 200–260, 337–400, 455–508 |
| Pencil solo | 1867–2000 | — |

The sources here generate the underlying pencil performance throughout. The full film clears lyric lettering during the reserved solo. Graphic rendering and footage assembly both preserve the master clock.
