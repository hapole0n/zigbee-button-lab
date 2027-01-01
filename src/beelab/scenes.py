"""The scenes of the laboratory as a script with a clock that can be faster than the real one."""
from __future__ import annotations

import heapq
from dataclasses import dataclass
from pathlib import Path

import yaml

WORDS = {True: "on", False: "off"}          # YAML reads on and off as true and false


@dataclass(frozen=True)
class Step:
    t: float
    scene: str
    device: str
    state: str


def load(path: str | Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def run(scenes: dict, presses: list[tuple[float, str]], use: list[str], start: dict[str, str] | None = None, late: float = 0.0) -> tuple[list[Step], dict[str, str]]:
    """presses: (second, kind of press). use: names of the scenes that are switched on. late: seconds added to every wait, as seen in class."""
    queue: list[tuple[float, int, str, int]] = []
    serial = 0
    for t, kind in presses:
        for name in use:
            if scenes[name]["press"] == kind:
                heapq.heappush(queue, (t, serial, name, 0))
                serial += 1
    state, out = dict(start or {}), []
    while queue:
        t, n, name, at = heapq.heappop(queue)
        steps = scenes[name]["do"]
        while at < len(steps):
            step = steps[at]
            at += 1
            if "wait" in step:
                heapq.heappush(queue, (t + step["wait"] + late, n, name, at))
                break
            for device, value in step.items():
                state[device] = WORDS.get(value, value) if isinstance(value, bool) else value
                out.append(Step(t, name, device, state[device]))
    return out, state
