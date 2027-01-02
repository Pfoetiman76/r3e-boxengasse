"""0.4.3: is_fwd über r3e_vehicles.json."""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from r3e_core import rules as R


def test_is_fwd_laguna():
    # direkt mit DB (liegt in assets/)
    assert R.vehicle_drive("Renault Laguna Super Touring") == "fwd"
    assert R.is_fwd("Renault Laguna Super Touring") is True


def test_is_fwd_rwd():
    assert R.vehicle_drive("Alpine A110 Cup") == "rwd"
    assert R.is_fwd("Alpine A110 Cup") is False


def test_is_fwd_awd_not_fwd():
    assert R.vehicle_drive("Mercedes 190E Evo II") == "awd"
    assert R.is_fwd("Mercedes 190E Evo II") is False


def test_is_fwd_fallback_hints():
    assert R.is_fwd("Renault Clio Cup") is True  # via DB oder Hint
    assert R.is_fwd("irgendwas mx-5") is True   # Namens-Hint


if __name__ == "__main__":
    test_is_fwd_laguna()
    test_is_fwd_rwd()
    test_is_fwd_awd_not_fwd()
    test_is_fwd_fallback_hints()
    print("all 4 tests passed")
