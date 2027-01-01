import pytest

from beelab.button import CLICK, DOUBLE, LONG, Button, Timing, recognise, study

T = Timing(window=300, hold=600)


def names(presses, t=T):
    return [e[1] for e in recognise(presses, t)]


def test_three_kinds_and_their_times():
    assert recognise([(0, 100)], T) == [(400, CLICK)]                     # waits 300 ms after the release
    assert recognise([(0, 100), (250, 340)], T) == [(340, DOUBLE)]        # no waiting
    assert recognise([(0, 2000)], T) == [(600, LONG)]                     # does not wait for the release


@pytest.mark.parametrize(("gap", "want"), [(299, [DOUBLE]), (300, [CLICK, CLICK]), (900, [CLICK, CLICK])])
def test_limit_of_the_window(gap, want):
    assert names([(0, 100), (100 + gap, 200 + gap)]) == want


@pytest.mark.parametrize(("length", "want"), [(599, CLICK), (600, LONG)])
def test_limit_of_the_long_press(length, want):
    assert names([(0, length)]) == [want]


def test_bouncing_contact():
    b, out = Button(T), []
    for t, down in [(0, True), (1, False), (2, True), (4, False), (5, True), (100, False), (101, True), (103, False)]:
        out += b.edge(t, down)
    assert out + b.tick(5000) == [(403, CLICK)]


def test_sequence_of_all_kinds():
    assert names([(0, 90), (2000, 2090), (2200, 2300), (5000, 5900), (8000, 8080)]) == [CLICK, DOUBLE, LONG, CLICK]


def test_longer_window_splits_fewer_doubles_and_joins_more_clicks():
    r = study([100, 200, 400, 800], n=600)
    assert all(a["double_wrong"] >= b["double_wrong"] for a, b in zip(r, r[1:], strict=False))
    assert all(a["two_clicks_wrong"] <= b["two_clicks_wrong"] for a, b in zip(r, r[1:], strict=False))
    assert [round(x["click_delay_ms"] - r[0]["click_delay_ms"]) for x in r] == [0, 100, 300, 700]
