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


def _session_gg_wheel(n=4000):
    import math
    def ramp(end):
        return [40.0 + (end - 40.0) * (i / n) for i in range(n)]
    cols = {
        "g_lat": [round(1.4 * math.sin(i / 50.0), 3) for i in range(n)],
        "g_long": [round(0.6 if i % 400 < 100 else (-0.7 if i % 400 < 200 else 0.2), 3) for i in range(n)],
        "speed": [120.0] * n,
        "tyre_temp_fl": ramp(120), "tyre_temp_fr": [v - 9 for v in ramp(120)],
        "tyre_temp_rl": ramp(75), "tyre_temp_rr": ramp(75),
    }
    return _Session(cols)


def test_rule_wheel_temp_detail_hot_trend_and_side():
    from r3e_core.rules import rule_wheel_temp_detail, Ctx
    findings = rule_wheel_temp_detail(_session_gg_wheel(), Ctx())
    assert any(f.rule == "wheel_temp_trend" and f.data["direction"] == "hot"
               and f.data["axle"] == "front" for f in findings)
    assert any(f.rule == "wheel_side_hot" and f.data["axle"] == "front" for f in findings)


def test_rule_wheel_temp_detail_cold_flat():
    from r3e_core.rules import rule_wheel_temp_detail, Ctx
    s = _session_gg_wheel()
    flat = [50.0] * len(s.cols["g_lat"])
    for c in ("tyre_temp_fl", "tyre_temp_fr", "tyre_temp_rl", "tyre_temp_rr"):
        s.cols[c] = list(flat)
    findings = rule_wheel_temp_detail(s, Ctx())
    assert any(f.rule == "wheel_temp_trend" and f.data["direction"] == "cold" for f in findings)


def test_rule_gg_usage_brake_margin():
    from r3e_core.rules import rule_gg_usage, Ctx
    findings = rule_gg_usage(_session_gg_wheel(), Ctx())
    assert any(f.rule == "gg_brake_margin" for f in findings)


def test_advice_wheel_temp_trend_and_no_gg_advice():
    from r3e_core.rules import rule_wheel_temp_detail, rule_gg_usage, Ctx
    from r3e_core.advice import build_advice
    findings = rule_wheel_temp_detail(_session_gg_wheel(), Ctx()) + rule_gg_usage(_session_gg_wheel(), Ctx())
    out = build_advice(findings, chassis={}, tires={"pressure_front": 1.9})
    assert any(a["field"] == "pressure_front" and "erhöhen" in a["text"]["de"] for a in out)
    # g-g-Fundstellen sind Fahrer-Befunde: niemals Setup-Advice
    assert not [a for a in out if str(a.get("rule", "")).startswith("gg_")]


if __name__ == "__main__":
    for name, fn in sorted({k: v for k, v in list(globals().items())
                            if k.startswith("test_") and callable(v)}.items()):
        fn()
        print(f"{name} OK")
    print("ALL_TESTS_DONE")
