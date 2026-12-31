"""0.3.1.4: Universeller Fallback der einstellbaren Setup-Felder war zu eng.

Bei unbekannten Autos (z. B. Katsura ST2000) blieb in den priorisierten
Schritten nur der Reifendruck-Hinweis uebrig, weil der Fallback nur
Sturz + Reifendruck enthielt und build_advice alle anderen Advices
rausfilterte.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_core.rules import adjustable_fields

BASIS = {
    "arb_front", "arb_rear", "brake_bias",
    "camber_front", "camber_rear",
    "pressure_front", "pressure_rear",
    "ride_height_front", "ride_height_rear",
}

def test_katsura_bekommt_vollen_fahrwerkssatz():
    fields = adjustable_fields("Katsura ST2000")
    assert BASIS <= set(fields)
    assert "wing_rear" in fields

def test_unbekanntes_auto_fallback():
    fields = adjustable_fields("Irgendein Unbekanntes Auto")
    assert BASIS <= set(fields)
    assert "wing_rear" not in fields  # Fluegel nur per Auto-/Klassen-Eintrag

def test_dtm_klasse_hat_heckfluegel():
    fields = adjustable_fields("Mercedes 190E Evo II DTM")
    assert BASIS <= set(fields) and "wing_rear" in fields

def test_alpine_a110_ohne_fahrhoehe():
    fields = adjustable_fields("Alpine A110 Cup")
    assert "ride_height_front" not in fields and "ride_height_rear" not in fields
    assert {"tc", "abs", "wing_rear", "brake_bias"} <= set(fields)

def test_gt3_bleibt_vollstaendig():
    fields = adjustable_fields("Mercedes-AMG GT3 2020")
    assert {"tc", "abs", "wing_rear", "brake_bias"} <= set(fields)
