"""Films of the README: python tools/films.py banner heal help frame

Every message, time and repeat in them comes from beelab, only the speed is changed. Light and furniture are drawn by tools/room.py.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tools/style")]
import okna as o  # noqa: E402
from okna import Box  # noqa: E402
from ostre import Ostry  # noqa: E402
from room import View, flat, person, sum_of_light  # noqa: E402

from beelab.flat import example  # noqa: E402
from beelab.frames import Command, Security, build, explain  # noqa: E402
from beelab.network import Habits, Net  # noqa: E402
from beelab.study import PAUSE_MS, sockets  # noqa: E402

ASSETS, BUILD = ROOT / "docs/assets", ROOT / "build"
SEED = 4
NIGHT, YELLOW, PALE = (13, 18, 46), (255, 222, 90), (255, 255, 225)
WARM, BLUE = (1.35, 1.03, .62), (.13, .40, 1.9)
KITCHEN, LIVING, STUDY = (.85, .66, .4), (.85, .66, .4), (.2, .5, .55)
PLACE = {"hall lamp": (5.5, 1.9, 2.15), "bedroom lamp": (1.9, 2.1, 2.15), "kitchen lamp": (5.8, 5.9, 2.15), "button": (3.3, .11, 1.23), "bridge": (10.9, .36, .88), "socket 1": (1.2, 4.0, .45)}
SHORT = {"hall lamp": "hall", "bedroom lamp": "bedroom", "kitchen lamp": "kitchen", "socket 1": "socket"}


class Film:
    """Frames go one by one to an mp4 for the release and to PNG files, from which img2webp makes the picture for the README."""

    def __init__(self, name: str, fps: float = 12.5):
        self.name, self.ms, self.fps = name, round(1000 / fps), fps
        self.dir = BUILD / name
        shutil.rmtree(self.dir, ignore_errors=True)
        self.dir.mkdir(parents=True)
        self.files, self.mp4, self.last = [], None, b""

    def add(self, frame: np.ndarray, times: int = 1):
        if self.mp4 is None:
            h, w = frame.shape[:2]
            self.mp4 = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(self.fps), "-i", "-", "-threads", "1", "-c:v", "libx264",
                                         "-crf", "17", "-preset", "fast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-map_metadata", "-1", str(BUILD / f"{self.name}.mp4")], stdin=subprocess.PIPE)
        raw = frame.tobytes()
        self.mp4.stdin.write(raw * times)
        if raw == self.last:
            self.files[-1][1] += times * self.ms
            return
        self.last = raw
        path = self.dir / f"{len(self.files):04}.png"
        Image.fromarray(frame).save(path, compress_level=1)
        self.files.append([path, times * self.ms])

    def close(self, quality: int = 74):
        self.mp4.stdin.close()
        self.mp4.wait()
        out = ASSETS / f"{self.name}.webp"
        words = ["img2webp", "-loop", "0", "-kmin", "9", "-kmax", "60"]
        for path, ms in self.files:
            words += ["-lossy", "-q", str(quality), "-m", "4", "-d", str(ms), str(path)]
        subprocess.run([*words, "-o", str(out)], check=True, capture_output=True)
        print(f"{self.name}: {len(self.files)} pictures, {sum(ms for _, ms in self.files) / 1000:.1f} s, webp {out.stat().st_size / 1e6:.2f} MB, mp4 {(BUILD / f'{self.name}.mp4').stat().st_size / 1e6:.2f} MB")


class Stage:
    """The flat in a picture of w x h units, with lamps that can shine in any colour, and with people."""

    def __init__(self, w: int, h: int, k: float, top: float, soft: int = 6):
        self.w, self.h = w, h
        self.view = View(2 * w, 2 * h, k, w - (12 - 7.6) * .70710678 * k / 2, top)
        self.scene, self.soft = flat(), soft
        BUILD.mkdir(exist_ok=True)
        file = BUILD / f"light_{w}_{h}_{k:g}_{top:g}_{soft}.npy"
        if not file.exists():
            np.save(file, self.scene.render(self.view, ss=2, soft=soft).astype(np.float16))
        self.light = np.load(file).astype(np.float32)
        self.sky = self.light[0].sum(-1) == 0
        yy, xx = np.mgrid[0:2 * h, 0:2 * w]
        self.halo = []
        for x, y, z, _ in self.scene.lamps[:4]:
            a, b = self.view.at(x, y, z)
            r = np.hypot(xx - a, yy - b) / k
            self.halo.append((.55 * np.exp(-(r / .22) ** 2) + .22 * np.exp(-(r / .6) ** 2))[..., None].astype(np.float32))
        self.still = lru_cache(12)(self._still)
        self.figure = lru_cache(64)(self._figure)

    def at(self, name: str) -> tuple[float, float]:
        a, b = self.view.at(*PLACE[name])
        return a / 2, b / 2

    def _still(self, colours):
        im = sum_of_light(self.light, colours)
        im[self.sky] = NIGHT
        return im

    def _figure(self, who):
        x, y, facing, step, arm, look = who
        region = self.view.around(x, y)
        clothes = {"red": {}, "green": dict(shirt=(60, 150, 84), hair=(24, 24, 26), trousers=(90, 80, 66))}[look]
        return region, self.scene.render(self.view, region, person(x, y, facing, step, arm, **clothes), ss=2, soft=self.soft)

    def picture(self, colours, people=()) -> Image.Image:
        colours = tuple(None if c is None or max(c) < .02 else tuple(round(float(v), 3) for v in c) for c in colours)
        im = self.still(colours).copy()
        for who in people:
            (x, y, w, h), light = self.figure(who)
            part = sum_of_light(light, colours)
            part[light[0].sum(-1) == 0] = NIGHT
            im[y:y + h, x:x + w] = part
        glow = im.astype(np.float32)
        for halo, c in zip(self.halo, colours, strict=False):
            if c is not None:
                glow += halo * 255 * np.minimum(np.asarray(c, np.float32), 1.0)
        return Image.fromarray(glow.clip(0, 255).astype(np.uint8))


# small pixel drawings on top of the picture --------------------------------------------------------------------------
def letter(s, x, y, big=True):
    x, y = round(x), round(y)
    if big:
        s.d.rectangle([x - 11, y - 8, x + 11, y + 7], fill=(255, 250, 214), outline=o.BLACK)
        s.d.line([(x - 10, y - 7), (x, y + 1), (x + 10, y - 7)], fill=o.BLACK)
        s.d.rectangle([x + 6, y + 2, x + 8, y + 4], fill=o.RED)
    else:
        s.d.rectangle([x - 6, y - 4, x + 6, y + 4], fill=(255, 250, 214), outline=o.BLACK)
        s.d.line([(x - 5, y - 3), (x, y + 1), (x + 5, y - 3)], fill=o.BLACK)


def cross(s, x, y, r=8):
    x, y = round(x), round(y)
    for w, c in ((7, o.BLACK), (5, o.WHITE), (3, o.RED)):
        s.d.line([(x - r, y - r), (x + r, y + r)], fill=c, width=w)
        s.d.line([(x - r, y + r), (x + r, y - r)], fill=c, width=w)


def dots(s, a, b, colour, part=1.0, gap=7, size=1):
    n = max(1, int(np.hypot(b[0] - a[0], b[1] - a[1]) / gap))
    for i in range(int(n * part) + 1):
        x, y = a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n
        s.d.rectangle([round(x) - size, round(y) - size, round(x) + size, round(y) + size], fill=colour, outline=o.BLACK if size > 1 else None)


def ring(s, at, r, colour, box, width=2):
    """A flat circle around a sender, cut at the edge of the picture."""
    if r <= 3:
        return
    n = max(24, int(r))
    points = [(at[0] + r * np.cos(6.2832 * i / n), at[1] + r / 2 * np.sin(6.2832 * i / n)) for i in range(n + 1)]
    inside = [box.x + 1 < x < box.r - 2 and box.y + 1 < y < box.b - 2 for x, y in points]
    for i in range(n):
        if inside[i] and inside[i + 1]:
            s.d.line([tuple(map(round, points[i])), tuple(map(round, points[i + 1]))], fill=colour, width=width)


def tag(s, x, y, text, on=True, f="small"):
    w = s.width(text, f) + 8
    x, y = round(x - w / 2), round(y)
    s.d.rectangle([x, y, x + w, y + 14], fill=PALE if on else (150, 150, 158), outline=o.BLACK)
    s.text(x + 5, y + 1, text, f)


# the film of the network ---------------------------------------------------------------------------------------------
class Story:
    W, H = 840, 478
    PIC = Box(14, 34, 566, 352)

    def __init__(self):
        self.film, self.stage = Film("heal"), Stage(self.PIC.w, self.PIC.h, 75, 182)
        self.colour = {"hall lamp": WARM, "bedroom lamp": None, "kitchen lamp": KITCHEN}
        self.people = {"red": (3.3, .62, 3, 0.0, 0.0)}
        self.log: list[list] = []
        self.caption, self.clock, self.note, self.way = "", 0.0, "", []
        self.dead = set()

    def at(self, name):
        x, y = self.stage.at(name)
        return x + self.PIC.x, y + self.PIC.y

    def draw(self, times=1, letters=(), crosses=(), rings=(), trails=()):
        s = Ostry(self.W, self.H, o.TEAL)
        c = s.window(8, 8, 580, 402, "flat.exe, a night in the simulation", "house", status=["1 flat, walls of concrete", "slow motion: 1 ms of radio takes up to 0.3 s"])
        colours = [self.colour["hall lamp"], self.colour["bedroom lamp"], self.colour["kitchen lamp"], LIVING, STUDY]
        p = Box(c.x + 3, c.y + 1, self.PIC.w, self.PIC.h)
        self.PIC = p
        s.foto(p, self.stage.picture(colours, [(*w, look) for look, w in self.people.items()]))
        for a, b in zip(self.way, self.way[1:], strict=False):
            dots(s, self.at(a), self.at(b), o.GREEN, size=1)
        for a, b, part, col in trails:
            dots(s, self.at(a), self.at(b), col, part)
        for name, r, col in rings:
            for q in (r, r - 16, r - 32):
                ring(s, self.at(name), q, col, p)
        for name, dx, dy in (("bedroom lamp", 0, -46), ("kitchen lamp", 0, -46), ("bridge", 0, 12), ("button", -42, -38)):
            x, y = self.at(name)
            tag(s, x + dx, y + dy, name)
        x, y = self.at("hall lamp")
        text = "hall lamp, no power" if "hall lamp" in self.dead else "hall lamp"
        tag(s, x + 14 + s.width(text, "small") / 2, y - 16, text, "hall lamp" not in self.dead)
        for x, y in letters:
            letter(s, x, y)
        for x, y in crosses:
            cross(s, x, y)
        self.side(s)
        b = Box(8, 418, 824, 52)
        s.raised(b)
        s.sunken(b.pad(4), PALE)
        s.text(b.x + 16, b.y + 15, self.caption, "h2", size=20)
        self.film.add(s.gotowa(), times)

    def side(self, s):
        c = s.window(596, 8, 236, 276, "radio.log", "term", active=False)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.sunken(b, o.BLACK)
        for i, (text, col) in enumerate(self.log[-15:]):
            s.text(b.x + 6, b.y + 4 + 16 * i, text, "term", col)
        c = s.window(596, 292, 236, 118, "clock.exe", "clock", active=False)
        b = Box(c.x + 1, c.y + 1, c.w - 2, c.h - 2)
        s.sunken(b, o.BLACK)
        big = f"{self.clock:.0f}"
        s.text(b.r - 58, b.y + 6, big, "term", o.GREEN, 64, anchor="ra")
        s.text(b.r - 52, b.y + 30, "ms", "term2", o.GREEN)
        s.text(b.x + 8, b.y + 66, self.note, "term", YELLOW)

    # steps
    def hold(self, seconds):
        self.draw(max(1, round(seconds * self.film.fps)))

    def run_clock(self, to, seconds):
        n, start = max(1, round(seconds * self.film.fps)), self.clock
        for i in range(n):
            self.clock = start + (to - start) * (i + 1) / n
            self.draw()

    def fade(self, name, to, steps=3):
        a = np.array(self.colour[name] or (0, 0, 0), float)
        b = np.array(to or (0, 0, 0), float)
        for i in range(1, steps + 1):
            self.colour[name] = tuple(a + (b - a) * i / steps)
            self.draw()
        self.colour[name] = to

    def click(self):
        x, y, d, _, _ = self.people["red"]
        for arm, times in ((.5, 1), (1.0, 4)):
            self.people["red"] = (x, y, d, 0.0, arm)
            self.draw(times)

    def rest(self):
        x, y, d, _, _ = self.people["red"]
        self.people["red"] = (x, y, d, 0.0, 0.0)

    def write(self, t, text, col=o.LIGHT):
        self.log.append([f"{t:6.1f} {text}", col])

    def play(self, press, start, fast=False, tell=None):
        """All events of one press in the right order, slowed down."""
        tell, f = tell or {}, self.film.fps
        events = sorted(press.events, key=lambda e: e.t)
        end = next((e.t for e in events if e.kind == "light"), events[-1].t)
        lost = 0
        for i, e in enumerate(events):
            t = e.t - start
            if e.t > end:
                break
            if t - self.clock > 100:
                self.run_clock(t, .7)
            if e.kind == "send":
                back = next(x for x in events[i + 1:] if x.kind in ("confirmed", "lost"))
                a, b = self.at(e.a), self.at(e.b)
                self.write(t, f"{SHORT.get(e.a, e.a)} > {SHORT.get(e.b, e.b)}")
                n = 2 if fast or back.kind == "lost" and lost % 4 else max(3, round((.38 if back.kind == "confirmed" else .5) * f))
                col = YELLOW if back.kind == "confirmed" else (255, 120, 110)
                for j in range(1, n + 1):
                    self.clock = t + e.ms * j / n
                    q = j / n
                    self.draw(letters=[(a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q)], trails=[(e.a, e.b, q, col)])
                self.clock = back.t - start
                if back.kind == "lost":
                    lost += 1
                    self.log[-1] = [self.log[-1][0].ljust(25) + "--", (255, 110, 100)]
                    self.draw(1 if fast else 3, crosses=[b], trails=[(e.a, e.b, 1, col)])
                    if ("lost", e.a) in tell and lost % 4 == 1:
                        self.caption = tell["lost", e.a]
                else:
                    self.log[-1] = [self.log[-1][0].ljust(25) + "ok", o.GREEN]
            elif e.kind == "scan":
                self.caption = tell.get("scan", self.caption)
                self.write(t, f"scan, {e.ms:.0f} ms", YELLOW)
                n = round(1.3 * f)
                for j in range(1, n + 1):
                    self.clock = t + e.ms * j / n
                    self.draw(rings=[("button", 14 * j, YELLOW)])
            elif e.kind == "beacon" and events[i - 1].kind != "beacon":
                from_ = [x.a for x in events[i:] if x.kind == "beacon" and x.t == e.t]
                self.write(t, f"{len(from_)} neighbours", YELLOW)
                n = round(.6 * f)
                for j in range(1, n + 1):
                    q, b = j / n, self.at("button")
                    self.draw(letters=[(self.at(a)[0] + (b[0] - self.at(a)[0]) * q, self.at(a)[1] + (b[1] - self.at(a)[1]) * q) for a in from_], trails=[(a, "button", q, o.GREEN) for a in from_])
                self.caption = tell.get("beacon", self.caption)
                self.hold(.5)
            elif e.kind == "joined":
                self.write(t, f"joined {SHORT.get(e.b, e.b)}", o.GREEN)
                self.way = ["button", e.b]
                self.hold(.9)
                self.way = []
                lost = 0
            elif e.kind == "ask":
                self.caption = tell.get("ask", self.caption)
                self.write(t, f"{SHORT.get(e.a, e.a)}: way?", YELLOW)
                n = round(.7 * f)
                for j in range(1, n + 1):
                    self.clock = max(self.clock, t)
                    self.draw(rings=[(e.a, 22 * j, YELLOW)])
            elif e.kind == "answer":
                self.write(t, "way found", o.GREEN)
                self.caption = tell.get("answer", self.caption)
            elif e.kind == "bridge":
                self.write(t, "bridge decides", YELLOW)
                n = 2 if fast else round(.4 * f)
                for j in range(1, n + 1):
                    self.clock = t + e.ms * j / n
                    self.draw(rings=[("bridge", 6 + 4 * (j % 4), o.GREEN)])
            elif e.kind == "light":
                self.write(t, "LIGHT", (120, 190, 255))
                self.clock = t
                self.fade("bedroom lamp", BLUE)
            elif e.kind == "silent":
                self.write(t, "gives up", (255, 110, 100))
                self.clock = t


def heal():
    s = Story()
    net = Net(example(), "bedroom lamp", Habits(lost_after=3), SEED, "hall lamp")
    net.press()
    # it works
    start = net.t
    p = net.press()
    s.caption, s.note = "The button in the bedroom, the lamp by the bed.", "before"
    s.hold(1.2)
    s.click()
    s.caption = "One click. The hall lamp passes the message on."
    s.play(p, start)
    s.rest()
    s.way = ["button", "hall lamp", "bridge"]
    s.caption = f"Light after {p.ms:.0f} ms. The way: hall lamp, bridge, hall lamp."
    s.hold(2.0)
    s.way = []
    # the wall switch
    s.caption = "Later. Somebody goes out and switches the hall lamp off."
    s.fade("bedroom lamp", None, 2)
    s.clock, s.note, s.log = 0, "", []
    y = 4.0
    for i in range(14):
        s.people["green"] = (5.9, round(y - 3.36 * (i + 1) / 14, 3), 3, (-1, 0, 1, 0)[i % 4], 0.0)
        s.draw()
    for arm, times in ((.5, 1), (1.0, 3)):
        s.people["green"] = (5.9, .64, 3, 0.0, arm)
        s.draw(times)
    net.switch("hall lamp")
    s.dead.add("hall lamp")
    s.log.append(["hall lamp: no power", (255, 110, 100)])
    s.fade("hall lamp", None, 2)
    s.caption = "The lamp is dark, and its radio is off too."
    s.draw(8)
    for i in range(5):
        s.people["green"] = (round(5.9 - .2 * (i + 1), 3), .64, 2, (-1, 0, 1, 0)[i % 4], 0.0)
        s.draw()
    del s.people["green"]
    s.hold(1.0)
    # three presses
    base = net.t
    for k in range(1, 4):
        start = net.t = base + (k - 1) * PAUSE_MS
        p = net.press()
        s.clock, s.note, s.log = 0, f"press {k}, at {(k - 1) * PAUSE_MS / 1000:.0f} s", []
        s.caption = [f"Press {k}. The button calls the hall lamp four times.", f"Press {k}, two seconds later. The same.", f"Press {k}. Once more the button calls the hall lamp."][k - 1]
        s.click()
        s.play(p, start, fast=k == 2, tell={"scan": "Three presses without an answer: it looks for a new neighbour.", "beacon": "The bedroom lamp has the best signal. The button joins it.",
                                          ("lost", "bedroom lamp"): "The bedroom lamp still knows the old way. Four calls, no answer.", "ask": "It asks everybody for a new way. The kitchen lamp has one.",
                                          "answer": "The message goes through the kitchen to the bridge and back."} if k == 3 else None)
        s.rest()
        if not p.ok:
            s.caption = "Nobody answers, no light." if k == 1 else "Again nothing."
            s.hold(1.3 if k == 1 else .8)
    q = net.press()
    s.way = ["button", *net.way(net.parent, net.bridge)]
    s.caption = f"Light after {p.ms:.0f} ms, on the third press. From now on {q.ms:.0f} ms."
    s.hold(3.2)
    s.film.close(82)


# three buttons in the same flat, in real time ------------------------------------------------------------------------
def help_():
    film, stage = Film("help"), Stage(264, 196, 36.5, 96, soft=5)
    plans = (("1. never looks", Habits(lost_after=10 ** 6), 0, "hall lamp"), ("2. looks after three presses", Habits(lost_after=3), 0, "hall lamp"),
             ("3. paired at a smart socket", Habits(lost_after=10 ** 6), 1, "socket 1"))
    runs = []
    for title, habits, count, parent in plans:
        net = Net(sockets(example(), count), "bedroom lamp", habits, SEED, parent)
        net.press()
        net.press()
        net.switch("hall lamp")
        base, rows = net.t, []
        for k in range(4):
            net.t = base + k * PAUSE_MS
            p = net.press()
            rows.append((p, net.way(net.parent, net.bridge), net.way(net.bridge, net.target)))
        runs.append((title, rows, parent))
    lead, dt = 2.4, 1 / film.fps
    colours = [None, None, None]
    for i in range(round((lead + 8.6) * film.fps)):
        t = i * dt - lead
        s = Ostry(840, 376, o.TEAL)
        hall = WARM if t < -.6 else None if t > -.45 else tuple(.5 * c for c in WARM)
        for n, (title, rows, parent) in enumerate(runs):
            c = s.window(6 + 278 * n, 4, 272, 308, title, "lamp", status=["simulation, times are calculated"])
            b = Box(c.x, c.y, 264, 196)
            k = int(t // 2) if t >= 0 else -1
            after = t - 2 * k if k >= 0 else 0
            show, rings, lines = None, 0, []
            if 0 <= k < 4:
                p, way, back = rows[k]
                show = after * 1000 >= p.ms if p.ok else after > .3
                if p.ok and show:
                    colours[n] = BLUE if k % 2 == 0 else WARM
                if p.searched and not show:
                    rings = after
                if p.ok and after < max(.35, p.ms / 1000 + .3) and (not p.searched or show):
                    lines = [(a, z, o.GREEN) for a, z in zip(["button", *way], way, strict=False)] + [(a, z, (120, 190, 255)) for a, z in zip(back, back[1:], strict=False)]
                if not p.ok and after < .7:
                    lines = [("button", parent, (255, 110, 100))]
            arm = 1.0 if 0 <= k < 4 and after < .4 else 0.0
            s.foto(b, stage.picture([hall, colours[n], KITCHEN, LIVING, STUDY], [(3.3, .62, 3, 0.0, arm, "red")]))

            def at(name, b=b):
                x, y = stage.at(name)
                return x + b.x, y + b.y

            for a, z, col in lines:
                dots(s, at(a), at(z), col, gap=5)
            if lines and lines[0][2] == (255, 110, 100):
                cross(s, *at(parent), 6)
            for q in range(3):
                ring(s, at("button"), 150 * rings - 12 * q, YELLOW, b, 1)
            if n == 2:
                x, y = at("socket 1")
                tag(s, x, y - 14, "smart socket")
            if hall is None:
                x, y = at("hall lamp")
                tag(s, x + 10, y - 27, "no power", False)
            for m in range(4):
                q = Box(b.x + 4 + 65 * m, b.b + 5, 61, 62)
                s.sunken(q, o.WHITE)
                s.text(q.x + 30, q.y + 4, f"press {m + 1}", "small", o.SHADOW if m > k else o.BLACK, anchor="ma")
                if m < k or m == k and show:
                    p = rows[m][0]
                    if p.ok:
                        s.icon("lamp", q.x + 15, q.y + 14, 32)
                        s.text(q.x + 30, q.y + 47, f"{p.ms:.0f} ms", "small", anchor="ma")
                    else:
                        cross(s, q.x + 30, q.y + 30, 8)
                        s.text(q.x + 30, q.y + 47, "nothing", "small", anchor="ma")
        b = Box(6, 316, 828, 54)
        s.raised(b)
        s.sunken(Box(b.x + 4, b.y + 4, 676, 46), PALE)
        words = "Same flat, three buttons. The hall lamp is on." if t < -.6 else "The hall lamp is switched off at the wall. Now press." if t < 3 else "The third press: one of them looks for a new neighbour." if t < 5.6 else "What helps: a neighbour that always has power."
        s.text(b.x + 16, b.y + 16, words, "h2", size=20)
        s.sunken(Box(b.x + 684, b.y + 4, 140, 46), o.BLACK)
        s.text(b.x + 754, b.y + 11, f"{max(0, t):.1f} s", "term2", o.GREEN, anchor="ma")
        film.add(s.gotowa())
    film.add(s.gotowa(), 18)
    film.close(74)


# banner --------------------------------------------------------------------------------------------------------------
def banner():
    film, stage = Film("banner"), Stage(492, 236, 54, 118, soft=6)
    colour = {"hall lamp": WARM, "bedroom lamp": None, "kitchen lamp": KITCHEN}
    left = Ostry(840, 280, o.TEAL)
    c = left.window(8, 8, 316, 264, "zigbee-button-lab", "house", status=["simulation, nothing recorded from the air"])
    left.text(c.x + 10, c.y + 10, "zigbee-button-lab", "h1s", o.NAVY)
    left.lines(c.x + 11, c.y + 54, ["Somebody switches a smart", "lamp off at the wall, and the", "button in the next room", "stops working."], "leadb", step=20)
    left.lines(c.x + 11, c.y + 142, ["Why, how long it takes to heal,", "and what helps."], "lead", step=20)
    for i, word in enumerate(("network", "frames", "button")):
        left.button(Box(c.x + 10 + 98 * i, c.y + 188, 92, 24), word)

    real = Image.open(ROOT / "docs/photos/stand.jpg").convert("RGB").crop((292, 92, 292 + 306, 92 + 180)).resize((204, 120), Image.LANCZOS)

    def draw(times=1, letters=(), crosses=(), trails=(), rings=(), arm=0.0):
        s = left.copy()
        w = s.window(332, 8, 500, 264, "flat.exe", "lamp", status=None)
        b = Box(w.x, w.y, 492, 236)
        s.foto(b, stage.picture([*colour.values(), LIVING, STUDY], [(3.3, .62, 3, 0.0, arm, "red")]))

        def at(name):
            x, y = stage.at(name)
            return x + b.x, y + b.y

        for a, z, q, col in trails:
            dots(s, at(a), at(z), col, q)
        for name, r in rings:
            for q in (0, 14, 28):
                ring(s, at(name), r - q, YELLOW, b)
        for a, z, q in letters:
            p0, p1 = at(a), at(z)
            letter(s, p0[0] + (p1[0] - p0[0]) * q, p0[1] + (p1[1] - p0[1]) * q)
        for name in crosses:
            cross(s, *at(name))
        if colour["hall lamp"] is None:
            x, y = at("hall lamp")
            tag(s, x, y - 34, "no power", False)
        s.d.rectangle([b.r - 109, b.y + 5, b.r - 4, b.y + 84], fill=o.WHITE, outline=o.BLACK)
        s.foto(Box(b.r - 107, b.y + 7, 102, 60), real)
        s.text(b.r - 56, b.y + 69, "the lamp in class", "small", anchor="ma")
        film.add(s.gotowa(), times)

    def fade(name, to, n=3):
        a, b = np.array(colour[name] or (0, 0, 0), float), np.array(to or (0, 0, 0), float)
        for i in range(1, n + 1):
            colour[name] = tuple(a + (b - a) * i / n)
            draw()
        colour[name] = to

    def go(names, n=5):
        done = []
        for a, z in zip(names, names[1:], strict=False):
            for i in range(1, n + 1):
                draw(letters=[(a, z, i / n)], trails=[*done, (a, z, i / n, YELLOW)], arm=1.0 if len(done) == 0 else 0.0)
            done.append((a, z, 1, o.GREEN))

    draw(8)
    go(["button", "hall lamp", "bridge", "hall lamp", "bedroom lamp"])
    fade("bedroom lamp", BLUE)
    draw(14)
    fade("hall lamp", None)
    draw(8)
    for _ in range(2):
        for i in range(1, 5):
            draw(letters=[("button", "hall lamp", i / 4)], trails=[("button", "hall lamp", i / 4, (255, 110, 100))], arm=1.0)
        draw(4, crosses=["hall lamp"], trails=[("button", "hall lamp", 1, (255, 110, 100))])
    for i in range(1, 13):
        draw(rings=[("button", 16 * i)])
    go(["button", "bedroom lamp", "kitchen lamp", "bridge", "kitchen lamp", "bedroom lamp"], 4)
    fade("bedroom lamp", WARM)
    draw(24)
    fade("bedroom lamp", None, 2)
    fade("hall lamp", WARM, 2)
    film.close(76)


# one frame, byte by byte ---------------------------------------------------------------------------------------------
LAYER = {"MAC": ((168, 196, 232), "one hop"), "NWK": ((140, 208, 200), "the whole way"), "SEC": ((246, 206, 110), "security"), "APS": ((232, 176, 206), "which part, which subject"), "ZCL": ((160, 222, 140), "the command")}


def frame():
    film = Film("frame")
    key = bytes(range(0xC0, 0xD0))
    data = build(Command("toggle"), Security(key, counter=1841))
    fields = explain(data, key)[1]
    plain = bytearray(data)
    open_ = build(Command("toggle"))
    plain[31:42] = open_[17:28]
    layer = [next(f.layer for f in fields if f.start <= i < f.start + f.size) for i in range(len(data))]
    size = {name: layer.count(name) for name in LAYER}

    def draw(seconds, words, lit=(), rows=(), notes=(), shown=99, opened=False, legend=False):
        s = Ostry(840, 404, o.TEAL)
        c = s.window(6, 6, 828, 334, f"frame.hex, one click on its way to the hall lamp, {len(data)} bytes", "mail", status=["built by beelab after the public structure of the standards", "not recorded from the air, addresses and key are invented"])
        for i in range(min(shown, len(data))):
            x, y = c.x + 10 + 33 * (i % 24) + (6 if i % 24 >= 12 else 0), c.y + 10 + 42 * (i // 24)
            on = i in lit
            secret = 31 <= i < 42 and not opened
            col = LAYER[layer[i]][0] if (on or legend) and not (secret and not on) else (232, 232, 232)
            if secret and on:
                col = (110, 110, 118)
            s.d.rectangle([x, y, x + 30, y + 34], fill=col, outline=o.BLACK)
            if on:
                s.d.rectangle([x - 1, y - 1, x + 31, y + 35], outline=o.BLACK)
            value = plain[i] if opened else data[i]
            s.text(x + 16, y + 8, f"{value:02X}", "leadb", o.WHITE if secret and on else o.BLACK if on or legend else o.SHADOW, size=18, anchor="ma")
        b = Box(c.x + 6, c.y + 98, c.w - 12, c.h - 104)
        s.sunken(b)
        if legend:
            x = b.x + 14
            for name, (col, _) in LAYER.items():
                w = round((b.w - 28) * size[name] / len(data))
                s.d.rectangle([x, b.y + 18, x + w - 2, b.y + 66], fill=col, outline=o.BLACK)
                s.text(x + w // 2, b.y + 32, f"{size[name]}", "h2", anchor="ma")
                x += w
            for j, (name, (col, what)) in enumerate(LAYER.items()):
                x, y = b.x + 14 + 262 * (j % 3), b.y + 88 + 34 * (j // 3)
                s.d.rectangle([x, y, x + 18, y + 18], fill=col, outline=o.BLACK)
                s.text(x + 26, y + 1, f"{name}: {what}", "lead")
        s.lines(b.x + 14, b.y + 14, notes, "lead", step=26)
        for j, f in enumerate(rows):
            y = b.y + 9 + 21 * j
            s.text(b.x + 12, y, f.name, "leadb")
            s.text(b.x + 140, y + 1, f.value, "mono", o.NAVY, size=15)
            s.text(b.x + 348, y, f.words, "lead")
        b = Box(6, 346, 828, 52)
        s.raised(b)
        s.sunken(b.pad(4), PALE)
        s.text(b.x + 16, b.y + 15, words, "h2", size=20)
        film.add(s.gotowa(), max(1, round(seconds * film.fps)))

    def pick(*names, a=0, z=99):
        rows = [f for f in fields if f.layer in names and a <= f.start < z]
        return {"lit": {i for f in rows for i in range(f.start, f.start + f.size)}, "rows": rows}

    air = 32 * (len(data) + 6) / 1000
    for n in range(4, len(data) + 1, 4):
        draw(.08, "One click of the button leaves as this row of bytes.", shown=n)
    draw(1.6, f"One click: {len(data)} bytes, {air:.1f} ms on the air.")
    draw(3.0, "This hop: from the button to the hall lamp, please confirm.", **pick("MAC", z=20))
    draw(3.0, "The whole way: from the button to the bridge.", **pick("NWK"))
    draw(3.0, "The counter: an old message is refused.", **pick("SEC", z=31))
    secret = {"lit": set(range(31, 42))}
    draw(3.0, "The rest is encrypted. Without the key it is noise.", notes=["11 bytes, encrypted with AES (CCM*), the key has 128 bits.", "All devices of one network share this key.", "So a lamp that passes the message on can read it too."], **secret)
    draw(3.0, "With the key: part 1 of the device, subject on/off.", opened=True, **pick("APS"))
    draw(3.0, "And here is the command: 02, toggle.", opened=True, **pick("ZCL"))
    draw(2.6, "The signature: a forged message is refused.", opened=True, **pick("SEC", a=40))
    draw(2.6, "The checksum: finds damage from the radio.", opened=True, **pick("MAC", a=40))
    draw(4.0, f"{size['ZCL']} of {len(data)} bytes say what to do.", opened=True, legend=True, lit=set(range(len(data))))
    film.close(82)


def main(words):
    for w in words or ["banner", "heal", "help", "frame"]:
        {"heal": heal, "help": help_, "banner": banner, "frame": frame}[w]()


if __name__ == "__main__":
    main(sys.argv[1:])
