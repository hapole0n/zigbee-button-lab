"""The numbers on the page are the numbers in results.json."""
import json
from pathlib import Path

import pytest

from beelab.flat import example
from beelab.network import Habits, Net

ROOT = Path(__file__).parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
BRICK, CONCRETE, LAMPS = R["helps brick"], R["helps concrete"], R["lamps"]["concrete flat"]
SEARCH, THREE, NEVER, SOCKET = "looks after 1 press", "looks after 3 presses", "never looks", "never looks, paired through a socket"


def share(row: dict, what: str = "dead_flats") -> str:
    return f"{row[what]} of {row['flats']}"


def numbers() -> list[str]:
    film = R["film"]["with_kitchen_lamp"]["presses_after"]
    ways = R["film"]["ways_of_400_random_draws_of_the_furniture"]
    errors = R["frames"]["unseen_damage_48_bytes"]
    window = next(r for r in R["button"]["per_window"] if r["window_ms"] == 350)
    other = {w: R["walls"][w]["other"] for w in ("brick", "concrete")}
    three = LAMPS["3"][THREE]
    return [
        f"In {BRICK[SEARCH]['flats']} random brick flats", f"{BRICK[SEARCH]['ms_median'] / 1000:.2f} s", f"{BRICK[THREE]['ms_median'] / 1000:.1f} s", f"{BRICK[SOCKET]['ms_median'] / 1000:.2f} s",
        share(BRICK[SEARCH]), share(BRICK[NEVER]), share(CONCRETE[SEARCH]), share(CONCRETE[THREE]), share(CONCRETE[NEVER]), share(CONCRETE[SOCKET]),
        *[f"{100 * LAMPS[n][THREE]['dead']:.1f} %" for n in ("2", "4", "6")], f"{three['dead_although_there_is_a_way']} of the {three['dead_flats']} buttons",
        *[f"{round(o['at_once'] * o['flats'])} of {o['flats']}" for o in other.values()],
        f"after {film[0]['ms']} ms", f"{film[2]['ms']} ms", f"{film[3]['ms']} ms again", f"In {ways['bedroom lamp > bridge']} of 400", f"in {ways['bedroom lamp > kitchen lamp > bridge']} through the kitchen",
        f"{errors['4_possible']:,}", f"{errors['4']:,}", f"{100 * window['double_wrong']:.1f} %", f"{100 * window['two_clicks_wrong']:.1f} %", f"{window['click_delay_ms']:.0f} ms",
        f"{R['ready']['later_ms_median']:.0f} ms in the median flat", f"{R['frames']['sizes']['toggle']['encrypted']} bytes", f"{R['frames']['sizes']['toggle']['on_the_air_us'] / 1000:.1f} ms on the air",
    ]


@pytest.mark.parametrize("text", numbers())
def test_number_is_on_the_page(text):
    assert text in (ROOT / "README.md").read_text(encoding="utf-8")


def test_both_languages_have_the_same_numbers():
    import re
    found = []
    for name in ("README.md", "README.pl.md"):
        text = (ROOT / name).read_text(encoding="utf-8").split("```")[0::2]
        text = " ".join(text).replace("\u00a0", " ")
        text = re.sub(r"\]\([^)]*\)", "]", text)
        text = re.sub(r"(?<=\d)[ ,](?=\d{3}(?!\d))", "", text)
        found.append(sorted(re.findall(r"\d+(?:[.,]\d+)?", text.replace(",", "."))))
    assert found[0] == found[1]


def test_results_can_be_repeated():
    net = Net(example(), "bedroom lamp", Habits(lost_after=3), R["film"]["seed"], "hall lamp")
    assert [round(net.press().ms) for _ in range(2)] == R["film"]["with_kitchen_lamp"]["before_ms"]
