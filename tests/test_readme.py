"""The numbers on the page are the numbers in results.json."""
import json
from pathlib import Path

import pytest
import results

from beelab.flat import WALL_DB, Radio
from beelab.network import ANSWER_WAIT_MS, ROUTE_WAIT_MS, Habits
from beelab.study import PAUSE_MS, study

ROOT = Path(__file__).parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
BRICK, CONCRETE, LAMPS = R["helps brick"], R["helps concrete"], R["lamps"]["concrete flat"]
SEARCH, THREE, NEVER, SOCKET = "looks after 1 press", "looks after 3 presses", "never looks", "never looks, paired through a socket"


def share(row: dict, what: str = "dead_flats") -> str:
    return f"{row[what]} of {row['flats']}"


def numbers() -> list[str]:
    film, t = R["film"]["with_kitchen_lamp"]["presses_after"], R["film"]["with_kitchen_lamp"]["third_press_begins_ms"]
    ways = R["film"]["ways_of_400_random_draws_of_the_furniture"]
    errors = R["frames"]["unseen_damage_48_bytes"]
    window = next(r for r in R["button"]["per_window"] if r["window_ms"] == 350)
    other = {w: R["walls"][w]["other"] for w in ("brick", "concrete")}
    three = LAMPS["3"][THREE]
    matter = {name: f"{100 * v['2']['dead']:.1f}" for name, v in R["assumptions"].items()}
    far, layers = R["signal"]["without_walls"], R["frames"]["bytes_of_one_click"]
    return [
        f"In {BRICK[SEARCH]['flats']} random brick flats", f"{BRICK[SEARCH]['ms_median'] / 1000:.2f} s", f"{BRICK[THREE]['ms_median'] / 1000:.1f} s", f"{BRICK[SOCKET]['ms_median'] / 1000:.2f} s",
        share(BRICK[SEARCH]), share(BRICK[NEVER]), share(CONCRETE[SEARCH]), share(CONCRETE[THREE]), share(CONCRETE[NEVER]), share(CONCRETE[SOCKET]),
        *[f"{100 * LAMPS[n][THREE]['dead']:.1f} %" for n in ("2", "4", "6")], f"{three['dead_although_there_is_a_way']} of the {three['dead_flats']} buttons",
        *[f"{round(o['at_once'] * o['flats'])} of {o['flats']}" for o in other.values()],
        f"after {film[0]['ms']} ms", f"{film[2]['ms']} ms", f"{film[3]['ms']} ms again", f"In {ways['bedroom lamp > bridge']} of 400", f"in {ways['bedroom lamp > kitchen lamp > bridge']} through the kitchen",
        f"{errors['4_possible']:,}", f"{errors['4']:,}", f"{100 * window['double_wrong']:.1f} %", f"{100 * window['two_clicks_wrong']:.1f} %", f"{window['click_delay_ms']:.0f} ms",
        f"{R['ready']['later_ms_median']:.0f} ms in the median flat", f"{R['frames']['sizes']['toggle']['encrypted']} bytes", f"{R['frames']['sizes']['toggle']['on_the_air_us'] / 1000:.1f} ms on the air",
        f"0 to {t['scan']} ms", f"{t['scan']} to {t['beacon']} ms", f"{t['beacon']} to {t['joined']} ms", f"{t['old way']} to {t['ask']} ms", f"{t['ask']} to {t['answer']} ms", f"{t['answer']} to {t['light']} ms",
        f"{R['film']['join_wait_ms']:.0f} ms of this", f"{layers['MAC']} for one hop, {layers['NWK']} for the whole way, {layers['SEC']} for counter", f"{layers['APS']} for the part of the device",
        f"the {matter['as assumed']} % become {matter['wall 12 dB']} or {matter['wall 18 dB']} %", f"(-90 instead of -96 dBm) {matter['noise -90 dBm']} %",
        f"only at {far['signal_falls_to_the_noise_at_m']} m, and {100 * far['frames_that_arrive_there']:.0f} % of the frames", "{} to {} rooms".format(*R["ready"]["rooms_min_max"]),
        f"on average {R['ready']['rooms_mean']:.0f} rooms and {R['ready']['lamps_mean']:.0f} smart lamps",
    ]


def assumed() -> list[str]:
    """Every value that the code calls ASSUMED, in the words of the page."""
    radio, habits = Radio(), Habits()
    return [
        "loss of a wall ({:.0f}, {:.0f} and {:.0f} dB)".format(*WALL_DB.values()), f"noise ({radio.noise_dbm:.0f} dBm)", f"furniture (spread {radio.spread_db:.0f} dB)", f"sending power ({radio.power_dbm:.0f} dBm)",
        f"antennas ({radio.antennas_db:.0f} dB)", f"loss with distance (exponent {radio.exponent})", "wait that grows with every repeat", f"patience of the devices ({ROUTE_WAIT_MS / 1000:.0f} and {ANSWER_WAIT_MS / 1000} s)",
        f"{habits.wake_ms:.0f} ms until the button is awake", f"{habits.bridge_ms:.0f} ms for the bridge", f"{PAUSE_MS / 1000:.0f} s between two presses", "timing of the fingers",
    ]


@pytest.mark.parametrize("text", numbers() + assumed())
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


@pytest.mark.parametrize("part", ["frames", "film", "signal", "ready", "scenes"])
def test_part_of_the_results_is_not_old(part):
    """The quick parts of tools/results.py are calculated again and compared with the file."""
    assert json.loads(json.dumps(results.PARTS[part]())) == R[part]


def test_first_screen_can_be_repeated():
    """1000 flats, three buttons: 0.72 s, 4.7 s and the smart socket."""
    assert study(results.FLATS, "brick", (SEARCH, THREE, SOCKET)) == {name: BRICK[name] for name in (SEARCH, THREE, SOCKET)}


def test_assumptions_start_from_the_values_of_the_page():
    assert R["assumptions"]["as assumed"] == {n: LAMPS[n][THREE] for n in ("2", "6")}
