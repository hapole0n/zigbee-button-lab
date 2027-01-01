"""Statistics over many random flats: somebody switches a lamp off at the wall, somebody else presses the button."""
from __future__ import annotations

from dataclasses import dataclass, replace
from math import sqrt

import numpy as np

from .flat import Flat, Node, Radio, random_flat
from .network import Habits, Net

PRESSES = 10            # after so many presses without light the button counts as dead
PAUSE_MS = 2000.0       # ASSUMED: a person waits so long and presses again


@dataclass(frozen=True)
class Outcome:
    before: bool        # the button worked before the lamp was switched off
    first: bool         # the first press after it gave light in less than half a second
    presses: int        # number of the press that gave light, 0 if none did
    ms: float           # from the first press to the light, nan if there was none
    way: bool = True    # good links connect the button, the bridge and the lamp, whether the button uses them or not


def interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson interval of 95 % for a share."""
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    m, r = (p + z * z / 2 / n) / d, z * sqrt(p * (1 - p) / n + z * z / 4 / n / n) / d
    return max(0.0, m - r), min(1.0, m + r)


def sockets(flat: Flat, count: int) -> Flat:
    """Adds sockets that always have power: the first in the room of the button, the next ones in the biggest rooms without a socket."""
    home = next(n.room for n in flat.nodes if n.kind == "button")
    order = sorted(flat.rooms, key=lambda r: (r.name != home, -r.w * r.h))
    return flat.with_nodes(*[Node(f"socket {i + 1}", "socket", r.x + 0.3 * r.w, r.y + r.h - 0.15, r.name) for i, r in enumerate(order[:count])])


def scene(number: int, wall: str, lamps: int | None = None, scale: float = 1.0, radio: Radio | None = None) -> tuple[Flat, str, str] | None:
    """Random flat number so and so, the lamp that is the parent of the button, and another lamp that the button controls."""
    rng = np.random.default_rng([2026, number])
    flat = random_flat(rng, wall, lamps, scale)
    if radio:
        flat = replace(flat, radio=radio)
    net = Net(flat, "bridge", seed=number)
    if net.parent is None or net.kinds[net.parent] != "lamp":
        return None                                     # the button is a child of the bridge, a lamp cannot take its parent away
    parent = net.names[net.parent]
    others = [n.name for n in flat.nodes if n.kind == "lamp" and n.name != parent]
    return flat, parent, others[int(rng.integers(len(others)))]


def trial(flat: Flat, parent: str, target: str, off: str | None, habits: Habits, seed: int) -> Outcome:
    net = Net(flat, target, habits, seed, parent)
    before = any([net.press().ok for _ in range(3)][1:])
    if off:
        net.switch(off)
    start, way = net.t, net.connected()
    for i in range(1, PRESSES + 1):
        began = net.t
        p = net.press()
        if p.ok:
            return Outcome(before, i == 1 and bool(p.ms < 500), i, float(began + p.ms - start), way)
        net.t = max(net.t, began + PAUSE_MS)
    return Outcome(before, False, 0, float("nan"), way)


def summary(outcomes: list[Outcome]) -> dict:
    use = [o for o in outcomes if o.before]
    n, first, dead = len(use), int(sum(o.first for o in use)), sum(o.presses == 0 for o in use)
    ms = np.array([o.ms for o in use if o.presses])
    late = np.array([o.ms for o in use if o.presses and not o.first])

    def q(a, p):
        return round(float(np.percentile(a, p))) if len(a) else None

    return {"flats": n, "did_not_work_before": len(outcomes) - n, "at_once": round(first / n, 4), "at_once_95": [round(x, 4) for x in interval(first, n)],
            "dead": round(dead / n, 4), "dead_95": [round(x, 4) for x in interval(dead, n)],
            "dead_although_there_is_a_way": sum(o.presses == 0 and o.way for o in use), "dead_flats": dead,
            "ms_median": q(ms, 50), "ms_p90": q(ms, 90), "healed_ms_median": q(late, 50), "healed_ms_p10": q(late, 10), "healed_ms_p90": q(late, 90),
            "presses_median_healed": q(np.array([o.presses for o in use if o.presses and not o.first]), 50)}


@dataclass(frozen=True)
class Variant:
    habits: Habits = Habits()
    sockets: int = 0
    through_socket: bool = False        # the button was paired next to the socket, so the socket is its parent


VARIANTS = {
    "looks after 1 press": Variant(),
    "looks after 3 presses": Variant(Habits(lost_after=3)),
    "never looks": Variant(Habits(lost_after=10 ** 6)),
    "never looks, paired through a socket": Variant(Habits(lost_after=10 ** 6), 1, True),
    "socket bought later": Variant(Habits(lost_after=3), 1),
    "speaks to the lamp directly": Variant(Habits(lost_after=3, direct=True)),
    "asks the bridge for an answer": Variant(Habits(lost_after=3, asks=True)),
}


def study(flats: int, wall: str, variants=("looks after 3 presses",), off: str = "parent", lamps: int | None = None, scale: float = 1.0,
          radio: Radio | None = None) -> dict[str, dict]:
    """The same flats for every variant. off: parent, other (a lamp that is neither parent nor target) or none. radio: other assumed values."""
    out: dict[str, list[Outcome]] = {v: [] for v in variants}
    child_of_bridge = 0
    for k in range(flats):
        s = scene(k, wall, lamps, scale, radio)
        if s is None:
            child_of_bridge += 1
            continue
        flat, lamp, target = s
        rest = [n.name for n in flat.nodes if n.kind == "lamp" and n.name not in (lamp, target)]
        if off == "other" and not rest:
            continue
        gone = {"parent": lamp, "other": rest[k % len(rest)] if rest else None, "none": None}[off]
        for name in variants:
            v = VARIANTS[name]
            out[name].append(trial(sockets(flat, v.sockets), "socket 1" if v.through_socket else lamp, target, gone, v.habits, k))
    return {name: {**summary(o), "child_of_the_bridge": child_of_bridge} for name, o in out.items()}
