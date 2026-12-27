"""The photo of the stand in a window. The original stays private: python tools/photos.py STAND.jpg

Labels with numbers, marks of companies and the telephone with the names of the devices are blurred, metadata is not copied.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools/style"))
import okna as o  # noqa: E402
from okna import Box  # noqa: E402
from ostre import Ostry  # noqa: E402

SMALL = [[(214, 556), (262, 532), (336, 650), (292, 692), (226, 664)], [(338, 440), (398, 398), (446, 506), (384, 552)], [(284, 534), (344, 502), (388, 574), (334, 612), (292, 604)],
         [(704, 438), (740, 438), (740, 504), (704, 504)], [(424, 0), (482, 0), (468, 28), (424, 18)], [(966, 148), (1034, 156), (1030, 174), (964, 166)]]
SCREEN = [(492, 226), (778, 262), (762, 400), (484, 350)]
NAMES = [("lamp, Zigbee", 322, 118, 372, 178), ("telephone with the scenes", 640, 150, 640, 236), ("bridge, Zigbee to Wi-Fi", 850, 560, 772, 486), ("relay with two channels, Wi-Fi", 560, 640, 372, 566)]


def blurred(im, polygons, r):
    m = Image.new("L", im.size)
    for p in polygons:
        ImageDraw.Draw(m).polygon(p, fill=255)
    return Image.composite(im.filter(ImageFilter.GaussianBlur(r)), im, m.filter(ImageFilter.GaussianBlur(1.5)))


def stand(path) -> Image.Image:
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    return blurred(blurred(im, SMALL, 7), [SCREEN], 9).crop((0, 0, 1140, 720))


def window(im: Image.Image, path):
    k = 1.42
    w, h = 810, 512
    s = Ostry(w + 30, h + 72, o.TEAL)
    c = s.window(8, 8, w + 14, h + 56, "stand.jpg, laboratory 5, 14 December 2026", "camera_photo", status=["no radio frame was recorded in class", "labels and the telephone are blurred"])
    b = Box(c.x + 3, c.y + 2, w, h)
    s.foto(b, im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS).crop((0, 0, 2 * w, 2 * h)))
    for text, x, y, to_x, to_y in NAMES:
        x, y, to_x, to_y = (round(v * k / 2) for v in (x, y, to_x, to_y))
        x, to_x, y, to_y = x + b.x, to_x + b.x, y + b.y, to_y + b.y
        wide = s.width(text, "leadb") + 18
        left = min(max(b.x + 4, x - wide // 2), b.r - wide - 4)
        s.d.line([(left + wide // 2, y), (to_x, to_y)], fill=o.BLACK, width=3)
        s.d.line([(left + wide // 2, y), (to_x, to_y)], fill=(255, 255, 160), width=1)
        s.d.rectangle([left, y - 11, left + wide, y + 11], fill=(255, 255, 225), outline=o.BLACK)
        s.text(left + 7, y - 8, text, "leadb")
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(s.gotowa()).save(path, quality=88)


if __name__ == "__main__":
    window(stand(sys.argv[1]), ROOT / "docs/assets/stand.jpg")
