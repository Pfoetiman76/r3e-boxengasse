"""0.4.2: Pro-Rad-Reifendruck-Advice bei Links/Rechts-Schere."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_core.rules import norm_field, kpa_for_deviation, Ctx
from r3e_core import rules as R


def test_norm_field():
    assert norm_field("pressure_fl") == "pressure_front"
    assert norm_field("pressure_fr") == "pressure_front"
    assert norm_field("pressure_rl") == "pressure_rear"
    assert norm_field("pressure_rr") == "pressure_rear"
    assert norm_field("camber_fl") == "camber_front"
    assert norm_field("pressure_front") == "pressure_front"
    assert norm_field("arb_front") == "arb_front"
    assert norm_field("") == ""


class FakeSession:
    def __init__(self, cols):
        self._cols = cols
    def has(self, name):
        return name in self._cols
    def col(self, name):
        return self._cols.get(name, [])
    def __len__(self):
        return 100


def _session_with_side_split(left_hot=True):
    n = 200
    speed = [80.0] * n
    cols = {"speed": speed}
    for c in ("fl", "fr", "rl", "rr"):
        cols[f"tyre_temp_{c}"] = [0.0] * n
    # left hot: fl=90, rl=85, fr=70, rr=68
    l_temp = 90.0 if left_hot else 70.0
    r_temp = 70.0 if left_hot else 90.0
    cols["tyre_temp_fl"] = [l_temp] * n
    cols["tyre_temp_rl"] = [l_temp - 5] * n
    cols["tyre_temp_fr"] = [r_temp] * n
    cols["tyre_temp_rr"] = [r_temp - 2] * n
    return FakeSession(cols)


def test_tyre_temp_side_pro_rad():
    s = _session_with_side_split(left_hot=True)
    ctx = Ctx()
    findings = R.rule_tyre_temps(s, ctx)
    side = [f for f in findings if f.rule == "tyre_temp_side"]
    assert len(side) == 1
    d = side[0].data
    assert d["hotter"] == "left"
    assert d["colder"] == "right"
    assert d["kpa"] >= 5
    # Advice-Text nennt pro-Rad-Kürzel
    txt = side[0].actions[0]["de"]
    assert "VL+HL" in txt and "VR+HR" in txt


def test_tyre_temp_side_rechts_heiss():
    s = _session_with_side_split(left_hot=False)
    findings = R.rule_tyre_temps(s, Ctx())
    side = [f for f in findings if f.rule == "tyre_temp_side"]
    assert side[0].data["hotter"] == "right"


if __name__ == "__main__":
    test_norm_field()
    test_tyre_temp_side_pro_rad()
    test_tyre_temp_side_rechts_heiss()
    print("all 3 tests passed")
