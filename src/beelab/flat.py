"""A flat: rooms, walls, devices, and how well two devices hear each other. Positions in metres, x to the right, y down."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from math import comb, hypot, log10

import numpy as np

WALL_DB = {"plasterboard": 3.0, "brick": 8.0, "concrete": 15.0}      # ASSUMED loss of one inner wall at 2.4 GHz


@dataclass(frozen=True)
class Room:
    name: str
    x: float
    y: float
    w: float
    h: float

    @property
    def middle(self) -> tuple[float, float]:
        return self.x + self.w / 2, self.y + self.h / 2


@dataclass(frozen=True)
class Node:
    """kind: bridge, lamp, socket (a smart one, it passes messages on like a lamp) or button. Only a lamp can lose its power at the wall switch."""

    name: str
    kind: str
    x: float
    y: float
    room: str = ""
    on: bool = True

    @property
    def routes(self) -> bool:
        return self.kind != "button"


@dataclass(frozen=True)
class Radio:
    """ASSUMED values of a small 2.4 GHz radio inside a lamp, a socket or a button."""

    power_dbm: float = 4.0
    antennas_db: float = -8.0           # both antennas inside their housings together
    loss_1m_db: float = 40.2            # free space, 2.45 GHz, 1 m
    exponent: float = 2.2
    noise_dbm: float = -96.0            # receiver noise and Wi-Fi of the neighbours together
    spread_db: float = 4.0              # furniture and reflections, fixed for each pair
    wall_db: float | None = None        # loss of one inner wall, None: the value of WALL_DB


@dataclass(frozen=True)
class Flat:
    rooms: tuple[Room, ...]
    nodes: tuple[Node, ...]
    wall: str = "brick"
    radio: Radio = field(default_factory=Radio)

    @property
    def size(self) -> tuple[float, float]:
        return max(r.x + r.w for r in self.rooms), max(r.y + r.h for r in self.rooms)

    def index(self, name: str) -> int:
        return next(i for i, n in enumerate(self.nodes) if n.name == name)

    def switched(self, name: str, on: bool = False) -> Flat:
        """The same flat after somebody used the wall switch of this lamp."""
        return replace(self, nodes=tuple(replace(n, on=on) if n.name == name else n for n in self.nodes))

    def with_nodes(self, *more: Node) -> Flat:
        return replace(self, nodes=self.nodes + more)


def walls(rooms) -> list[tuple[float, float, float, float]]:
    """Inner walls as segments without doubles: every piece where two rooms touch."""
    out = []
    for i, a in enumerate(rooms):
        for b in rooms[i + 1:]:
            for p, q in ((a, b), (b, a)):
                if abs(p.x + p.w - q.x) < 1e-9 and min(p.y + p.h, q.y + q.h) - max(p.y, q.y) > 1e-9:
                    out.append((q.x, max(p.y, q.y), q.x, min(p.y + p.h, q.y + q.h)))
                if abs(p.y + p.h - q.y) < 1e-9 and min(p.x + p.w, q.x + q.w) - max(p.x, q.x) > 1e-9:
                    out.append((max(p.x, q.x), q.y, min(p.x + p.w, q.x + q.w), q.y))
    return out


def crossed(a: tuple[float, float], b: tuple[float, float], segments) -> int:
    """Number of walls between two points. The upper end of a wall does not count, so a corner is not counted twice."""
    n = 0
    for x1, y1, x2, y2 in segments:
        if x1 == x2 and (a[0] - x1) * (b[0] - x1) < 0:
            n += y1 <= a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]) < y2
        elif y1 == y2 and (a[1] - y1) * (b[1] - y1) < 0:
            n += x1 <= a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]) < x2
    return n


def bit_error(snr_db):
    """Error of one bit for the 2.4 GHz modulation, formula of IEEE 802.15.4 (annex about coexistence)."""
    snr = 10 ** (np.asarray(snr_db, float) / 10)
    total = sum((-1) ** k * comb(16, k) * np.exp(20 * snr * (1 / k - 1)) for k in range(2, 17))
    return np.clip(8 / 15 / 16 * total, 0, 0.5)


def received_dbm(flat: Flat, seed: int = 0) -> np.ndarray:
    """Power at every receiver from every sender. Furniture is drawn once for each pair, the same in both directions."""
    r, n, segs = flat.radio, len(flat.nodes), walls(flat.rooms)
    wall = WALL_DB[flat.wall] if r.wall_db is None else r.wall_db
    out = np.full((n, n), -np.inf)
    for i, a in enumerate(flat.nodes):
        for j in range(i):
            b = flat.nodes[j]
            d = max(0.5, hypot(a.x - b.x, a.y - b.y))
            luck = np.random.default_rng([seed, j, i]).normal(0, r.spread_db)
            loss = r.loss_1m_db + 10 * r.exponent * log10(d) + wall * crossed((a.x, a.y), (b.x, b.y), segs) + luck
            out[i, j] = out[j, i] = r.power_dbm + r.antennas_db - loss
    return out


def example(wall: str = "concrete", kitchen: bool = True) -> Flat:
    """The flat of the films: the bedroom has a button, the bridge stands in the living room."""
    rooms = (Room("bedroom", 0, 0, 4, 4.2), Room("hall", 4, 0, 3, 4.2), Room("living room", 7, 0, 5, 4.2),
             Room("bathroom", 0, 4.2, 4, 3.4), Room("kitchen", 4, 4.2, 3.6, 3.4), Room("study", 7.6, 4.2, 4.4, 3.4))
    nodes = [Node("bridge", "bridge", 10.9, 0.35, "living room"), Node("hall lamp", "lamp", 5.5, 1.9, "hall"),
             Node("bedroom lamp", "lamp", 1.9, 2.1, "bedroom"), Node("button", "button", 3.3, 0.15, "bedroom")]
    if kitchen:
        nodes.append(Node("kitchen lamp", "lamp", 5.8, 5.9, "kitchen"))
    return Flat(rooms, tuple(nodes), wall)


def random_flat(rng: np.random.Generator, wall: str = "brick", lamps: int | None = None, scale: float = 1.0) -> Flat:
    """A random flat of 45 to 135 m2, or a house when scale is larger than 1.

    Without `lamps` every room gets a smart lamp with a chance of 60 %, but at least two rooms do.
    """
    todo, rooms = [(0.0, 0.0, scale * float(rng.uniform(7.5, 13.5)), scale * float(rng.uniform(6, 10)))], []
    while todo:
        x, y, w, h = todo.pop()
        long = max(w, h)
        if long < 5.2 or (w * h < 16 and rng.random() < 0.6):
            rooms.append(Room(f"room {len(rooms) + 1}", x, y, w, h))
            continue
        cut = float(rng.uniform(2.5, long - 2.5))
        todo += [(x, y, cut, h), (x + cut, y, w - cut, h)] if w >= h else [(x, y, w, cut), (x, y + cut, w, h - cut)]
    order = rng.permutation(len(rooms))
    has = rng.random(len(rooms)) < 0.6
    first = rng.permutation(len(rooms))
    has[first[:2]] = True
    if lamps is not None:
        has[:] = False
        has[first[:lamps]] = True

    def at_wall(r: Room) -> tuple[float, float]:
        along, side = float(rng.uniform(0.2, 0.8)), int(rng.integers(4))
        return [(r.x + along * r.w, r.y + 0.15), (r.x + along * r.w, r.y + r.h - 0.15), (r.x + 0.15, r.y + along * r.h), (r.x + r.w - 0.15, r.y + along * r.h)][side]

    home, press = rooms[order[0]], rooms[order[1 % len(rooms)]]
    nodes = [Node("bridge", "bridge", *at_wall(home), home.name)]
    nodes += [Node(f"lamp {i + 1}", "lamp", *r.middle, r.name) for i, r in enumerate(rooms) if has[i]]
    nodes.append(Node("button", "button", *at_wall(press), press.name))
    return Flat(tuple(rooms), tuple(nodes), wall)
