"""Pillow adapter for explicit local learning scene modules."""

from pathlib import Path
import json
import runpy
import sys


def main(data, scene):
    from PIL import ImageDraw, ImageFont

    plan = json.loads(Path(data).read_text(encoding="utf-8"))
    images = runpy.run_path(scene)["frames"](plan)

    def face(size):
        for name in ("Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default(size)

    labels = {s["id"]: s.get("label", s["id"]) for s in plan["sources"]}
    cue = frame = 0
    for beat, count in zip(plan["beats"], plan["beat_frames"], strict=True):
        for _ in range(count):
            img = next(images)
            if img.mode != "RGB" or img.size != (1080, 1920):
                raise ValueError("Expected a 1080x1920 RGB frame")
            while frame >= plan["cues"][cue]["end"]:
                cue += 1
            d = ImageDraw.Draw(img)
            for text, y, size in [
                (plan["cues"][cue]["text"], 1480, 88),
                ("Animation   ·   " + labels[beat["source"]], 1592, 32),
            ]:
                font = face(size)
                if d.textlength(text, font=font) > 890:
                    font = face(max(1, int(size * 890 / d.textlength(text, font=font))))
                d.text(
                    (515, y),
                    text,
                    anchor="mm",
                    font=font,
                    fill="white",
                    stroke_width=size // 11,
                    stroke_fill="#090c14",
                )
            sys.stdout.buffer.write(img.tobytes())
            frame += 1
    if next(images, None) is not None:
        raise ValueError("Scene produced extra frames")


if __name__ == "__main__":
    main(*sys.argv[1:])
