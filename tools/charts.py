"""Charts of the README from results.json: python tools/charts.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools/style")]
from wykres import GOLD, GRAY, NAVY, RED, TEAL, okno, plt  # noqa: E402

ASSETS = ROOT / "docs/assets"
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))


def lamps():
    """Share of flats where the button never works again, against the number of smart lamps."""
    fig, axes = plt.subplots(1, 2, figsize=(9.4, 3.9), sharey=True)
    rows = (("looks after 3 presses", "button looks after three presses", NAVY, "o"), ("socket bought later", "the same, one more smart socket in its room", GOLD, "s"),
            ("asks the bridge for an answer", "the same, and it waits for an answer from the bridge", TEAL, "^"))
    for ax, place, title in zip(axes, ("concrete flat", "brick house"), ("Flat, 47 to 131 m², concrete walls", "House, 120 to 335 m², brick walls"), strict=True):
        for k, (name, label, colour, mark) in enumerate(rows):
            data = R["lamps"][place]
            x = [int(n) + .09 * (k - 1) for n in data]
            y = [100 * v[name]["dead"] for v in data.values()]
            err = [[a - 100 * v[name]["dead_95"][0] for a, v in zip(y, data.values(), strict=True)], [100 * v[name]["dead_95"][1] - a for a, v in zip(y, data.values(), strict=True)]]
            ax.errorbar(x, y, yerr=err, color=colour, marker=mark, markersize=6, capsize=3, linewidth=1.8, elinewidth=1.1, label=label)
        ax.set_title(title)
        ax.set_xlabel("smart lamps, one of them loses its power")
        ax.set_xticks([2, 3, 4, 5, 6])
    axes[0].set_ylabel("the button never works again, %")
    axes[0].set_ylim(0)
    axes[1].legend(loc="upper right", fontsize=9)
    okno(fig, ASSETS / "lamps.png", "lamps.csv", "lamp", status=["simulation, 1000 random flats for every point", "bars: 95 % intervals", "only flats where the button worked before and a lamp was its neighbour"])


def button():
    """The price of the double click."""
    rows = R["button"]["per_window"]
    x = [r["window_ms"] for r in rows]
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    ax.plot(x, [100 * r["double_wrong"] for r in rows], color=NAVY, marker="o", label="double click taken for two clicks")
    ax.plot(x, [100 * r["two_clicks_wrong"] for r in rows], color=RED, marker="s", label="two clicks taken for a double click")
    ax.set_ylim(0, 60)
    ax.set_ylabel("wrong answers, %")
    ax.set_xlabel("how long the button waits for a second press, ms")
    ax.axvline(350, color=GRAY, linewidth=1, linestyle="--")
    best = next(r for r in rows if r["window_ms"] == 350)
    ax.annotate(f"350 ms: {100 * best['double_wrong']:.1f} % and {100 * best['two_clicks_wrong']:.1f} %\nbut a single click comes {best['click_delay_ms']:.0f} ms (median)\nafter the finger went down", (350, 2), (375, 26), arrowprops=dict(arrowstyle="->", color="black"), fontsize=10)
    ax.legend(loc="upper right")
    okno(fig, ASSETS / "button.png", "button.csv", "chart", status=["20 000 assumed people", "timing of fingers is assumed, not measured"], szer=1480)


def scenes():
    """The three delayed scenes of the button, each from its own press: as set, and more than 30 s late as in class."""
    fig, ax = plt.subplots(figsize=(9.4, 2.9))
    names = {"Outlet1": "click, relay channel 1", "Outlet2": "double click, relay channel 2", "lamp": "long press, lamp"}
    start = {"Outlet1": 0, "Outlet2": 2, "lamp": 10}
    for row, ((t, device), (late, _)) in enumerate(zip(R["scenes"]["set"], R["scenes"]["late_30_s"], strict=True)):
        wait, extra = t - start[device], late - t
        ax.barh(-row, wait, height=.5, color=GOLD, edgecolor="black", linewidth=.8, label="on, as set" if row == 0 else None)
        ax.barh(-row, extra, left=wait, height=.5, color="#ffffff", edgecolor=RED, hatch="////", linewidth=.8, label="still on in class: more than 30 s longer" if row == 0 else None)
        ax.text(wait + extra + 4, -row, f"set to {wait / 60:.0f} min, in class more than {extra:.0f} s later", va="center", fontsize=9.5)
    ax.set_yticks([0, -1, -2], names.values())
    ax.set_xticks(range(0, 301, 30), [f"{t // 60}:{t % 60:02d}" for t in range(0, 301, 30)])
    ax.set_xlim(0, 320)
    ax.set_xlabel("time after the press, minutes")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="upper right", fontsize=9)
    okno(fig, ASSETS / "scenes.png", "lab5.yaml", "clock", status=["scenes of laboratory 5 with their delays", "30 s: estimated by the group, nobody used a stopwatch"])


if __name__ == "__main__":
    for f in (lamps, button, scenes):
        if sys.argv[1:] in ([], [f.__name__]) or f.__name__ in sys.argv[1:]:
            f()
