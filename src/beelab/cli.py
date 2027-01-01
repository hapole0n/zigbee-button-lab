"""beelab heal | frame | explain | study | button | scenes"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .button import study as button_study
from .flat import WALL_DB, example
from .frames import NUMBERS, Command, FrameError, Security, build, explain
from .network import Habits, Net
from .scenes import load, run
from .study import PAUSE_MS, VARIANTS, study

DEMO_KEY = bytes(range(0xC0, 0xD0))


def show(data: bytes, key: bytes | None):
    for f in explain(data, key)[1]:
        raw = data[f.start:f.start + f.size].hex(" ").upper()
        print(f"{f.layer:4} {f.start:3} {raw:24} {f.name:14} {f.value:20} {f.words}")


def heal(a):
    net = Net(example(a.wall, not a.no_kitchen), "bedroom lamp", Habits(lost_after=a.lost_after), a.seed, "hall lamp")
    start = 0.0
    for i in range(1, a.presses + 3):
        if i == 3:
            net.switch("hall lamp")
            start = net.t
            print("--- somebody switches the hall lamp off at the wall, the clock starts ---")
        began = net.t
        p = net.press()
        clock = f"at {(began - start) / 1000:4.1f} s: " if i >= 3 else ""
        way = " > ".join(["button", *net.way(net.parent, net.bridge)])
        why = "nobody finds a way to the bridge" if any(e.kind == "no route" for e in p.events) else "the neighbour does not answer"
        print(f"press {i - 2 if i > 2 else i} {clock}" + (f"light after {p.ms:.0f} ms, way: {way}" if p.ok else f"nothing, {why} ({p.ms:.0f} ms)"))
        if a.events:
            for e in sorted(p.events, key=lambda e: e.t):
                print(f"   {e.t - began:9.2f} ms  {e.kind:10} {e.a:13} {e.b}")
        net.t = max(net.t, began + PAUSE_MS)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="beelab", description="A small Zigbee network of a flat in a simulation")
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("heal", help="the flat of the film: the hall lamp loses its power")
    p.add_argument("--wall", choices=WALL_DB, default="concrete")
    p.add_argument("--lost-after", type=int, default=3, help="presses without an answer before the button looks for a new parent")
    p.add_argument("--presses", type=int, default=4, help="presses after the lamp is off, one every 2 seconds")
    p.add_argument("--no-kitchen", action="store_true", help="the same flat without the smart lamp in the kitchen")
    p.add_argument("--seed", type=int, default=4)
    p.add_argument("--events", action="store_true")
    p = sub.add_parser("frame", help="build a frame and take it apart")
    p.add_argument("command", choices=sorted(NUMBERS))
    p.add_argument("args", type=int, nargs="*")
    p.add_argument("--open", action="store_true", help="without encryption")
    p = sub.add_parser("explain", help="take a frame apart, bytes in hex")
    p.add_argument("hex", nargs="+")
    p.add_argument("--key", help="key of the network, 32 hex digits")
    p = sub.add_parser("study", help="many random flats")
    p.add_argument("--flats", type=int, default=200)
    p.add_argument("--wall", choices=WALL_DB, default="brick")
    p.add_argument("--off", choices=["parent", "other", "none"], default="parent")
    p = sub.add_parser("button", help="waiting time against wrong answers")
    p.add_argument("--people", type=int, default=20000)
    p = sub.add_parser("scenes", help="the three delayed scenes of the laboratory")
    p.add_argument("--file", type=Path, default=Path("data/lab5.yaml"))
    p.add_argument("--late", type=float, default=0.0)
    a = ap.parse_args(argv)
    try:
        if a.what == "heal":
            heal(a)
        elif a.what == "frame":
            s = None if a.open else Security(DEMO_KEY)
            data = build(Command(a.command, tuple(a.args)), s)
            print(data.hex(" ").upper(), f"\n{len(data)} bytes")
            show(data, DEMO_KEY if s else None)
        elif a.what == "explain":
            show(bytes.fromhex("".join(a.hex)), bytes.fromhex(a.key) if a.key else None)
        elif a.what == "study":
            print(json.dumps(study(a.flats, a.wall, VARIANTS, a.off), indent=1))
        elif a.what == "button":
            for r in button_study([150, 200, 250, 300, 350, 400, 500], a.people):
                print(f"window {r['window_ms']:.0f} ms: click after {r['click_delay_ms']:.0f} ms, double read wrong {100 * r['double_wrong']:.1f} %, two clicks joined {100 * r['two_clicks_wrong']:.1f} %")
        else:
            steps, _ = run(load(a.file)["scenes"], [(0, "click"), (2, "double"), (10, "long")], ["1tap_off_1min", "2tap_off_2min", "Hold_3min_off"],
                           {"Outlet1": "on", "Outlet2": "on", "lamp": "on"}, a.late)
            for s in steps:
                print(f"{int(s.t) // 60}:{int(s.t) % 60:02d}  {s.scene:14} {s.device:8} {s.state}")
    except BrokenPipeError:                                   # somebody reads only the first lines, for example with head
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
    except (FrameError, ValueError, OSError) as e:
        ap.exit(2, f"beelab: {e}\n")


if __name__ == "__main__":
    main()
