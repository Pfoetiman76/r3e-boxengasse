"""Tests: r3e_core.analysis_extra (g-g-Diagramm, Stint-Reifentemperatur)."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from r3e_core.analysis_extra import (
    gg_points, gg_stats, gg_summary_de, wheel_temp_stint, wheel_temp_summary_de,
)


class _Session:
    def __init__(self, cols):
        self.cols = cols

    def has(self, k):
        return k in self.cols

    def col(self, k):
        return self.cols[k]


def _synthetic(n=5000):
    glat = [round(1.4 * math.sin(i / 50.0), 3) for i in range(n)]
    glong = [round(1.3 if i % 500 < 150 else (-1.2 if i % 500 < 300 else 0.3), 3) for i in range(n)]
    speed = [120.0] * n
    glat[10] = glong[10] = 0.0
    speed[10] = 0.0  # Standstill: muss gefiltert werden
    temps = {
        f"tyre_temp_{c}": [40.0 + 0.012 * i + (5.0 if c in ("fl", "rl") else 0.0) for i in range(n)]
        for c in ("fl", "fr", "rl", "rr")
    }
    return _Session({"g_lat": glat, "g_long": glong, "speed": speed, **temps})


def test_gg_points_decimated_and_filtered():
    pts = gg_points(_synthetic())
    assert 0 < len(pts) <= 3000
    assert (0.0, 0.0) not in pts  # Standstill raus


def test_gg_stats_values():
    st = gg_stats(gg_points(_synthetic()))
    assert st is not None
    assert st["max_lat_g"] > 1.0
    assert st["max_brake_g"] > 1.0
    assert st["max_accel_g"] > 0.2
    assert 0 < st["near_limit_pct"] <= 100


def test_wheel_temp_stint():
    w = wheel_temp_stint(_synthetic())
    assert w is not None and w["buckets"] == 200
    fl = [v for v in w["series"]["fl"] if v is not None]
    assert fl[-1] > fl[0] + 30  # klarer Aufwärmverlauf


def test_summaries_de():
    st = gg_stats(gg_points(_synthetic()))
    assert "Max. Querg" in gg_summary_de(st)
    assert "FL" in wheel_temp_summary_de(wheel_temp_stint(_synthetic()))


def test_missing_channels():
    assert gg_points(_Session({"g_lat": [None] * 10})) == []
    assert gg_stats([]) is None
    assert wheel_temp_stint(_Session({})) is None
    assert "Keine" in gg_summary_de(None)


if __name__ == "__main__":
    for name, fn in sorted({k: v for k, v in list(globals().items())
                            if k.startswith("test_") and callable(v)}.items()):
        fn()
        print(f"{name} OK")
    print("ALL_TESTS_DONE")
