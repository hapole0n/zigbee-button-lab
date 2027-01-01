"""The network: confirmations and repeats on every hop, routes, a sleeping button with one parent, and the search for a new one.

Times in milliseconds. Constants of IEEE 802.15.4 and Zigbee are from knowledge of the public standards. How a button behaves
after lost messages differs between products, so it is a parameter (Habits) and not a fact.
"""
from __future__ import annotations

import heapq
from dataclasses import dataclass, field

import numpy as np

from .flat import Flat, bit_error, received_dbm
from .frames import BYTE_US, PHY_BYTES, Command, Security, build

COMMAND_BYTES = len(build(Command("toggle"), Security(bytes(16))))      # 48, from the builder of the frames
COLOUR_BYTES = len(build(Command("colour", (0, 0, 0)), Security(bytes(16))))
ROUTE_BYTES = 45                                                        # route request or answer, encrypted
BEACON_BYTES, REJOIN_BYTES = 28, 44
CONFIRM_BYTES = 5
ATTEMPTS = 4                                                            # one try and three repeats
WAIT_CONFIRM_MS = 0.864
SCAN_MS = 15.36 * (2 ** 3 + 1)                                          # one channel
CHANNELS = 16
JOIN_WAIT_MS = 491.5                                                    # the button asks for its answer after this time
ROUTE_WAIT_MS = 1000.0                                                  # ASSUMED patience of a sender without a route
ANSWER_WAIT_MS = 1600.0                                                 # ASSUMED patience of a button that asks the far end
ANSWER_BYTES = 45
MAX_JOIN_COST = 3


@dataclass(frozen=True)
class Habits:
    """ASSUMED behaviour of the products."""

    lost_after: int = 1             # the button looks for a new parent after so many presses without a confirmation
    wake_ms: float = 5.0
    bridge_ms: float = 40.0         # the bridge decides what the click means, without a cloud
    direct: bool = False            # True: the button speaks to the lamp itself, the bridge is not needed
    asks: bool = False              # True: the button waits for an answer from the far end, not only from its neighbour


@dataclass(frozen=True)
class Event:
    t: float
    kind: str                       # wake, send, lost, confirmed, ask, answer, scan, beacon, joined, nobody, no route, bridge, light, silent
    a: str = ""
    b: str = ""
    ms: float = 0.0


@dataclass
class Press:
    ok: bool
    ms: float                       # from the press to the light, or until everybody has given up
    searched: bool = False
    events: list[Event] = field(default_factory=list)


class Net:
    """One flat with its routes. switch() changes the power of a lamp, press() sends a command from the button to a lamp."""

    def __init__(self, flat: Flat, target: str, habits: Habits | None = None, seed: int = 0, parent: str | None = None):
        self.flat, self.habits, self.t = flat, habits or Habits(), 0.0
        self.names = [n.name for n in flat.nodes]
        self.kinds = [n.kind for n in flat.nodes]
        self.on = [n.on for n in flat.nodes]
        self.rng = np.random.default_rng([seed, 77])
        self.dbm = received_dbm(flat, seed)
        self.ber = bit_error(self.dbm - flat.radio.noise_dbm)
        ok = self.good(COMMAND_BYTES)
        with np.errstate(divide="ignore"):
            self.cost = np.clip(np.round(1 / np.maximum(ok, 1e-9) ** 4), 1, 7)
        self.button, self.bridge, self.target = self.kinds.index("button"), self.kinds.index("bridge"), self.names.index(target)
        self.next: dict[tuple[int, int], int] = {}
        self.log: list[Event] = []
        self.unanswered = 0
        self.useless: set[int] = set()          # neighbours that took a message which nobody answered (only with Habits.asks)
        best = self.candidates(range(len(self.names)))
        self.parent = self.names.index(parent) if parent else (best[0] if best else None)

    # radio ------------------------------------------------------------------------------------------------------------
    def good(self, size: int) -> np.ndarray:
        """Chance that a frame of this size arrives without a wrong bit."""
        return (1 - self.ber) ** (8 * (size + PHY_BYTES))

    def note(self, kind: str, a: int | None = None, b: int | None = None, ms: float = 0.0):
        self.log.append(Event(self.t, kind, "" if a is None else self.names[a], "" if b is None else self.names[b], ms))

    def hears(self, a: int, b: int, size: int) -> bool:
        return self.on[a] and self.on[b] and self.rng.random() < (1 - self.ber[a, b]) ** (8 * (size + PHY_BYTES))

    def hop(self, a: int, b: int, size: int = COMMAND_BYTES) -> bool:
        """One hop: wait for a free channel, send, wait for the confirmation, up to four times. True: b has the frame."""
        air = (size + PHY_BYTES) * BYTE_US / 1000
        arrived = False
        for i in range(ATTEMPTS):
            # ASSUMED: the wait grows with every repeat, from 2^3 to 2^5 steps. As far as known, the standard starts every repeat with
            # 2^3 again. The film would then give up after 20 ms instead of 28 and find its light after 835 ms instead of 855.
            self.t += self.rng.integers(2 ** min(3 + i, 5)) * 0.32 + 0.128 + 0.192
            self.note("send", a, b, air)
            self.t += air
            now = self.hears(a, b, size)
            arrived |= now
            if now and self.hears(b, a, CONFIRM_BYTES):
                self.t += 0.192 + (CONFIRM_BYTES + PHY_BYTES) * BYTE_US / 1000
                self.note("confirmed", b, a)
                return True
            self.t += WAIT_CONFIRM_MS
            self.note("lost", a, b)
        return arrived

    # routes -----------------------------------------------------------------------------------------------------------
    def find_route(self, src: int, dst: int) -> bool:
        """Route request to everybody, every router passes it on once more when it got a cheaper one, the receiver answers."""
        air = (ROUTE_BYTES + PHY_BYTES) * BYTE_US / 1000
        for _ in range(3):
            start = self.t
            best, came, arrivals = {src: 0.0}, {}, []
            queue = [(start, 0, src)]
            serial = 1
            while queue:
                t, _, u = heapq.heappop(queue)
                self.log.append(Event(t, "ask", self.names[u], "", air))
                for v in range(len(self.names)):
                    if v == u or self.kinds[v] == "button" or not self.hears(u, v, ROUTE_BYTES):
                        continue
                    c = best[u] + self.cost[u, v]
                    if c >= best.get(v, np.inf):
                        continue
                    best[v], came[v] = c, u
                    if v == dst:
                        path = [v]
                        while path[-1] != src:
                            path.append(came[path[-1]])
                        arrivals.append((t + air, path[::-1]))
                    else:
                        heapq.heappush(queue, (t + air + 2 * self.rng.integers(1, 65), serial, v))
                        serial += 1
            for t, path in arrivals:                                  # the first answer that comes back decides
                self.t = t
                if all(self.hop(b, a, ROUTE_BYTES) for a, b in zip(path[-2::-1], path[:0:-1], strict=True)):
                    for a, b in zip(path, path[1:], strict=False):
                        self.next[a, dst] = b
                        self.next[b, src] = a
                    self.log.append(Event(self.t, "answer", self.names[dst], self.names[src]))
                    return True
            self.t = start + ROUTE_WAIT_MS
        self.note("no route", src, dst)
        return False

    def send(self, src: int, dst: int, size: int = COMMAND_BYTES) -> bool:
        """From router to router. A broken hop is reported to the first sender, who asks for a new route, twice at most."""
        for _ in range(3):
            if src == dst:
                return True
            if (src, dst) not in self.next and not self.find_route(src, dst):
                return False
            here, seen = src, {src}
            while here != dst:
                to = self.next.get((here, dst))
                if to is None or to in seen or not self.hop(here, to, size):
                    self.next = {k: v for k, v in self.next.items() if k[1] != dst}
                    break
                here = to
                seen.add(here)
            if here == dst:
                return True
        return False

    # button -----------------------------------------------------------------------------------------------------------
    def candidates(self, who) -> list[int]:
        """Possible parents, best link first. Neighbours without a way come last."""
        b = self.button
        fit = [i for i in who if self.kinds[i] != "button" and self.on[i] and self.cost[b, i] <= MAX_JOIN_COST]
        return sorted(fit, key=lambda i: (i in self.useless, -self.dbm[b, i]))

    def search(self) -> bool:
        """The button listens for beacons on its channel, then on all channels, and joins the router it hears best."""
        for channels in (1, CHANNELS):
            self.note("scan", self.button, ms=channels * SCAN_MS)
            self.t += channels * SCAN_MS
            heard = [i for i in range(len(self.names)) if i != self.button and self.hears(self.button, i, 10) and self.hears(i, self.button, BEACON_BYTES)]
            for i in heard:
                self.note("beacon", i, self.button)
            for i in self.candidates(heard):
                if self.hop(self.button, i, REJOIN_BYTES):
                    self.t += JOIN_WAIT_MS
                    if self.hop(self.button, i, 12) and self.hop(i, self.button, REJOIN_BYTES):
                        self.parent = i
                        self.note("joined", self.button, i)
                        return True
        self.note("nobody", self.button)
        return False

    def deliver(self) -> bool:
        """The way after the parent has the frame: bridge and back to the lamp, or directly to the lamp."""
        if self.habits.direct:
            done = self.send(self.parent, self.target)
        else:
            done = self.send(self.parent, self.bridge)
            if done:
                self.note("bridge", self.bridge, ms=self.habits.bridge_ms)
                self.t += self.habits.bridge_ms
                done = self.send(self.bridge, self.target, COLOUR_BYTES)
        self.note("light" if done else "silent", self.target)
        return done

    def answered(self) -> bool:
        """The answer of the far end on its way back to the button."""
        return self.send(self.target if self.habits.direct else self.bridge, self.parent, ANSWER_BYTES) and self.hop(self.parent, self.button, ANSWER_BYTES)

    def press(self) -> Press:
        start, first, searched = self.t, len(self.log), False
        self.note("wake", self.button)
        self.t += self.habits.wake_ms
        there = self.parent is not None and self.hop(self.button, self.parent)
        if not there and self.unanswered + 1 >= self.habits.lost_after:
            searched = True
            there = self.search() and self.hop(self.button, self.parent)
        ok = there and self.deliver()
        light = self.t
        if not there:
            self.note("silent", self.target)
        if self.habits.asks and there and not (ok and self.answered()):
            self.t = max(self.t, start + ANSWER_WAIT_MS)
            self.useless.add(self.parent)
            self.parent, there = None, False
        elif ok:
            self.useless.clear()
        self.unanswered = 0 if there else self.unanswered + 1
        return Press(ok, light - start, searched, self.log[first:])

    def connected(self) -> bool:
        """Is there any chain of good links from the button to the bridge and from there to the lamp?"""
        good = (self.cost <= MAX_JOIN_COST) & np.outer(self.on, self.on)
        reach, todo = {self.bridge}, [self.bridge]
        while todo:
            u = todo.pop()
            for v in np.flatnonzero(good[u]):
                if v not in reach and self.kinds[v] != "button":
                    reach.add(int(v))
                    todo.append(int(v))
        return self.target in reach and any(good[self.button, i] for i in reach)

    def switch(self, name: str, on: bool = False):
        """The wall switch: the lamp has no power, its radio is silent and nobody is told."""
        self.on[self.names.index(name)] = on

    def way(self, a: int, b: int) -> list[str]:
        """Names on the present route, empty without a route."""
        out = [a]
        while out[-1] != b:
            n = self.next.get((out[-1], b))
            if n is None or n in out:
                return []
            out.append(n)
        return [self.names[i] for i in out]
