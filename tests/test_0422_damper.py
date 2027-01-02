"""0.4.2.2: damper_* in Whitelist für STCC/Laguna/Universal."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from r3e_core.rules import adjustable_fields, UNIVERSAL_FIELDS


def test_universal_hat_damper():
    for f in ("damper_front_rebound", "damper_rear_rebound",
              "damper_front_bump", "damper_rear_bump"):
        assert f in UNIVERSAL_FIELDS, f


def test_laguna_hat_damper():
    f = adjustable_fields("Renault Laguna STCC", "STCC")
    assert "damper_front_rebound" in f
    assert "damper_rear_bump" in f
    assert "wing_rear" not in f


def test_stcc_hat_damper_kein_fluegel():
    f = adjustable_fields("", "STCC")
    assert "damper_front_bump" in f
    assert "wing_rear" not in f


if __name__ == "__main__":
    test_universal_hat_damper()
    test_laguna_hat_damper()
    test_stcc_hat_damper_kein_fluegel()
    print("all 3 tests passed")
