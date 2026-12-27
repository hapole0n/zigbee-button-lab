import pytest

from beelab.network import Habits
from beelab.study import VARIANTS, interval, scene, study, trial


def test_interval_known_answers():
    assert interval(0, 10) == pytest.approx((0, 0.2775), abs=1e-4)
    assert interval(5, 10) == pytest.approx((0.2366, 0.7634), abs=1e-4)
    assert interval(10, 10)[1] == pytest.approx(1)


def test_what_the_habits_of_the_button_change():
    r = study(40, "brick", VARIANTS)
    n = {v["flats"] for v in r.values()}
    assert len(n) == 1 and n.pop() > 30                                                     # the same flats for everybody
    assert r["never looks"]["dead"] == 1.0
    assert r["never looks, paired through a socket"]["at_once"] == 1.0
    assert r["looks after 1 press"]["healed_ms_median"] < 1000 < 4000 < r["looks after 3 presses"]["healed_ms_median"] < 6000
    assert r["looks after 3 presses"]["at_once"] == 0.0


def test_nothing_happens_when_nobody_touches_the_switch():
    assert study(30, "brick", off="none")["looks after 3 presses"]["at_once"] == 1.0


def test_trial_counts_presses_from_the_switch():
    flat, lamp, target = next(s for s in map(lambda k: scene(k, "brick"), range(20)) if s)
    assert lamp != target
    a, b = (trial(flat, lamp, target, lamp, Habits(lost_after=k), 1) for k in (1, 3))
    assert (a.presses, b.presses) == (1, 3) and b.ms - a.ms == pytest.approx(4000, abs=300)
