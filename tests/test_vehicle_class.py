"""0.3.2.0: Fahrzeugklasse (Klartext aus der R3E-ID-Map) in der Analyse.

0.3.3.4: Regressionstest — TelemetryFrame.__slots__ musste um
vehicle_class_id erweitert werden; ohne den Eintrag starb der
Hintergrund-Recorder seit 0.3.2.0 beim ERSTEN Frame mit einem
ungesicherten AttributeError (keine .coachlog mehr).

Vorher matchte der Setup-Coach Klassen nur per Fahrzeugnamen-Substring;
der Katsura ST2000 (Klasse Super Touring) fiel dadurch durch alle
Klassen-Regeln und erhielt nur den universellen Fallback.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from r3e_core.rules import (
    CAR_ADJUSTABLE,
    Ctx,
    adjustable_fields,
    tyre_window,
    vehicle_class_name,
)

BASIS = {
    "arb_front", "arb_rear", "brake_bias",
    "camber_front", "camber_rear",
    "pressure_front", "pressure_rear",
    "ride_height_front", "ride_height_rear",
}


def test_class_name_aus_id_map():
    assert vehicle_class_name(1710) == "Super Touring"
    assert vehicle_class_name(13397) == "Alpine A110 Cup"
    assert vehicle_class_name("1710") == "Super Touring"
    assert vehicle_class_name(None) == ""
    assert vehicle_class_name(0) == ""
    assert vehicle_class_name("") == ""


def test_klasse_grifft_ohne_namens_match():
    fields = adjustable_fields("Irgendein STW-Auto", "Super Touring")
    assert BASIS <= set(fields)
    assert "wing_rear" in fields
    assert "tc" not in fields and "abs" not in fields


def test_auto_eintrag_ueberschreibt_klasse():
    fields = adjustable_fields("Katsura ST2000", "Super Touring")
    assert fields == CAR_ADJUSTABLE["katsura"]


def test_klasse_allein_ohre_fahrzeugname():
    fields = adjustable_fields("", "DTM 2020")
    assert "wing_rear" in fields and "brake_bias" in fields


def test_legacy_namens_match_bleibt():
    fields = adjustable_fields("Mercedes-AMG GT3 2020", "")
    assert {"tc", "abs", "wing_rear"} <= set(fields)


def test_tyre_window_ueber_klasse():
    assert tyre_window("Unbekanntes Auto", "DTM 2020") == (70, 105)
    assert tyre_window("Katsura ST2000", "Super Touring") == tyre_window("Katsura ST2000")


def test_ctx_hat_klasse():
    assert Ctx().vehicle_class == ""
    ctx = Ctx(vehicle="Katsura ST2000", vehicle_class="Super Touring")
    assert ctx.vehicle_class == "Super Touring"

def test_telemetry_frame_ohne_attributeerror():
    # 0.3.3.4: __slots__-Regression. Vor dem Fix warf der Konstruktor
    # bei vehicle_class_id einen AttributeError, der den Recorder-Thread
    # beim ersten Frame (SHM offen) stilllegte.
    from r3e_core.r3e_shared import R3EShared, TelemetryFrame
    frame = TelemetryFrame(R3EShared())
    assert frame.vehicle_class_id == 0
