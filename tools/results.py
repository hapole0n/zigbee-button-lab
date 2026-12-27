"""Calculates every number of the README and writes it to results.json. Part by part, because the flats take some minutes:

python tools/results.py                     all parts
python tools/results.py walls helps lamps   only these
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from beelab.button import study as button_study
from beelab.flat import WALL_DB, example, random_flat, received_dbm
from beelab.frames import PAYLOAD, Command, Security, airtime_us, build, undetected_errors
from beelab.network import Habits, Net
from beelab.scenes import load, run
from beelab.study import PAUSE_MS, VARIANTS, study

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results.json"
FLATS = 1000


def frames() -> dict:
    sizes = {n: {"open": len(build(c)), "encrypted": len(build(c, Security(bytes(16)))), "on_the_air_us": airtime_us(build(c, Security(bytes(16))))}
             for n, c in ((n, Command(n, (0,) * len(a))) for n, a in PAYLOAD.items())}
    return {"sizes": sizes, "unseen_damage_48_bytes": undetected_errors(48)}


def film() -> dict:
    """The flat of the film, with and without the lamp in the kitchen."""
    out = {}
    for name, kitchen in (("with_kitchen_lamp", True), ("without_kitchen_lamp", False)):
        net = Net(example(kitchen=kitchen), "bedroom lamp", Habits(lost_after=3), 4, "hall lamp")
        before = [round(net.press().ms) for _ in range(2)]
        way = net.way(net.parent, net.bridge)
        net.switch("hall lamp")
        start, rows = net.t, []
        for _ in range(5):
            began = net.t
            p = net.press()
            rows.append({"at_ms": round(began - start), "light": p.ok, "ms": round(p.ms), "searched": p.searched})
            net.t = max(net.t, began + PAUSE_MS)
        out[name] = {"before_ms": before, "way_before": way, "presses_after": rows, "way_after": net.way(net.parent, net.bridge)}
    out["seed"] = 4
    out["ways_of_400_random_draws_of_the_furniture"] = draws(400)
    return out


def draws(n: int) -> dict:
    """The film shows draw number 4, because its new way is long enough to see. How often is it like that?"""
    ways: dict[str, int] = {}
    for seed in range(n):
        net = Net(example(), "bedroom lamp", Habits(lost_after=1), seed, "hall lamp")
        net.press()
        net.switch("hall lamp")
        net.press()
        way = " > ".join(net.way(net.parent, net.bridge)) or "none"
        ways[way] = ways.get(way, 0) + 1
    return ways


def ready() -> dict:
    """How long a click needs when nothing is broken: the first one with the search for routes, the later ones without."""
    first, later, rooms, lamps, area = [], [], [], [], []
    for k in range(FLATS):
        flat = random_flat(np.random.default_rng([2026, k]))
        rooms.append(len(flat.rooms))
        lamps.append(sum(n.kind == "lamp" for n in flat.nodes))
        area.append(flat.size[0] * flat.size[1])
        net = Net(flat, "lamp 1" if any(n.name == "lamp 1" for n in flat.nodes) else next(n.name for n in flat.nodes if n.kind == "lamp"), seed=k)
        a, b = net.press(), net.press()
        if a.ok and b.ok:
            first.append(a.ms)
            later.append(b.ms)
    return {"flats": len(later), "bridge_ms_assumed": Habits().bridge_ms, "first_ms_median": round(float(np.median(first)), 1), "later_ms_median": round(float(np.median(later)), 1),
            "later_ms_p99": round(float(np.percentile(later, 99)), 1), "rooms_mean": round(float(np.mean(rooms)), 1), "lamps_mean": round(float(np.mean(lamps)), 1),
            "area_m2": [round(float(x)) for x in np.percentile(area, [0, 50, 100])]}


def wall_study() -> dict:
    return {w: {off: study(FLATS, w, off=off)["looks after 3 presses"] for off in ("none", "other", "parent")} for w in WALL_DB}


def lamps() -> dict:
    """How many smart lamps are enough, when the lamp near the button loses its power."""
    three = ("looks after 3 presses", "socket bought later", "asks the bridge for an answer")
    return {name: {str(n): study(FLATS, w, three, lamps=n, scale=s) for n in (2, 3, 4, 5, 6)}
            for name, w, s in (("brick flat", "brick", 1.0), ("concrete flat", "concrete", 1.0), ("brick house", "brick", 1.6))}


def button() -> dict:
    r = button_study([100, 150, 200, 250, 300, 350, 400, 500, 600], 20000)
    return {"people_are": "assumed, not measured", "per_window": [{k: round(v, 5) for k, v in x.items()} for x in r]}


def scenes() -> dict:
    lab = load(ROOT / "data" / "lab5.yaml")
    use, on = ["1tap_off_1min", "2tap_off_2min", "Hold_3min_off"], dict.fromkeys(lab["devices"], "on")
    presses = [(0, "click"), (2, "double"), (10, "long")]
    return {"set": [[s.t, s.device] for s in run(lab["scenes"], presses, use, on)[0]], "late_30_s": [[s.t, s.device] for s in run(lab["scenes"], presses, use, on, late=30)[0]],
            "estimated_in_class": lab["estimated"]}


def signal() -> dict:
    f = example()
    names = [n.name for n in f.nodes]
    d = received_dbm(f, 4)
    return {"seed": 4, "noise_dbm": f.radio.noise_dbm, "dbm": {f"{names[i]} - {names[j]}": round(float(d[i, j]), 1) for i in range(len(names)) for j in range(i)}}


PARTS = {"frames": frames, "film": film, "signal": signal, "ready": ready, "walls": wall_study, "lamps": lamps, "button": button, "scenes": scenes,
         "helps brick": lambda: study(FLATS, "brick", VARIANTS), "helps concrete": lambda: study(FLATS, "concrete", VARIANTS)}


def main(words):
    done = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else {}
    for name in [p for p in PARTS if not words or p in words or p.split()[0] in words]:
        done[name] = PARTS[name]()
        done = {k: done[k] for k in PARTS if k in done}
        OUT.write_text(json.dumps(done, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(name, "ready", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
