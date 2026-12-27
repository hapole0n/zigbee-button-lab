"""From the raw contact of a push button to click, double click and long press, and what the waiting costs."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

CLICK, DOUBLE, LONG = "click", "double", "long"


@dataclass(frozen=True)
class Timing:
    """All times in milliseconds."""

    window: float = 300.0     # after a release: how long a second press may still come
    hold: float = 600.0       # a press of this length is a long one
    bounce: float = 8.0       # a contact that opens or closes again so fast is ignored


class Button:
    """State machine. Feed edges with edge(t, down) and the passing time with tick(t). Both return finished events (time, name)."""

    def __init__(self, timing: Timing | None = None):
        self.t = timing or Timing()
        self.state = "idle"             # idle, first, wait, second, held
        self.since = 0.0
        self.raw = self.down = False
        self.raw_since = 0.0

    def tick(self, t: float) -> list[tuple[float, str]]:
        out = []
        if self.raw != self.down and t - self.raw_since >= self.t.bounce:
            out += self._timers(self.raw_since)
            out += self._stable(self.raw_since, self.raw)
        return out + self._timers(t)

    def edge(self, t: float, down: bool) -> list[tuple[float, str]]:
        out = self.tick(t)
        if down != self.raw:
            self.raw, self.raw_since = down, t
        return out

    def _timers(self, t: float) -> list[tuple[float, str]]:
        if self.state == "first" and t - self.since >= self.t.hold:
            self.state = "held"
            return [(self.since + self.t.hold, LONG)]
        if self.state == "wait" and t - self.since >= self.t.window:
            self.state = "idle"
            return [(self.since + self.t.window, CLICK)]
        return []

    def _stable(self, t: float, down: bool) -> list[tuple[float, str]]:
        self.down = down
        if down and self.state == "idle":
            self.state, self.since = "first", t
        elif down and self.state == "wait":
            self.state = "second"
        elif not down and self.state == "first":
            self.state, self.since = "wait", t
        elif not down and self.state in ("second", "held"):
            done = [(t, DOUBLE)] if self.state == "second" else []
            self.state = "idle"
            return done
        return []


def recognise(presses: list[tuple[float, float]], timing: Timing | None = None) -> list[tuple[float, str]]:
    """Events for a list of presses (time down, time up)."""
    b, out = Button(timing), []
    for down, up in presses:
        out += b.edge(down, True) + b.edge(up, False)
    return out + b.tick(1e12)


@dataclass(frozen=True)
class People:
    """ASSUMED timing of people, not measured. Median in ms and spread of a log-normal distribution."""

    press: tuple[float, float] = (110.0, 0.30)
    gap: tuple[float, float] = (150.0, 0.40)          # between the two presses of a double click
    long: tuple[float, float] = (1100.0, 0.25)
    again: tuple[float, float] = (900.0, 0.45)        # pause before a second single click is wanted


def study(windows, n: int = 20000, seed: int = 5, hold: float = 600.0, people: People | None = None) -> list[dict]:
    """Share of wrong answers for each window. The same people are used for all windows, half of the clicks are followed by another one."""
    p, rng = people or People(), np.random.default_rng(seed)

    def draw(what):
        return rng.lognormal(np.log(what[0]), what[1], n)

    a, b, gap, long, again = draw(p.press), draw(p.press), draw(p.gap), draw(p.long), draw(p.again)
    out = []
    for w in windows:
        t = Timing(window=float(w), hold=hold)
        split = sum([e[1] for e in recognise([(0, a[i]), (a[i] + gap[i], a[i] + gap[i] + b[i])], t)] != [DOUBLE] for i in range(n))
        joined = sum([e[1] for e in recognise([(0, a[i]), (a[i] + again[i], a[i] + again[i] + b[i])], t)] != [CLICK, CLICK] for i in range(n))
        short = sum([e[1] for e in recognise([(0, long[i])], t)] != [LONG] for i in range(n))
        out.append({"window_ms": float(w), "double_wrong": split / n, "two_clicks_wrong": joined / n, "long_wrong": short / n,
                    "click_delay_ms": float(np.median(a) + w)})
    return out
