"""A small ray tracer for the flat of the films: boxes and balls, seen from above at an angle, inner walls cut open.

It returns one picture of light for every lamp. A frame of a film is then only a sum: how strong each lamp shines, in which colour.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numba import njit

S2, SIN, COS = 0.70710678, 0.5, 0.86602540          # the camera looks down at 30 degrees, from the corner with large x and y
CUT, FULL = 0.95, 2.45                              # height of the inner walls that are drawn, and of those that stop the light
PLAIN, CHECK, PLANKS, STRIPES, SCREEN, BREAD, WINDOW, FACE = range(8)


@njit(cache=True)
def _texture(kind, size, a, b, x, y, z, out):
    pick = 0.0
    if kind == CHECK:
        pick = float((int(np.floor(x / size)) + int(np.floor(y / size))) % 2)
    elif kind == PLANKS:
        row = int(np.floor(y / size))
        seam = (y / size - row) < 0.07 or abs((x + 0.77 * row) % 1.6) < 0.02
        pick = 1.0 if seam else 0.25 * ((row * 7919) % 5) / 4
    elif kind == STRIPES:
        pick = float(int(np.floor(x / size)) % 2)
    elif kind == SCREEN:
        pick = float(int(np.floor(z / size)) % 2) * 0.35
    elif kind == BREAD:
        n = np.sin(x * 91.7 + 1.3) * np.sin(y * 87.1 + 0.4) + np.sin(x * 53.1 + y * 61.7)
        pick = 1.0 if n > 0.75 else 0.0
    elif kind == WINDOW:
        pick = 1.0 if (np.sin(x * 57.3 + z * 91.1) * np.sin(z * 71.7 - x * 23.0)) > 0.93 else 0.0
    for c in range(3):
        out[c] = a[c] + (b[c] - a[c]) * pick


@njit(cache=True)
def _box(p, inv, b, near):
    """Distance along the ray to the box, or 1e9. near: only hits beyond this distance count."""
    t0, t1 = -1e9, 1e9
    for k in range(3):
        u, v = (b[k] - p[k]) * inv[k], (b[k + 3] - p[k]) * inv[k]
        if u > v:
            u, v = v, u
        t0, t1 = max(t0, u), min(t1, v)
    return t0 if t0 <= t1 and t0 > near else 1e9


@njit(cache=True)
def _blocked(p, d, boxes):
    """Is anything between the point and the lamp? d is the whole way."""
    for i in range(len(boxes)):
        t0, t1 = 0.0, 1.0
        b = boxes[i]
        for k in range(3):
            if abs(d[k]) < 1e-9:
                if p[k] <= b[k] or p[k] >= b[k + 3]:
                    t1 = -1.0
                    break
                continue
            u, v = (b[k] - p[k]) / d[k], (b[k + 3] - p[k]) / d[k]
            if u > v:
                u, v = v, u
            t0, t1 = max(t0, u), min(t1, v)
            if t0 >= t1:
                break
        if t0 < t1:
            return True
    return False


@njit(cache=True)
def _render(boxes, bmat, balls, cmat, stop, lamps, kind, size, colour, second, glow, x0, y0, w, h, k, ox, oy, ss, soft):
    nl = len(lamps)
    out = np.zeros((nl + 1, h, w, 3), np.float32)
    f = np.array([-COS * S2, -COS * S2, -SIN])
    inv = 1 / f
    p, q, n, d, tex = np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3), np.zeros(3)
    for j in range(h):
        for i in range(w):
            for sub in range(ss * ss):
                sx = (x0 + i + (sub % ss + 0.5) / ss - ox) / k
                sy = -(y0 + j + (sub // ss + 0.5) / ss - oy) / k
                p[0] = sx * S2 - sy * S2 * SIN - f[0] * 40
                p[1] = -sx * S2 - sy * S2 * SIN - f[1] * 40
                p[2] = sy * COS - f[2] * 40
                best, hit = 1e9, -1
                for b in range(len(boxes)):
                    t = _box(p, inv, boxes[b], 0.0)
                    if t < best:
                        best, hit = t, b
                for b in range(len(balls)):
                    c = balls[b]
                    m = (p[0] - c[0]) * f[0] + (p[1] - c[1]) * f[1] + (p[2] - c[2]) * f[2]
                    r2 = (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2 - m * m
                    if r2 < c[3] ** 2:
                        t = -m - np.sqrt(c[3] ** 2 - r2)
                        if t < best:
                            best, hit = t, 100000 + b
                if hit < 0:
                    continue
                for c in range(3):
                    q[c] = p[c] + best * f[c]
                    n[c] = 0.0
                if hit >= 100000:
                    b = hit - 100000
                    mat = cmat[b]
                    for c in range(3):
                        n[c] = (q[c] - balls[b, c]) / balls[b, 3]
                else:
                    mat = bmat[hit]
                    b = boxes[hit]
                    if abs(q[2] - b[5]) < 1e-6:
                        n[2] = 1.0
                    elif abs(q[0] - b[3]) < 1e-6:
                        n[0] = 1.0
                    else:
                        n[1] = 1.0
                _texture(kind[mat], size[mat], colour[mat], second[mat], q[0], q[1], q[2], tex)
                g = glow[mat]
                if g >= 0:                                  # the bulb itself: only its own lamp makes it bright
                    edge = 0.55 + 0.45 * abs(n[0] * f[0] + n[1] * f[1] + n[2] * f[2])
                    for c in range(3):
                        out[g + 1, j, i, c] += 2.2 * edge
                        out[0, j, i, c] += 0.16 * edge * tex[c]
                    continue
                if g == -2:                                 # shines by itself: screens, windows, cut faces of walls
                    for c in range(3):
                        out[0, j, i, c] += tex[c]
                    continue
                shade = 0.62 + 0.38 * n[2] + 0.12 * n[0]
                out[0, j, i, 0] += 0.105 * shade * tex[0]
                out[0, j, i, 1] += 0.125 * shade * tex[1]
                out[0, j, i, 2] += 0.215 * shade * tex[2]
                for c in range(3):
                    q[c] += n[c] * 1e-3
                for u in range(nl):
                    near = (lamps[u, 0] - q[0]) ** 2 + (lamps[u, 1] - q[1]) ** 2 + (lamps[u, 2] - q[2]) ** 2
                    if near > 90:
                        continue
                    got = 0.0
                    for s in range(soft):
                        a = 2.399963 * (s + 0.5 * ((i + j) % 2))
                        r = 0.16 * np.sqrt((s + 0.5) / soft)
                        d[0] = lamps[u, 0] + r * np.cos(a) - q[0]
                        d[1] = lamps[u, 1] + r * np.sin(a) - q[1]
                        d[2] = lamps[u, 2] - q[2]
                        dd = d[0] ** 2 + d[1] ** 2 + d[2] ** 2
                        cosine = (n[0] * d[0] + n[1] * d[1] + n[2] * d[2]) / np.sqrt(dd)
                        if cosine > 0 and not _blocked(q, d, stop):
                            got += cosine / (0.35 + dd)
                    got = got / soft * lamps[u, 3]
                    for c in range(3):
                        out[u + 1, j, i, c] += got * tex[c]
    return out / (ss * ss)


@dataclass
class Scene:
    """Boxes (x0, y0, z0, x1, y1, z1), balls (x, y, z, r) and lamps (x, y, z, strength)."""

    boxes: list = field(default_factory=list)
    balls: list = field(default_factory=list)
    stop: list = field(default_factory=list)
    lamps: list = field(default_factory=list)
    mats: list = field(default_factory=list)

    def mat(self, colour, kind=PLAIN, size=1.0, second=(0, 0, 0), glow=-1) -> int:
        m = (tuple(c / 255 for c in colour), kind, size, tuple(c / 255 for c in second), glow)
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def box(self, x0, y0, z0, x1, y1, z1, colour, light=True, **m):
        self.boxes.append(((x0, y0, z0, x1, y1, z1), self.mat(colour, **m)))
        if light:
            self.stop.append((x0, y0, z0, x1, y1, z1))

    def ball(self, x, y, z, r, colour, **m):
        self.balls.append(((x, y, z, r), self.mat(colour, **m)))

    def lamp(self, x, y, z=2.15, strength=1.0, r=0.17):
        """A bulb on a cable. Its number is its place in the list of lamps."""
        self.lamps.append((x, y, z, strength))
        self.ball(x, y, z, r, (235, 235, 225), glow=len(self.lamps) - 1)
        self.box(x - .05, y - .05, z + r - .02, x + .05, y + .05, z + r + .12, (60, 60, 60), light=False)
        self.box(x - .012, y - .012, z + r + .12, x + .012, y + .012, 2.9, (30, 30, 30), light=False)

    def render(self, view: View, region=None, more: Scene | None = None, ss=2, soft=6) -> np.ndarray:
        """Light pictures (lamps + 1, height, width, 3). Number 0 is the light of the night. more: people."""
        x0, y0, w, h = region or (0, 0, view.w, view.h)
        boxes, balls = self.boxes + (more.boxes if more else []), self.balls + (more.balls if more else [])
        mats = list(self.mats)
        if more:
            shift = len(mats)
            mats += more.mats
            boxes = self.boxes + [(b, m + shift) for b, m in more.boxes]
            balls = self.balls + [(b, m + shift) for b, m in more.balls]
        ix = np.int64
        return _render(np.array([b for b, _ in boxes], float), np.array([m for _, m in boxes], ix), np.array([b for b, _ in balls], float).reshape(-1, 4),
                       np.array([m for _, m in balls], ix), np.array(self.stop + (more.stop if more else []), float), np.array(self.lamps, float),
                       np.array([m[1] for m in mats], ix), np.array([m[2] for m in mats], float), np.array([m[0] for m in mats], float) ** 2.2,
                       np.array([m[3] for m in mats], float) ** 2.2, np.array([m[4] for m in mats], ix), x0, y0, w, h, view.k, view.ox, view.oy, ss, soft)


@dataclass(frozen=True)
class View:
    """w, h in pixels, k pixels for one metre, ox and oy: the pixel of the point 0, 0, 0."""

    w: int
    h: int
    k: float
    ox: float
    oy: float

    def at(self, x, y, z=0.0) -> tuple[float, float]:
        return self.ox + self.k * (x - y) * S2, self.oy + self.k * ((x + y) * S2 * SIN - z * COS)

    def around(self, x, y, r=0.75, top=1.95) -> tuple[int, int, int, int]:
        """Region of the picture that holds a person."""
        a, b = self.at(x, y)
        x0, x1 = max(0, int(a - r * self.k)), min(self.w, int(a + r * self.k))
        y0, y1 = max(0, int(b - top * COS * self.k - 0.1 * self.k)), min(self.h, int(b + 0.5 * self.k))
        return x0, y0, x1 - x0, y1 - y0


def sum_of_light(pictures: np.ndarray, colours) -> np.ndarray:
    """uint8 picture for lamps with these colours, (r, g, b) from 0 to about 1.5, or None when a lamp is off."""
    img = pictures[0].copy()
    for p, c in zip(pictures[1:], colours, strict=True):
        if c is not None:
            img += p * np.asarray(c, np.float32)
    img = img * 1.9
    return (255 * (img / (1 + 0.32 * img)).clip(0, 1) ** (1 / 2.2)).astype(np.uint8)


def wall(s: Scene, x0, y0, x1, y1, doors=(), far=False, near=False):
    """An inner or outer wall along x or y. The light is stopped by the full height, drawn is the cut one."""
    t, along_x = 0.06, y0 == y1
    a, b = (x0, x1) if along_x else (y0, y1)
    pieces, at = [], a
    for d0, d1 in doors:
        pieces.append((at, d0))
        at = d1
    pieces.append((at, b))
    top = FULL if far else 0.12 if near else CUT
    for u, v in pieces:
        c = (u - (t if u == a else 0), y0 - t, v + (t if v == b else 0), y0 + t) if along_x else (x0 - t, u - (t if u == a else 0), x0 + t, v + (t if v == b else 0))
        s.box(c[0], c[1], 0, c[2], c[3], top, (226, 222, 208), light=False)
        s.box(c[0], c[1], top, c[2], c[3], top + 0.012, (38, 40, 58), light=False, glow=-2)
        s.stop.append((c[0], c[1], 0, c[2], c[3], FULL + 0.3))


def flat(kitchen_lamp=True) -> Scene:
    """The flat of beelab.flat.example() with furniture. Lamps: 0 hall, 1 bedroom, 2 kitchen, 3 an ordinary one in the living room, 4 screen in the study."""
    s = Scene()
    b = s.box
    for x0, y0, x1, y1, c, m in ((0, 0, 4, 4.2, (196, 178, 158), {}), (4, 0, 7, 4.2, (206, 158, 104), dict(kind=PLANKS, size=.28, second=(140, 96, 58))),
                                 (7, 0, 12, 4.2, (190, 140, 92), dict(kind=PLANKS, size=.28, second=(122, 82, 50))), (0, 4.2, 4, 7.6, (232, 238, 240), dict(kind=CHECK, size=.4, second=(120, 176, 180))),
                                 (4, 4.2, 7.6, 7.6, (238, 232, 214), dict(kind=CHECK, size=.45, second=(96, 90, 92))), (7.6, 4.2, 12, 7.6, (126, 150, 118), {})):
        b(x0, y0, -.12, x1, y1, 0, c, light=False, **m)
    b(-.08, -.08, -.3, 12.08, 7.68, -.005, (70, 70, 84), light=False)
    wall(s, 0, 0, 12, 0, far=True)
    wall(s, 0, 0, 0, 7.6, far=True)
    wall(s, 12, 0, 12, 7.6, near=True)
    wall(s, 0, 7.6, 12, 7.6, near=True)
    wall(s, 4, 0, 4, 4.2, doors=[(2.75, 3.65)])
    wall(s, 7, 0, 7, 4.2, doors=[(2.5, 3.5)])
    wall(s, 4, 4.2, 4, 7.6)
    wall(s, 7.6, 4.2, 7.6, 7.6, doors=[(5.7, 6.6)])
    wall(s, 0, 4.2, 12, 4.2, doors=[(.7, 1.5), (5.5, 6.4)])
    wood, dark, white = (150, 100, 60), (92, 60, 38), (236, 236, 232)
    # bedroom
    b(.08, 1.15, 0, 2.35, 2.75, .3, wood)
    b(.12, 1.2, .3, 2.3, 2.7, .5, white)
    b(.85, 1.17, .5, 2.33, 2.73, .56, (44, 84, 160), kind=STRIPES, size=.22, second=(92, 140, 208))
    b(.2, 1.35, .5, .68, 2.55, .64, white)
    b(.06, 1.1, 0, .14, 2.8, .95, dark)
    b(.08, .45, 0, .6, .95, .5, wood)
    b(1.0, .07, 0, 2.45, .62, 2.0, (168, 122, 78))
    b(1.71, .62, .1, 1.74, .63, 1.95, dark, light=False)
    b(2.5, 1.3, .0, 3.6, 2.6, .02, (150, 60, 60), light=False, kind=STRIPES, size=.16, second=(214, 170, 90))
    b(3.19, .06, 1.12, 3.41, .1, 1.34, (250, 250, 250), light=False)
    b(3.25, .1, 1.18, 3.35, .12, 1.28, (242, 178, 51), light=False)
    # hall
    b(4.35, .06, 0, 5.25, .09, 2.05, (128, 70, 44), light=False)
    b(5.1, .09, .95, 5.17, .14, 1.05, (242, 200, 80), light=False)
    b(4.35, .35, 0, 5.25, .95, .02, (96, 96, 110), light=False)
    b(5.8, .06, 1.08, 6.0, .1, 1.28, white, light=False)
    b(5.86, .1, 1.12, 5.94, .125, 1.24, (200, 40, 40), light=False)
    b(6.3, .08, 0, 6.92, .42, .5, wood)
    b(6.4, .1, .5, 6.6, .34, .62, (170, 40, 40), light=False)
    b(6.66, .1, .5, 6.86, .34, .62, (40, 60, 120), light=False)
    # living room
    b(8.3, .08, 0, 10.2, .55, .42, dark)
    b(8.55, .2, .5, 9.95, .3, 1.3, (20, 20, 24))
    b(8.6, .3, .55, 9.9, .305, 1.25, (24, 70, 120), light=False, kind=SCREEN, size=.05, second=(60, 130, 190), glow=-2)
    b(10.55, .08, 0, 11.35, .6, .8, wood)
    b(10.72, .2, .8, 11.1, .52, .9, white)
    b(10.86, .52, .84, 10.96, .525, .87, (60, 200, 255), light=False, glow=-2)
    b(8.2, 2.35, 0, 10.5, 3.2, .4, (60, 110, 110))
    b(8.2, 2.98, .4, 10.5, 3.2, .8, (52, 96, 98))
    b(8.05, 2.35, 0, 8.25, 3.2, .58, (52, 96, 98))
    b(10.45, 2.35, 0, 10.65, 3.2, .58, (52, 96, 98))
    b(8.3, 1.0, 0, 10.3, 2.15, .02, (170, 60, 60), light=False, kind=STRIPES, size=.2, second=(230, 190, 110))
    capybara(s, 9.2, 1.5)
    b(11.35, 1.5, 0, 11.75, 1.9, .35, (150, 84, 50))
    for dx, dy, z in ((0, 0, .9), (.12, .1, .75), (-.1, .06, .7), (.03, -.12, .8)):
        s.ball(11.55 + dx, 1.7 + dy, z, .2, (60, 130, 60))
    # bathroom
    b(.1, 5.0, 0, .95, 6.9, .5, white)
    b(.2, 5.1, .5, .85, 6.8, .505, (90, 170, 210), light=False)
    b(2.4, 4.3, 0, 3.2, 4.75, .8, white)
    b(2.55, 4.35, .8, 3.05, 4.65, .81, (150, 200, 220), light=False)
    b(3.4, 5.6, 0, 3.92, 6.15, .42, white)
    b(3.72, 5.6, .42, 3.92, 6.15, .85, white)
    s.ball(.55, 6.3, .56, .11, (250, 210, 40))
    s.ball(.55, 6.2, .68, .07, (250, 210, 40))
    # kitchen
    b(4.08, 4.95, 0, 4.7, 7.4, .85, (214, 206, 190))
    b(4.06, 4.95, .85, 4.74, 7.4, .9, (70, 74, 84))
    b(4.08, 4.3, 0, 4.72, 4.9, 1.75, white)
    b(4.2, 6.1, .9, 4.6, 6.6, .905, (20, 20, 24), light=False)
    b(5.25, 5.35, .68, 6.45, 6.45, .74, (200, 150, 96))
    for x, y in ((5.32, 5.42), (6.33, 5.42), (5.32, 6.33), (6.33, 6.33)):
        b(x, y, 0, x + .06, y + .06, .68, dark)
    b(5.62, 5.68, .74, 6.08, 6.14, .78, (214, 150, 62), light=False, kind=BREAD, size=1, second=(255, 244, 214))
    # study
    b(8.7, 4.28, .68, 10.6, 4.95, .74, wood)
    b(8.75, 4.3, 0, 9.2, 4.9, .68, dark)
    b(10.5, 4.3, 0, 10.56, 4.9, .68, dark)
    b(9.5, 4.32, .74, 10.1, 4.72, 1.2, (206, 200, 184))
    b(9.56, 4.72, .8, 10.04, 4.725, 1.15, (0, 128, 128), light=False, kind=SCREEN, size=.06, second=(192, 192, 192), glow=-2)
    b(9.5, 4.76, .74, 10.1, 4.92, .77, (206, 200, 184), light=False)
    b(9.55, 5.3, .42, 10.05, 5.8, .48, (40, 40, 48))
    b(9.55, 5.76, .48, 10.05, 5.82, 1.0, (40, 40, 48))
    b(9.77, 5.52, 0, 9.83, 5.58, .42, (90, 90, 90))
    b(11.0, 4.3, 0, 11.9, 4.6, 1.9, dark)
    for i in range(4):
        for j in range(6):
            c = [(200, 60, 50), (50, 90, 170), (230, 190, 80), (70, 140, 90), (220, 220, 210)][(i * 7 + j * 3) % 5]
            b(11.06 + .13 * j, 4.6, .2 + .43 * i, 11.16 + .13 * j, 4.64, .5 + .43 * i, c, light=False)
    s.lamp(5.5, 1.9)
    s.lamp(1.9, 2.1)
    s.lamp(5.8, 5.9, strength=1.0 if kitchen_lamp else .85)
    s.lamp(7.45, .5, 1.55, .5, .15)
    b(7.43, .48, 0, 7.47, .52, 1.4, (60, 60, 60), light=False)
    s.lamps.append((9.8, 5.1, 1.05, .35))
    return s


def capybara(s: Scene, x, y, c=(158, 108, 66)):
    s.box(x - .34, y - .17, .12, x + .3, y + .17, .46, c)
    s.box(x + .22, y - .12, .3, x + .56, y + .12, .56, (170, 118, 74))
    s.box(x + .52, y - .1, .32, x + .6, y + .1, .48, (110, 72, 44), light=False)
    s.box(x + .22, y - .12, .56, x + .28, y - .04, .62, (110, 72, 44), light=False)
    s.box(x + .22, y + .04, .56, x + .28, y + .12, .62, (110, 72, 44), light=False)
    s.box(x + .36, y + .12, .46, x + .4, y + .125, .5, (10, 10, 10), light=False)
    for dx, dy in ((-.3, -.15), (.16, -.15), (-.3, .07), (.16, .07)):
        s.box(x + dx, y + dy, 0, x + dx + .1, y + dy + .08, .14, (120, 80, 48))
    s.box(x + .3, y - .06, .56, x + .42, y + .06, .66, (250, 140, 30), light=False)       # an orange on its head


def person(x, y, facing=3, step=0.0, arm=0.0, shirt=(200, 60, 50), hair=(70, 44, 28), trousers=(44, 56, 96)) -> Scene:
    """A figure made of boxes. facing: 0 +x, 1 +y, 2 -x, 3 -y. step: -1 to 1, swing of the legs. arm: 0 down, 1 at the switch."""
    s = Scene()
    fx, fy = ((1, 0), (0, 1), (-1, 0), (0, -1))[facing]

    def part(side, ahead, z, wide, deep, tall, colour):
        """side: to the right of the person, ahead: forward, both to the middle of the part."""
        cx, cy = x + ahead * fx - side * fy, y + ahead * fy + side * fx
        hx, hy = abs(wide * fy) / 2 + abs(deep * fx) / 2, abs(wide * fx) / 2 + abs(deep * fy) / 2
        s.box(cx - hx, cy - hy, z, cx + hx, cy + hy, z + tall, colour)

    swing = .16 * step
    part(.1, swing, .07, .15, .17, .7, trousers)
    part(-.1, -swing, .07, .15, .17, .7, trousers)
    part(.1, swing + .03, 0, .15, .25, .08, (40, 32, 30))
    part(-.1, -swing + .03, 0, .15, .25, .08, (40, 32, 30))
    part(0, 0, .77, .42, .24, .58, shirt)
    part(-.26, -swing * .8, .8, .1, .13, .53, shirt)
    if arm > 0:
        part(.24, .1 + .14 * arm, 1.12, .1, .2 + .34 * arm, .11, shirt)
        part(.24, .28 + .3 * arm, 1.13, .09, .1, .09, (232, 184, 150))
    else:
        part(.26, swing * .8, .8, .1, .13, .53, shirt)
    part(0, .01, 1.36, .25, .25, .25, (232, 184, 150))
    part(0, -.02, 1.53, .28, .28, .12, hair)
    part(0, -.12, 1.4, .27, .06, .16, hair)
    return s
