from itertools import product
from pathlib import Path

import pytest

from beelab.cli import main
from beelab.scenes import Step, load, run

LAB = load(Path(__file__).parent.parent / "data" / "lab5.yaml")
SCENES = LAB["scenes"]
ALL_ON = dict.fromkeys(LAB["devices"], "on")


@pytest.mark.parametrize("start", list(product(["on", "off"], repeat=2)))
def test_scene_with_on_and_off_always_ends_with_off(start):
    """Seen in class: the double click did not toggle the relay, both channels were off whatever they were before."""
    steps, end = run(SCENES, [(0, "double")], ["2tap_OFF_ON"], dict(zip(["Outlet1", "Outlet2"], start, strict=True)))
    assert end == {"Outlet1": "off", "Outlet2": "off"} and [s.state for s in steps] == ["on", "on", "off", "off"]


def test_delays_of_one_two_and_three_minutes():
    use = ["1tap_off_1min", "2tap_off_2min", "Hold_3min_off"]
    steps, end = run(SCENES, [(0, "click"), (2, "double"), (10, "long")], use, ALL_ON)
    assert steps == [Step(60, use[0], "Outlet1", "off"), Step(122, use[1], "Outlet2", "off"), Step(190, use[2], "lamp", "off")]
    assert set(end.values()) == {"off"}
    assert [s.t for s in run(SCENES, [(0, "click")], use, ALL_ON, late=30)[0]] == [90]


def test_every_scene_is_understood():
    for name, s in SCENES.items():
        steps, _ = run(SCENES, [(0, s["press"])], [name])
        assert steps and {x.device for x in steps} <= set(LAB["devices"]) and all(isinstance(x.state, str) for x in steps)


def test_one_press_starts_every_scene_that_waits_for_it():
    steps, end = run(SCENES, [(0, "click")], ["1tap_ON", "blue"])
    assert {s.scene for s in steps} == {"1tap_ON", "blue"} and end == {"Outlet1": "on", "lamp": "blue 25 %"}


@pytest.mark.parametrize(("words", "text"), [
    (["heal"], "way: button > bedroom lamp > kitchen lamp > bridge"), (["heal", "--no-kitchen", "--events"], "no route"),
    (["frame", "colour", "11469", "5243", "5"], "colour x"), (["frame", "on", "--open"], "30 bytes"),
    (["scenes", "--late", "30"], "3:40"), (["heal", "--events"], "ask        bedroom lamp"), (["button", "--people", "200"], "window 300 ms"), (["study", "--flats", "3"], "at_once"),
])
def test_command_line(words, text, capsys, monkeypatch):
    monkeypatch.chdir(Path(__file__).parent.parent)
    main(words)
    assert text in capsys.readouterr().out


def test_events_are_printed_in_the_order_of_time(capsys):
    main(["heal", "--events"])
    for press in capsys.readouterr().out.split("press ")[1:]:
        t = [float(line.split()[0]) for line in press.splitlines()[1:] if line.startswith("   ")]
        assert len(t) > 5 and t == sorted(t)


def test_command_line_explains_what_it_built(capsys):
    main(["frame", "off"])
    first = capsys.readouterr().out.splitlines()[0]
    main(["explain", first, "--key", bytes(range(0xC0, 0xD0)).hex()])
    assert "off" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["explain", first[:-2] + "00"])
