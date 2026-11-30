# Dad on Tape

Build a 16:9 lyric film from a single 3:2 room illustration and the timing of a sung duet. Dad and Daughter have distinct caption labels and colors. The film cuts between the room, over-the-shoulder screen views, close-ups, a split-screen refrain and an original overhead keyboard insert.

## Render

Use Python with NumPy and Pillow. Movie export also requires FFmpeg with libx264. Supply your own authorized artwork. The camera positions assume the child and recorder are on the left, the parent is near the middle, and the desk, monitor and snack are on the right.

```sh
python3 examples/dad-on-tape/film.py still --art path/to/room.png \
  --width 960 --time 18.5 --out build/dad-on-tape/still.png
python3 examples/dad-on-tape/film.py film --art path/to/room.png \
  --out build/dad-on-tape/picture.mp4
python3 examples/dad-on-tape/film.py captions --art path/to/room.png \
  --out build/dad-on-tape/lyrics.srt
python3 examples/dad-on-tape/film.py thumb --art path/to/room.png \
  --width 1280 --out build/dad-on-tape/thumbnail.jpg
```

The default picture is a silent 1920×1080, 30 fps progressive BT.709 H.264 film. Its 2,360 frames cover 36 bars of 4/4 at 112 BPM plus a 1.5-second tail. Mux the corresponding audio master at time zero. The SRT and burned-in dialogue use the same role, word-group attacks and caption text.

## Edit the shots

The [duet score](duet.json) contains the sung text, roles, bar numbers and vocal timings. Within each line, `attacks_and_release_beats` lists the syllable or word-group attacks followed by the release in quarter-note beats from that bar. In the [renderer](film.py), `CAMERAS` uses the reference drawing's 960×640 coordinate system. Each pair of positions controls the center and horizontal field of view at the beginning and end of a shot. `SHOTS` maps downbeats to those camera moves and insert scenes. Prop positions, the mute shutter and the recorder's stop switch can be adjusted there for a different drawing or mix.

Use the `sheet` command in place of `still` to review twelve compositions together.
