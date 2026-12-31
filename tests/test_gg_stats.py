"""0.3.3.1: gg_stats-Referenz ist das 99. Perzentil statt des Maximums.

Gebankte Passagen (Nordschleife-Karussell) messen die Schwerkraft mit;
ein paar Ausreisser-Spitzen duerfen die 90-%-Schwelle ("Grip-Radius")
nicht mehr bestimmen.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_core.analysis_extra import gg_stats


def test_bank_artefakte_verzerren_referenz_nicht():
    pts = [(1.5, 0.0)] * 500 + [(0.0, -1.4)] * 300 + [(0.0, 0.0)] * 200 + [(2.9, 0.0)] * 4
    st = gg_stats(pts)
    assert st["max_radius_g"] >= 2.9      # Artefakt bleibt sichtbar
    assert st["ref_radius_g"] < 2.0       # Referenz ignoriert die Spitzen
    assert st["near_limit_pct"] > 5.0     # vorher 0 % trotz ordentlicher Fahrt


def test_wenige_punkte_fallback_auf_maximum():
    st = gg_stats([(1.0, 0.0)] * 50)
    assert st["ref_radius_g"] == 1.0
    assert st["near_limit_pct"] == 100.0
