from dataclasses import replace
from math import log10, pi

import numpy as np
import pytest

from beelab.flat import Flat, Node, Radio, Room, bit_error, crossed, example, random_flat, received_dbm, walls
from beelab.network import ATTEMPTS, COMMAND_BYTES, SCAN_MS, Habits, Net

QUIET = Radio(spread_db=0.0)


def demo(habits=None, seed=4, kitchen=True, off="hall lamp"):
    net = Net(example(kitchen=kitchen), "bedroom lamp", habits, seed, "hall lamp")
    before = [net.press().ok for _ in range(2)]
    if off:
        net.switch(off)
    return net, before


# flat ---------------------------------------------------------------------------------------------------------------
def test_walls_counted_on_paper():
    f = example()
    w = walls(f.rooms)
    assert len(w) == 8 and sum(abs(x2 - x1) + abs(y2 - y1) for x1, y1, x2, y2 in w) == pytest.approx(12 + 2 * 4.2 + 2 * 3.4)
    at = {n.name: (n.x, n.y) for n in f.nodes}
    assert crossed(at["bedroom lamp"], at["bridge"], w) == 2
    assert crossed(at["button"], at["hall lamp"], w) == 1
    assert crossed(at["button"], at["bedroom lamp"], w) == 0
    assert crossed(at["bedroom lamp"], at["kitchen lamp"], w) == 2
    for a in at.values():
        for b in at.values():
            assert crossed(a, b, w) == crossed(b, a, w)


def test_path_through_a_corner_is_not_counted_four_times():
    w = walls(example().rooms)
    assert crossed((3, 3.2), (5, 5.2), w) == 2             # exactly through the corner at 4 m, 4.2 m
    assert crossed((3, 3.1), (5, 5.2), w) == crossed((3, 3.3), (5, 5.2), w) == 2


def test_loss_of_free_space_and_of_a_wall():
    assert 20 * log10(4 * pi * 2.45e9 / 299_792_458) == pytest.approx(Radio().loss_1m_db, abs=0.05)
    rooms = (Room("a", 0, 0, 5, 5), Room("b", 5, 0, 5, 5))
    nodes = (Node("1", "lamp", 1, 2), Node("2", "lamp", 2, 2), Node("3", "lamp", 11 - 1e-9, 2))
    thin, thick = (received_dbm(Flat(rooms, nodes, w, QUIET)) for w in ("plasterboard", "concrete"))
    assert thin[0, 1] == thick[0, 1] == pytest.approx(4 - 8 - 40.2)
    assert thin[0, 2] - thick[0, 2] == pytest.approx(12)
    assert thin[0, 1] - thin[0, 2] == pytest.approx(22 + 3)                # ten times farther: 22 dB, one wall: 3 dB
    assert np.array_equal(thin, thin.T)


def test_another_loss_of_the_wall_replaces_the_usual_one():
    usual, same, more = (received_dbm(replace(example("brick"), radio=replace(QUIET, wall_db=db))) for db in (None, 8.0, 18.0))
    a, b = example().index("bedroom lamp"), example().index("bridge")
    assert np.array_equal(usual, same) and usual[a, b] - more[a, b] == pytest.approx(2 * 10)       # two walls, 10 dB more each


def test_bit_error_limits():
    e = bit_error(np.arange(-40, 11))
    assert e[0] == pytest.approx(0.5, abs=0.01)
    assert np.all(np.diff(e) <= 0) and e[-1] < 1e-20


@pytest.mark.parametrize("number", range(40))
def test_random_flats_are_whole(number):
    f = random_flat(np.random.default_rng(number))
    w, h = f.size
    assert sum(r.w * r.h for r in f.rooms) == pytest.approx(w * h)
    assert 45 <= w * h <= 135 and min(min(r.w, r.h) for r in f.rooms) >= 2.5 - 1e-9
    for n in f.nodes:
        r = next(r for r in f.rooms if r.name == n.room)
        assert r.x < n.x < r.x + r.w and r.y < n.y < r.y + r.h
    assert sum(n.kind == "lamp" for n in f.nodes) >= 2 and len({n.name for n in f.nodes}) == len(f.nodes)
    assert sum(n.kind == "lamp" for n in random_flat(np.random.default_rng(number), lamps=3).nodes) == 3


# network ------------------------------------------------------------------------------------------------------------
def test_lamp_off_means_four_tries_and_no_light():
    net, before = demo(Habits(lost_after=3))
    assert before == [True, True]
    p = net.press()
    assert not p.ok and not p.searched
    sent = [e for e in p.events if e.kind == "send"]
    assert len(sent) == ATTEMPTS == 4 and {(e.a, e.b) for e in sent} == {("button", "hall lamp")}
    assert sent[0].ms == pytest.approx((COMMAND_BYTES + 6) * 0.032)


def test_button_finds_a_new_parent_on_the_third_press():
    net, _ = demo(Habits(lost_after=3))
    r = [net.press() for _ in range(4)]
    assert [p.ok for p in r] == [False, False, True, True] and [p.searched for p in r] == [False, False, True, False]
    assert net.names[net.parent] == "bedroom lamp"
    assert net.way(net.parent, net.bridge) == ["bedroom lamp", "kitchen lamp", "bridge"]
    assert r[2].ms > SCAN_MS + 491 and r[3].ms < 200


def test_without_the_kitchen_lamp_nobody_connects_the_rooms():
    net, before = demo(Habits(lost_after=1), kitchen=False)
    assert before == [True, True]
    assert not any(net.press().ok for _ in range(5))
    assert "no route" in [e.kind for e in net.log]


def test_a_button_that_never_looks_waits_for_the_power():
    net, _ = demo(Habits(lost_after=10 ** 6))
    assert not any(net.press().ok for _ in range(5))
    net.switch("hall lamp", True)
    assert net.press().ok and net.names[net.parent] == "hall lamp"


@pytest.mark.parametrize("seed", range(25))
def test_dead_lamp_is_never_used_again(seed):
    net, _ = demo(Habits(), seed)
    done = len(net.log)
    for _ in range(4):
        net.press()
    late = net.log[done:]
    assert not [e for e in late if e.a == "hall lamp" and e.kind in ("send", "confirmed", "ask", "beacon", "joined")]
    t = [e.t for e in late if e.kind == "send"]
    assert t == sorted(t) and net.names[net.parent] != "hall lamp"


def test_line_of_routers_gives_the_only_possible_way():
    places = (("bridge", "bridge", 1), ("a", "lamp", 101), ("b", "lamp", 201), ("c", "lamp", 301), ("button", "button", 303))
    nodes = tuple(Node(name, kind, x, 1) for name, kind, x in places)
    net = Net(Flat((Room("corridor", 0, 0, 400, 2),), nodes, "brick", replace(QUIET, power_dbm=-2)), "a", seed=1)       # weaker, so that 100 m work and 200 m do not
    good = net.good(COMMAND_BYTES)
    assert good[0, 1] > 0.95 and good[0, 2] < 0.01
    assert net.press().ok and net.way(3, 0) == ["c", "b", "a", "bridge"] and net.way(0, 3) == ["bridge", "a", "b", "c"]


def test_direct_way_leaves_the_bridge_out():
    net = Net(example(), "bedroom lamp", Habits(direct=True), 4, "hall lamp")
    p = net.press()
    assert p.ok and "bridge" not in {e.a for e in p.events if e.kind in ("send", "bridge")}


def test_same_seed_same_story():
    a, b = demo(Habits(3))[0], demo(Habits(3))[0]
    assert [a.press() for _ in range(3)] == [b.press() for _ in range(3)]
