"""Tests: 0.3.x Weber-Umbau — Kurvenphasen (Eingang/Ausgang) und Roll-Erkennung.

Deckt ab (balance.py + advice.py, Weber "Fahrdynamik in Perfektion"):
  * chassis_roll: Federweg-Spreizung aussen/innen ueber Geraden-Basis
  * balance_understeer phase=entry (mit/ohne Bremszone) und phase=exit
  * balance_oversteer phase=exit (Traktions-Uebersteuern unter Gas)
  * Advice-Matrix: Roll -> Stabi HAERTER; Eingang -> Zug-/Druckstufe;
    Ausgang -> Einfederung hinten; FWD-Ausgang -> Nachspur hinten
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from r3e_core.rules import Ctx, Finding
from r3e_core.balance import analyze_balance, extract_corners
from r3e_core.advice import build_advice

DT = 0.05
N_CORNER = 60           # Samples je Kurve (3 s)
SPEED = 100.0            # km/h -> Band "slow"


class _Session:
    def __init__(self, cols):
        self.cols = cols

    def has(self, k):
        return k in self.cols

    def col(self, k):
        return self.cols[k]


def _mk_corner(t0, *, steer_fn=None, glong_fn=None, throttle_fn=None,
               yaw_rate_base=0.35, yaw_rate_exit=None, roll_mm=0.0, dist0=0.0):
    """Eine synthetische Kurve (Liste von Zeilen-Dicts je Kanal ab t0)."""
    glong_fn = glong_fn or (lambda frac: 0.0 if frac < 0.6 else 0.05)
    throttle_fn = throttle_fn or (lambda frac: 1.0 if frac >= 0.7 else 0.0)
    if steer_fn is None:
        steer_fn = lambda frac: 6.0
    rows = {k: [] for k in ("time", "speed", "steer", "g_lat", "g_long",
                            "yaw", "lap_distance", "throttle",
                            "susp_travel_fl", "susp_travel_fr",
                            "susp_travel_rl", "susp_travel_rr")}
    yaw_deg = 0.0
    for k in range(N_CORNER):
        frac = k / (N_CORNER - 1)
        g = 0.2 + 0.8 * min(1.0, frac * 1.6)          # g_lat-Rampe bis 1.0
        yr = yaw_rate_base
        if yaw_rate_exit is not None and frac >= 0.7:
            yr = yaw_rate_exit
        yaw_deg += yr * DT * 180.0 / math.pi
        rows["time"].append(t0 + k * DT)
        rows["speed"].append(SPEED)
        rows["steer"].append(steer_fn(frac))
        rows["g_lat"].append(round(g, 3))
        rows["g_long"].append(round(glong_fn(frac), 3))
        rows["yaw"].append(round(yaw_deg, 4))
        rows["lap_distance"].append(dist0 + k * 10.0)
        rows["throttle"].append(round(throttle_fn(frac), 2))
        # Roll: in der Kurve aussen (links) weiter eingefedert als innen
        rows["susp_travel_fl"].append(60.0 - roll_mm if frac > 0.3 else 60.0)
        rows["susp_travel_fr"].append(60.0)
        rows["susp_travel_rl"].append(60.0)
        rows["susp_travel_rr"].append(60.0)
    return rows


def _merge(rows_list, pad_straight=40, dist0=0.0):
    """Kurven mit Geraden-Abschnitten (1,5 s) verketten."""
    cols = None
    t = 0.0
    dist = dist0
    for idx, rows in enumerate(rows_list):
        if cols is None:
            cols = {k: [] for k in rows}
        for k in rows:
            if k == "time":
                continue
            cols[k].extend(rows[k])
        n = len(rows["time"])
        t = rows["time"][-1] + DT
        dist = rows["lap_distance"][-1] + 10.0
        # Gerade: g_lat 0,0 (gilt fuer die Roll-Basis), kein Lenken
        for _ in range(pad_straight):
            for k in cols:
                if k == "time":
                    continue
                if k == "speed":
                    cols[k].append(SPEED)
                elif k == "g_lat":
                    cols[k].append(0.0)
                elif k == "g_long":
                    cols[k].append(0.0)
                elif k == "throttle":
                    cols[k].append(0.4)
                elif k == "steer":
                    cols[k].append(0.0)
                elif k == "yaw":
                    cols[k].append(cols[k][-1])
                elif k == "lap_distance":
                    cols[k].append(dist)
                elif k.startswith("susp_travel"):
                    cols[k].append(60.0)
                else:
                    cols[k].append(cols[k][-1])
    if cols is None or "speed" not in cols:
        cols = cols or {}
    # Zeitachse nachtraeglich (konstante Abtastung)
    total = len(cols.get("speed", []))
    cols["time"] = [round(i * DT, 4) for i in range(total)]
    return _Session(cols)


def _corners_session(n=4, **kw):
    rows = []
    for i in range(n):
        rows.append(_mk_corner(i * (N_CORNER * DT + 2.0),
                               dist0=i * 1500.0 + 100.0, **kw))
    return _merge(rows, dist0=100.0)


# ---------------------------------------------------------------- Roll

def test_roll_findings_front_axle():
    s = _corners_session(n=4, roll_mm=20.0)
    out = analyze_balance(s, Ctx())
    rolls = [f for f in out if f.rule == "chassis_roll"]
    assert any(r.data["axle"] == "front" and r.data["roll_mm"] >= 12.0 for r in rolls), \
        [f.rule for f in out]


def test_no_roll_finding_below_threshold():
    s = _corners_session(n=4, roll_mm=4.0)
    out = analyze_balance(s, Ctx())
    assert not [f for f in out if f.rule == "chassis_roll"]


def test_no_roll_finding_without_travel_channels():
    s = _corners_session(n=4, roll_mm=20.0)
    for k in ("susp_travel_fl", "susp_travel_fr", "susp_travel_rl", "susp_travel_rr"):
        del s.cols[k]
    out = analyze_balance(s, Ctx())
    assert not [f for f in out if f.rule == "chassis_roll"]


# ------------------------------------------------- Ausgang (Traktionsphase)

def test_exit_oversteer_finding():
    # Gierrate im Ausgang deutlich ueber kinematisch (0,353 rad/s bei 1 g):
    # 0,55 rad/s unter Gas -> Traktions-Uebersteuern
    s = _corners_session(n=4, yaw_rate_exit=0.55)
    out = analyze_balance(s, Ctx())
    ex = [f for f in out if f.rule == "balance_oversteer" and f.data.get("phase") == "exit"]
    assert ex, [f.rule for f in out]
    assert ex[0].data["os_corners"] >= 2


def test_no_exit_oversteer_without_yaw_excess():
    s = _corners_session(n=4, yaw_rate_exit=0.36)
    out = analyze_balance(s, Ctx())
    assert not [f for f in out
                if f.rule == "balance_oversteer" and f.data.get("phase") == "exit"]


def test_exit_understeer_finding():
    # Hoher Lenkaufwand unter Gas im Ausgang gegen die Mitte-Basislinie:
    # Mitte stabil bei 6°, im Ausgang steigt der Lenkwinkel unter Gas
    # (Fronttriehler-typisch: schiebt unter Gas aus der Kurve).
    def steer(frac):
        if frac >= 0.7:
            return 6.0 + 25.0 * (frac - 0.7) / 0.3
        return 6.0
    base = _corners_session(n=4)
    bad = _corners_session(n=4, steer_fn=steer)
    out = analyze_balance(bad, Ctx())
    us_exit = [f for f in out
               if f.rule == "balance_understeer" and f.data.get("phase") == "exit"]
    assert us_exit, [(f.rule, f.data) for f in out]
    out_base = analyze_balance(base, Ctx())
    assert not [f for f in out_base
                if f.rule == "balance_understeer" and f.data.get("phase") == "exit"]


# --------------------------------------------------- Eingang (Einlenkphase)

def test_entry_understeer_after_braking():
    # 2 schlechte Kurven: Lenkwinkel baut beim Einlenken steil auf
    # (> 0,8°/Sample -> nicht-stabil = Einlenkphase) und davor liegt
    # eine harte Bremszone (g_long < -0,5 im Rueckblick). 4 gute Kurven
    # mit flacher Rampe halten den Median niedrig.
    def bad_steer(frac):
        if frac < 0.45:
            return 22.0 + 80.0 * frac      # ~1,36°/Sample -> Einlenkphase
        return 25.0
    def good_steer(frac):
        if frac < 0.45:
            return 4.0 + 50.0 * frac       # ~0,85°/Sample -> Einlenkphase
        return 6.0
    rows = []
    for i in range(2):
        rows.append(_mk_corner(i * (N_CORNER * DT + 2.0), steer_fn=bad_steer,
                               glong_fn=lambda f: -0.8 if f < 0.05 else (0.0 if f < 0.6 else 0.05),
                               dist0=i * 1500.0 + 100.0))
    for i in range(4):
        rows.append(_mk_corner((i + 2) * (N_CORNER * DT + 2.0), steer_fn=good_steer,
                               dist0=(i + 2) * 1500.0 + 100.0))
    s = _merge(rows, dist0=100.0)
    out = analyze_balance(s, Ctx())
    ent = [f for f in out
           if f.rule == "balance_understeer" and f.data.get("phase") == "entry"]
    assert ent, [(f.rule, f.data) for f in out]
    assert ent[0].data["entry_brake"] is True


# -------------------------------------------------------- Advice-Matrix

def _f(rule, sev="medium", **data):
    return Finding(rule, "handling", sev, {"de": "", "en": ""}, [], data=data)


def test_advice_roll_makes_arb_stiffer():
    us = [_f("balance_understeer", band="slow", phase="mid")]
    roll = [_f("chassis_roll", axle="front")]
    out = build_advice(us + roll, chassis={}, tires={})
    arb = [a for a in out if a["field"] == "arb_front"]
    assert arb and "härter" in arb[0]["text"]["de"]


def test_advice_mid_without_roll_keeps_softer():
    out = build_advice([_f("balance_understeer", band="slow", phase="mid")], chassis={}, tires={})
    arb = [a for a in out if a["field"] == "arb_front"]
    assert arb and "weicher" in arb[0]["text"]["de"]


def test_advice_entry_after_brake_rebound_front():
    out = build_advice([_f("balance_understeer", band="slow", phase="entry",
                           entry_brake=True)], chassis={}, tires={})
    fields = [a["field"] for a in out]
    assert "damper_front_rebound" in fields and "arb_front" not in fields


def test_advice_entry_without_brake_bump_and_camber():
    out = build_advice([_f("balance_understeer", band="slow", phase="entry",
                           entry_brake=False)], chassis={}, tires={})
    fields = [a["field"] for a in out]
    assert "damper_front_bump" in fields and "camber_front" in fields


def test_advice_exit_understeer_fwd_toe_rear():
    # STCC-Klasse: Fahrwerk frei einstellbar (keine Einschraenkung) —
    # beim Clio wuerde der Auto-Filter Zugstufe/Spur korrekt entfernen.
    out = build_advice([_f("balance_understeer", band="slow", phase="exit")],
                       chassis={}, tires={}, vehicle="Civic STCC")
    fields = [a["field"] for a in out]
    assert "damper_front_rebound" in fields and "toe_rear" in fields
    assert "Nachspur" in [a["text"]["de"] for a in out if a["field"] == "toe_rear"][0]


def test_advice_exit_understeer_rwd_no_toe():
    out = build_advice([_f("balance_understeer", band="slow", phase="exit")],
                       chassis={}, tires={}, vehicle="Audi R8 LMS")
    assert "toe_rear" not in [a["field"] for a in out]


def test_advice_oversteer_phases():
    # Eingang: vorn weniger, hinten mehr Druckstufe
    out = build_advice([_f("balance_oversteer", band="slow", phase="entry")], chassis={}, tires={})
    fields = [a["field"] for a in out]
    assert "damper_front_bump" in fields and "damper_rear_bump" in fields
    bump_front = [a for a in out if a["field"] == "damper_front_bump"][0]
    bump_rear = [a for a in out if a["field"] == "damper_rear_bump"][0]
    assert "weicher" in bump_front["text"]["de"] and "härter" in bump_rear["text"]["de"]
    # Ausgang: hinten mehr Einfederung (Stabi + Lowspeed-Druck weicher)
    out = build_advice([_f("balance_oversteer", band="slow", phase="exit")], chassis={}, tires={})
    fields = [a["field"] for a in out]
    assert "arb_rear" in fields and "damper_rear_bump" in fields
    # Mitte ohne Roll: Stabi hinten weicher (Bestand)
    out = build_advice([_f("balance_oversteer", band="slow", phase="mid")], chassis={}, tires={})
    arb = [a for a in out if a["field"] == "arb_rear"][0]
    assert "weicher" in arb["text"]["de"]
    # Mitte mit Heck-Roll: Stabi hinten härter (Weber)
    out = build_advice([_f("balance_oversteer", band="slow", phase="mid"),
                        _f("chassis_roll", axle="rear")], chassis={}, tires={})
    arb = [a for a in out if a["field"] == "arb_rear"][0]
    assert "härter" in arb["text"]["de"]


def test_advice_generic_understeer_couples_roll():
    out = build_advice([_f("understeer", sev="high"),
                        _f("chassis_roll", axle="front")], chassis={}, tires={})
    arb = [a for a in out if a["field"] == "arb_front"][0]
    assert "härter" in arb["text"]["de"]


def test_advice_aero_only_for_fast_band():
    # Weber: Aero-Hebel nur, wenn das Problem im fast-Band gemessen wurde
    out = build_advice([_f("balance_understeer", band="fast", phase="mid")], chassis={}, tires={})
    assert "wing_front" in [a["field"] for a in out]
    out = build_advice([_f("balance_understeer", band="slow", phase="mid")], chassis={}, tires={})
    assert "wing_front" not in [a["field"] for a in out]


def test_advice_car_filter_removes_dampers_for_clio():
    out = build_advice([_f("balance_understeer", band="slow", phase="entry",
                           entry_brake=True)], chassis={}, tires={}, vehicle="Clio Cup")
    assert "damper_front_rebound" not in [a["field"] for a in out]


def test_field_order_dampers_after_arb():
    us = [_f("balance_understeer", band="slow", phase="mid"),
          _f("chassis_roll", axle="front")]
    os_f = [_f("balance_oversteer", band="slow", phase="entry"),
            _f("chassis_roll", axle="rear")]
    out = build_advice(us + os_f, chassis={"arb_front": 4, "arb_rear": 4}, tires={})
    fields = [a["field"] for a in out]
    assert fields.index("arb_front") < fields.index("damper_front_bump")


if __name__ == "__main__":
    for name, fn in sorted({k: v for k, v in list(globals().items())
                            if k.startswith("test_") and callable(v)}.items()):
        fn()
        print(f"{name} OK")
    print("ALL_TESTS_DONE")


# ------------------------------------------- Band-Konsolidierung (0.3.1.2)

def test_consolidate_merges_bands_per_phase():
    from r3e_core.balance import _consolidate_balance
    labels = {"slow": "Langsamkurven", "mid": "Mittelkurven", "fast": "Schnellkurven"}

    def f(band, sev, n, phase="mid"):
        return Finding("balance_understeer", "handling", sev,
                       {"de": f"{labels[band]}: Front schiebt ({n} Kurven).", "en": ""},
                       [{"de": "Stabi vorne eine Stufe weicher."}],
                       data={"band": band, "phase": phase, "corners": n})

    out = _consolidate_balance(
        [f("slow", "medium", 12), f("fast", "high", 8), f("mid", "medium", 5, phase="exit")])
    mids = [x for x in out if x.data.get("phase") == "mid"]
    assert len(mids) == 1, [(x.rule, x.data) for x in out]
    m = mids[0]
    assert m.severity == "high" and m.data["band"] == "fast"
    assert len(m.data["bands"]) == 2
    assert "Langsamkurven" in m.text["de"] and "Schnellkurven" in m.text["de"]
    assert len(m.actions) == 1  # Advice-Dedupe
    exits = [x for x in out if x.data.get("phase") == "exit"]
    assert len(exits) == 1 and exits[0].data["band"] == "mid"  # Einzeltreffer unveraendert


def test_consolidate_passes_through_other_rules():
    from r3e_core.balance import _consolidate_balance
    roll = Finding("chassis_roll", "suspension", "medium", {"de": "rollt", "en": ""},
                   [], data={"axle": "rear", "roll_mm": 17.0})
    out = _consolidate_balance([roll])
    assert out == [roll]


# ----------------------------- Fahrwerk-Konsolidierung + Bottoming (0.3.1.2)

def test_consolidate_merges_roll_axles():
    from r3e_core.balance import _consolidate_balance
    front = Finding("chassis_roll", "suspension", "medium",
                    {"de": "Vorderachse rollt in Kurven stark (15.5 mm).", "en": ""},
                    [{"de": "Stabi vorne härter."}],
                    data={"axle": "front", "roll_mm": 15.5})
    rear = Finding("chassis_roll", "suspension", "medium",
                   {"de": "Hinterachse rollt in Kurven stark (17.0 mm).", "en": ""},
                   [{"de": "Stabi hinten härter."}],
                   data={"axle": "rear", "roll_mm": 17.0})
    out = _consolidate_balance([front, rear])
    assert len(out) == 1
    m = out[0]
    assert m.data["axles"] == ["front", "rear"]
    assert m.data["axle"] == "rear" and m.data["roll_mm"] == 17.0  # schlimmste Achse
    assert "Vorderachse" in m.text["de"] and "Hinterachse" in m.text["de"]
    assert len(m.actions) == 2
    assert [d["axle"] for d in m.data["axle_data"]] == ["front", "rear"]


def test_advice_uses_merged_roll_axles():
    roll = Finding("chassis_roll", "suspension", "medium", {"de": "", "en": ""}, [],
                   data={"axle": "rear", "roll_mm": 17.0, "axles": ["front", "rear"]})
    us = Finding("balance_understeer", "handling", "medium", {"de": "", "en": ""}, [],
                 data={"band": "slow", "phase": "mid"})
    out = build_advice([us, roll], chassis={}, tires={})
    # Front im Roll-Set -> Stabi vorne HAERTER statt weicher
    assert any(a["rule"] == "balance_understeer" and a["field"] == "arb_front"
               and "härter" in a["text"]["de"] for a in out), out


def _bottoming_session(plateau_mm=None, plateau_n=10):
    cols = {"speed": [], "g_lat": [],
            "susp_travel_fl": [], "susp_travel_fr": [],
            "susp_travel_rl": [], "susp_travel_rr": []}
    for _ in range(200):  # Gerade: statischer Federweg 60 mm
        cols["speed"].append(100.0); cols["g_lat"].append(0.0)
        for c in ("fl", "fr", "rl", "rr"):
            cols[f"susp_travel_{c}"].append(60.0)
    for _ in range(plateau_n):  # Lastspitze: nur FL erreicht den Anschlag
        cols["speed"].append(100.0); cols["g_lat"].append(0.0)
        cols["susp_travel_fl"].append(plateau_mm if plateau_mm else 68.0)
        for c in ("fr", "rl", "rr"):
            cols[f"susp_travel_{c}"].append(68.0)
    return _Session(cols)


def test_bottoming_finding_fires():
    from r3e_core.balance import bottoming_findings
    s = _bottoming_session(plateau_mm=85.0)
    out = bottoming_findings(s, Ctx())
    assert len(out) == 1 and out[0].rule == "susp_bottoming", out
    assert out[0].data["axles"] == ["front"]
    assert out[0].data["details"]["fl"]["samples"] >= 8
    assert "Vorderachse" in out[0].text["de"]


def test_no_bottoming_without_plateau():
    from r3e_core.balance import bottoming_findings
    s = _bottoming_session(plateau_mm=None)
    assert bottoming_findings(s, Ctx()) == []


def test_no_bottoming_near_static():
    # Plateau knapp ueber dem statischen Federweg ist KEIN Anschlag
    from r3e_core.balance import bottoming_findings
    s = _bottoming_session(plateau_mm=62.0)
    assert bottoming_findings(s, Ctx()) == []


# ------------------- Reifendruck-Regelkonflikt (0.3.1.3)

def test_no_conflicting_pressure_advice_on_cold_tyres():
    # Kalte Achse: tyre_temp_window rät +kPa; wheel_temp_trend darf NICHT
    # gleichzeitig -kPa raten (Marcels 69,3/69,4-°C-Session).
    from r3e_core import rules as R
    n = 300
    cols = {"speed": [120.0] * n, "g_lat": [0.0] * n, "g_long": [0.0] * n,
            "throttle": [0.5] * n, "brake": [0.0] * n,
            "tyre_temp_fl": [69.0] * n, "tyre_temp_fr": [69.5] * n,
            "tyre_temp_rl": [74.0] * n, "tyre_temp_rr": [74.5] * n}
    s = _Session(cols)
    out = R.analyze(s, R.Ctx())
    win = [f for f in out if f.rule == "tyre_temp_window"]
    trend_cold = [f for f in out if f.rule == "wheel_temp_trend"
                  and f.data.get("direction") == "cold"]
    assert any("erhöhen" in a["de"] for f in win for a in f.actions), out
    for f in trend_cold:
        assert f.severity == "low", f.data
        assert not any("senken" in a["de"] for a in f.actions), f.actions
