"""0.4.1: Reifendruck konservativer, STCC ohne Heckflügel, Bremsbalance Lockup-only."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_core.rules import (
    kpa_for_deviation, kpa_for_axle_spread, tyre_window, adjustable_fields,
    Ctx, Finding,
)
from r3e_core import rules as R


def test_kpa_for_deviation_konservativ():
    # 0.25 C/kPa, geklemmt 5..15, gerundet auf 5er
    assert kpa_for_deviation(0) == 5
    assert kpa_for_deviation(4) == 5      # 4*0.25=1 -> lo 5
    assert kpa_for_deviation(20) == 5     # 20*0.25=5
    assert kpa_for_deviation(40) == 10    # 40*0.25=10
    assert kpa_for_deviation(80) == 15    # 80*0.25=20 -> hi 15
    assert kpa_for_deviation(None) == 5


def test_kpa_for_axle_spread_konservativ():
    assert kpa_for_axle_spread(0) == 5
    assert kpa_for_axle_spread(10) == 5   # 10*0.5=5
    assert kpa_for_axle_spread(20) == 10  # 20*0.5=10
    assert kpa_for_axle_spread(40) == 10  # hi


def test_tyre_window_stcc_laguna():
    assert tyre_window("renault laguna", "stcc") == (60, 95)
    assert tyre_window("laguna stcc") == (60, 95)
    assert tyre_window("", "super touring") == (60, 95)
    assert tyre_window("alpine a110", "") == (75, 100)  # Fallback TYRE_IDEAL


def test_adjustable_laguna_kein_heckfluegel():
    f = adjustable_fields("Renault Laguna STCC", "STCC")
    assert "wing_rear" not in f
    assert "wing_front" not in f
    assert "brake_bias" in f
    assert "arb_front" in f


def test_adjustable_stcc_kein_fluegel():
    f = adjustable_fields("", "STCC")
    assert "wing_rear" not in f
    f2 = adjustable_fields("", "Super Touring")
    assert "wing_rear" not in f2


class FakeSession:
    def __init__(self, cols):
        self._cols = cols
    def has(self, name):
        return name in self._cols
    def col(self, name):
        return self._cols.get(name, [])
    def __len__(self):
        return len(next(iter(self._cols.values()))) if self._cols else 0


def test_rule_brakes_lockup_only():
    # 15 Lockups -> Finding, ohne brake_temp-Kanäle
    n = 200
    brake = [0.0] * n
    speed = [100.0] * n
    g_long = [0.0] * n
    for i in range(15):
        brake[i] = 1.0
        g_long[i] = -1.2
    s = FakeSession({"brake": brake, "speed": speed, "g_long": g_long})
    ctx = Ctx()
    out = R.rule_brakes(s, ctx)
    assert len(out) == 1
    assert out[0].rule == "brake_lockups"
    assert out[0].data["lockups"] == 15


def test_rule_brakes_kein_lockup_kein_finding():
    n = 200
    s = FakeSession({"brake": [0.5]*n, "speed": [100.0]*n, "g_long": [-0.3]*n})
    out = R.rule_brakes(s, Ctx())
    assert out == []


if __name__ == "__main__":
    test_kpa_for_deviation_konservativ()
    test_kpa_for_axle_spread_konservativ()
    test_tyre_window_stcc_laguna()
    test_adjustable_laguna_kein_heckfluegel()
    test_adjustable_stcc_kein_fluegel()
    test_rule_brakes_lockup_only()
    test_rule_brakes_kein_lockup_kein_finding()
    print("all 7 tests passed")
