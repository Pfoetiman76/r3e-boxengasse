from dataclasses import dataclass, field

from .analysis_extra import gg_points, gg_stats, wheel_temp_stint

CORNERS = ("fl", "fr", "rl", "rr")
TYRE_IDEAL = (75.0, 100.0)

# 1.7.0: Auto-spezifische Reifen-Zielfenster (°C, Teilvergleich im Namen)
# Kalibriert 1.7.0.1 nach dem grossen R3E-Update (Historic Update 21.10.2026):
# GT3-Reifen heizen laut Patch-Note weniger und kuehlen schneller; Community-
# Telemetrie zeigt settelnde 60-72 C statt des angezeigten 85-C-Optimums.
# Clio-Fenster aus Marcels echten Sessions (Portimao/Dijon): Front 61-87 C,
# Heck 35-54 C (FWD). Untergrenzen nur noch bei wirklich abnormalem Wert.
CAR_WINDOWS = [
    ("dtm 1992", (70, 105)), ("dtm 1995", (70, 105)), ("dtm", (70, 105)),
    ("gt3", (60, 85)), ("gtr 3", (60, 85)), ("gt4", (60, 90)),
    ("silhouette", (60, 95)), ("carrera cup", (60, 95)),
    ("porsche cup", (60, 95)), ("m235i", (55, 90)),
    ("clio", (40, 95)), ("mx-5", (45, 95)), ("mx5", (45, 95)),
    ("golf", (45, 95)), ("civic", (45, 95)), ("cooper", (45, 95)),
    # 0.4.1: STCC/STW/Super Touring/Laguna — eigene Fenster statt Fallback 75-100
    ("super touring", (60, 95)), ("stcc", (60, 95)), ("stw", (60, 95)),
    ("laguna", (60, 95)),
]
FWD_HINTS = ["clio", "mx-5", "mx5", "golf", "civic", "cooper", "mini", "124"]

# 1.8.0: Drei-Stufen-Modell fuer einstellbare Setup-Parameter.
# Stufe 1 (Auto), Stufe 2 (Klasse), Stufe 3 (universeller Fallback).
# Nur diese Felder darf build_advice fuer das Auto vorschlagen; alles andere
# wird automatisch rausgefiltert. Quellen: Marcels Setup-Screenshots
# (Clio 21.12.2026, Ford Mustang GT3 EVO DTM 21.12.2026, STCC-Angabe).
# FIX beim Clio u. a.: Bremsbalance, Federrate, Daempfer, Heckfluegel,
# Ganguebersetzungen. GT3: kein Frontfluegel, Gange/Achse/Drehzahl fix;
# Elektronik (TC/ABS) komplett einstellbar. STCC: alles einstellbar.
# FIX 0.3.1.4: Der universelle Fallback war zu eng (nur Sturz + Reifendruck).
# Unbekannte Autos ohne Auto-/Klassen-Eintrag (z. B. Katsura ST2000) verloren
# dadurch ALLE Stabi-, Brems- und Fahrwerks-Empfehlungen - in den
# priorisierten Schritten blieb nur der Reifendruck-Hinweis uebrig.
# Inventar aus Marcels Setup-Screenshots (31.12.2026, 10 Fahrzeuge):
# Stabi vorn/hinten, Bremsbalance, Bodenfreiheit, Sturz und Reifendruck
# sind bei JEDER getesteten Klasse einstellbar. Fluegel und TC/ABS bleiben
# bewusst NICHT universell (MX-5/Clio: kein Fluegel; Carrera Cup/Gruppe 5/
# DTM 2016: keine Elektronik) und kommen nur per Auto-/Klassen-Eintrag.
UNIVERSAL_FIELDS = {
    "arb_front", "arb_rear", "brake_bias",
    "camber_front", "camber_rear",
    "pressure_front", "pressure_rear",
    "ride_height_front", "ride_height_rear",
    # 0.4.2.2: Dämpfer sind bei ALLEN R3E-Fahrzeugen einstellbar (Setup-Inventar)
    "damper_front_rebound", "damper_rear_rebound",
    "damper_front_bump", "damper_rear_bump",
}

CAR_ADJUSTABLE = {
    "clio": {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "ride_height_rear",
    },
    # Alpine A110 Cup (Marcels Hauptwagen, Screenshots 31.12.2026):
    # BODENFREIHEIT wird im Spiel angezeigt (10/11 cm), ist dort aber NICHT
    # einstellbar (Marcel 31.12.) - Fahrhoehen-Advices raus. Dafuer hat der
    # A110 Cup einen ELEKTRONIK-Reiter (ABS/TC) und einen Heckfluegel
    # ("HECKFLUEGEL WINKEL"), Sturz/Stabi/Bremsbalance/Druck wie ueblich.
    "a110": {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "tc", "abs", "wing_rear",
    },
    # Katsura ST2000 (Setup-Screenshots 31.12.2026): universelle Felder
    # plus Heckfluegel (Standard 17 deg); kein Elektronik-Reiter, kein
    # Frontfluegel ("Frontabtrieb 1" ist eine Anzeige, kein Setup-Feld).
    "katsura": {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "wing_rear",
    },
}

# Klassen-Eintraege: None = alles einstellbar (keine Einschraenkung).
CLASS_ADJUSTABLE = [
    # 0.3.2.0 / 0.4.1: Super Touring (STW, z. B. Katsura ST2000, Class-ID 1710):
    # KEIN Elektronik-Reiter (kein TC/ABS) UND laut Marcel KEIN verstellbarer
    # Heckflügel — nur Basis-Fahrwerk.
    ("super touring", {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "damper_front_rebound", "damper_rear_rebound",
        "damper_front_bump", "damper_rear_bump",
    }),
    # 0.4.1: Renault Laguna STCC/STW — Heckflügel NICHT verstellbar (Marcels Feedback)
    "laguna": {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "damper_front_rebound", "damper_rear_rebound",
        "damper_front_bump", "damper_rear_bump",
    },
    # 0.4.1: STCC (z. B. Renault Laguna) hat KEINEN verstellbaren Heckflügel
    ("stcc", {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "damper_front_rebound", "damper_rear_rebound",
        "damper_front_bump", "damper_rear_bump",
    }),
    ("stw", {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "damper_front_rebound", "damper_rear_rebound",
        "damper_front_bump", "damper_rear_bump",
    }),
    ("gt3", {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "brake_bias",
        "ride_height_front", "ride_height_rear", "wing_rear",
        "tc", "abs",
    }),
    ("gtr 3", {
        "arb_front", "arb_rear", "camber_front", "camber_rear",
        "pressure_front", "pressure_rear", "brake_bias",
        "ride_height_front", "ride_height_rear", "wing_rear",
        "tc", "abs",
    }),
    # DTM-Klassen (190E Evo II DTM 92, C 63 DTM 2016, AMG GT3 2020 DTM):
    # Heckfluegel vorhanden (Standard 0-17 deg); Elektronik uneinheitlich
    # (DTM 92: nur ABS, DTM 2016: keine) -> nur Basis-Felder + Heckfluegel.
    ("dtm", {
        "arb_front", "arb_rear", "brake_bias",
        "camber_front", "camber_rear",
        "pressure_front", "pressure_rear",
        "ride_height_front", "ride_height_rear",
        "wing_rear",
    }),
]


def adjustable_fields(vehicle, vehicle_class=""):
    """Erlaubte Advice-Felder fuer das Auto.

    0.3.2.0: Reihenfolge Auto (Name) -> Klasse (Klartext, z. B. "Super
    Touring", aus Meta vehicle_class bzw. R3E-Class-ID-Map) -> Klasse im
    Namen enthalten (Legacy, alte Logs) -> universeller Fallback
    (Basis-Fahrwerk: Stabi, Bremsbalance, Bodenfreiheit, Sturz, Reifendruck).
    None = keine Einschraenkung (alles einstellbar).
    0.4.2: Pro-Rad-Felder (pressure_fl etc.) werden via norm_field()
    auf ihr Achs-Feld geprueft — siehe advice.build_advice.
    """
    v = (vehicle or "").lower()
    vc = (vehicle_class or "").lower()
    for key, fields in CAR_ADJUSTABLE.items():
        if key in v:
            return fields
    if vc:
        for key, fields in CLASS_ADJUSTABLE:
            if key in vc:
                return fields
    for key, fields in CLASS_ADJUSTABLE:
        if key in v:
            return fields
    return UNIVERSAL_FIELDS


def tyre_window(vehicle, vehicle_class=""):
    """Zielfenster (°C) fuer den Reifentemperatur-Check, Auto-/Klassen-spezifisch.

    0.3.2.0: Matcht zuerst den Fahrzeugnamen, dann die Klasse (Klartext),
    sonst Fenster-Fallback.
    """
    v = (vehicle or "").lower()
    vc = (vehicle_class or "").lower()
    for key, win in CAR_WINDOWS:
        if key in v:
            return win
    if vc:
        for key, win in CAR_WINDOWS:
            if key in vc:
                return win
    return TYRE_IDEAL


def _name_map_files():
    """Kandidaten fuer assets/r3e_names.json (frozen: _MEIPASS/Exe-Ordner, dev: Repo)."""
    import sys as _sys
    from pathlib import Path as _Path
    cands = []
    meipass = getattr(_sys, "_MEIPASS", "")
    if meipass:
        cands.append(_Path(meipass) / "assets" / "r3e_names.json")
    try:
        cands.append(_Path(_sys.argv[0]).resolve().parent / "assets" / "r3e_names.json")
    except Exception:
        pass
    try:
        cands.append(_Path(__file__).resolve().parents[1] / "assets" / "r3e_names.json")
    except Exception:
        pass
    return cands


def vehicle_class_name(class_id):
    """Klassen-Klartext fuer eine R3E-Class-ID (assets/r3e_names.json, 0.3.2.0).

    Unbekannt/fehlerhaft: "" (Aufrufer behandelt leere Klasse wie alten Log).
    """
    import json as _json
    if class_id in (None, "", 0):
        return ""
    try:
        cid = int(class_id)
    except (TypeError, ValueError):
        return ""
    for p in _name_map_files():
        try:
            with open(p, "r", encoding="utf-8") as fh:
                classes = (_json.load(fh) or {}).get("classes", {})
            # FIX 0.3.2.0: JSON-Schluessel sind Strings ("1710"), nicht int
            return str(classes.get(str(cid), "") or "")
        except Exception:
            continue
    return ""


def kpa_for_deviation(dev_c, step=5.0, lo=5.0, hi=15.0):
    """kPa-Aenderung fuer eine Temperaturabweichung in Grad Celsius.

    0.4.1 konservativ: ~0.25 Grad Celsius pro kPa (R3E reagiert schwaecher
    als die alte 0.55-Faustregel), geklemmt auf 5..15 kPa, gerundet auf
    5-kPa-Schritte. Marcel: alte Werte waren "zu 99 % zu hoch".
    """
    if dev_c is None or dev_c <= 0.0:
        return int(lo)
    kpa = max(lo, min(hi, dev_c * 0.25))
    return int(round(kpa / step) * step)


def bias_pct_for_disc_spread(spread_c, lockups=0, lo=2.0, hi=6.0):
    """Prozentpunkte Bremsbalance-Verschiebung fuer Scheiben-Temperatur-Spreizung.

    Grundschritt 2 %, je 30 Grad Spreizung ueber der 60-Grad-Schwelle ein
    Prozentpunkt mehr, sichtbare Blockierer (+1) — gerundet, geklemmt auf 2..6 %.
    """
    if spread_c is None or spread_c <= 0.0:
        return lo
    pct = lo + max(0.0, spread_c - 60.0) / 30.0 + (1.0 if lockups and lockups > 5 else 0.0)
    return round(min(hi, pct))


def kpa_for_axle_spread(spread_c, step=5.0, lo=5.0, hi=10.0):
    """kPa-Aenderung fuer eine Achs-Temperatur-Spreizung (Balance).

    0.4.1 konservativ: Druck ist das sekundaere Hebel (Stabi zuerst),
    5 kPa Grundschritt, max 10 kPa, ~0.5 Grad Spreizung pro kPa.
    """
    if spread_c is None or spread_c <= 0.0:
        return int(lo)
    kpa = max(lo, min(hi, spread_c * 0.5))
    return int(round(kpa / step) * step)


def norm_field(f):
    """0.4.2: Pro-Rad-Felder auf ihr Achs-Feld normalisieren.

    R3E stellt einzelne Räder ein (pressure_fl etc.) — die Whitelist
    in adjustable_fields bleibt achsweise (pressure_front), norm_field
    mappt Rad->Achse für die Prüfung.
    """
    if not f:
        return f
    for axle in ("front", "rear"):
        for rad in ("fl", "fr") if axle == "front" else ("rl", "rr"):
            if f.endswith("_" + rad):
                return f[:-(len(rad) + 1)] + "_" + axle
    return f


def _vehicle_db():
    """0.4.3: assets/r3e_vehicles.json — Antrieb/Gewicht/Klasse je Fahrzeug."""
    import json as _json
    for p in _name_map_files():
        try:
            rp = p.parent / "r3e_vehicles.json"
            with open(rp, "r", encoding="utf-8") as fh:
                d = _json.load(fh)
            if isinstance(d, dict) and isinstance(d.get("vehicles"), dict):
                return d["vehicles"]
        except Exception:
            continue
    return {}


def vehicle_drive(vehicle):
    """0.4.3: 'fwd'/'rwd'/'awd' aus r3e_vehicles.json oder '' wenn unbekannt."""
    v = (vehicle or "").lower()
    db = _vehicle_db()
    for key, info in db.items():
        if key in v:
            return (info or {}).get("drive", "")
    return ""


def is_fwd(vehicle):
    """True fuer Fronttriebler (Front-heiss ist dort normal).

    0.4.3: erst r3e_vehicles.json (drive=fwd), dann Namens-Hints.
    """
    v = (vehicle or "").lower()
    d = vehicle_drive(v)
    if d:
        return d == "fwd"
    return any(h in v for h in FWD_HINTS)


@dataclass
class Finding:
    rule: str
    category: str
    severity: str
    text: dict
    actions: list = field(default_factory=list)
    # 0.7.0: maschinenlesbare Zusatzdaten (Richtung, Messwerte), aus denen
    # advice.py konkrete Setup-Hinweise mit Zielwerten ableitet.
    data: dict = field(default_factory=dict)


@dataclass
class Ctx:
    min_speed: float = 40.0
    # 1.7.0: Fahrzeugname aus dem Coachlog-Meta (leer bei alten Logs)
    vehicle: str = ""
    # 0.3.2.0: Fahrzeugklasse als Klartext (Meta vehicle_class bzw. ID-Map)
    vehicle_class: str = ""
    # 0.9.4.0: Aero-Balance — Bänder für Schnell-/Langsamkurven (km/h)
    aero_fast_speed: float = 160.0
    aero_slow_speed: float = 110.0
    aero_min_samples: int = 10
    # 1.1.0: kurvenweise Balance-Analyse (balance.py)
    balance_corner_g: float = 0.5       # |g_lat| ab der eine Kurve beginnt
    balance_min_samples: int = 12       # Mindestsamples je Kurve (50 Hz: ~0,25 s)
    balance_us_ratio: float = 1.35      # Einlenk-Lenkaufwand über Baselinie -> Untersteuern
    balance_os_r: float = 0.10          # rad/s Gierrate über kinematischer -> Übersteuern
    balance_axle_wear_spread: float = 0.05   # Rest-Grip-Differenz Vorder-/Hinterachse
    balance_side_wear_spread: float = 0.04   # Rest-Grip-Differenz links/rechts je Achse
    # 0.3.x Weber-Umbau ("Fahrdynamik in Perfektion"): Kurvenausgang
    # (Traktionsphase) und Roll-Erkennung als eigene Befundklassen.
    balance_exit_share: float = 0.30     # Anteil am Kurvenende, der als Ausgang gilt
    balance_throttle_min: float = 0.5    # Gaspedal ab dem die Traktionsphase zaehlt
    balance_entry_glong: float = -0.5    # Laengs-g vor der Kurve = "harte Bremszone"
    balance_entry_lookback: int = 30     # Samples Rueckblick vor Kurvenbeginn (50 Hz: 0,6 s)
    balance_exit_yaw_g: float = 0.06     # rad/s Gierrate ueber kinematisch im Ausgang
    balance_exit_min_samples: int = 3    # Samples Gierrate-Ueberschuss je Kurve
    balance_roll_mm: float = 12.0        # Roll-Ueberhang aussen-innen (mm) ueber Geraden-Basis
    balance_roll_min_samples: int = 40   # Mindestsamples je Achse fuer Roll-Befund
    # 0.3.1.2: Bottoming-Erkennung (Federanschlag) aus susp_travel
    bottoming_window_mm: float = 1.0     # Plateau-Toleranz um das Session-Maximum
    bottoming_min_samples: int = 8       # Samples am Maximum, damit es Anschlag ist (kein Rauschen)
    bottoming_min_travel_mm: float = 10.0  # Hub ueber statischem Federweg, damit Anschlag gilt
    # 1.7.1: gelernte Reifenfenster je Achse aus der Profil-Datenbank
    # (profile.py): {"front": (lo, hi), "rear": (lo, hi), "sessions": N}.
    # Setzt die GUI vor analyze(); ueberschreibt hier das Festfenster.
    tyre_windows: dict = field(default_factory=dict)


def _running_mask(session, min_speed):
    speed = session.col("speed")
    if not speed:
        return [True] * len(session)
    return [(s is not None and s >= min_speed) for s in speed]


def _avg(vals, mask=None):
    if mask is not None:
        sel = [v for v, m in zip(vals, mask) if m and v is not None]
    else:
        sel = [v for v in vals if v is not None]
    return sum(sel) / len(sel) if sel else None


def rule_tyre_temps(session, ctx):
    out = []
    if not all(session.has(f"tyre_temp_{c}") for c in CORNERS):
        return out
    mask = _running_mask(session, ctx.min_speed)
    t = {c: _avg(session.col(f"tyre_temp_{c}"), mask) for c in CORNERS}
    if any(v is None for v in t.values()):
        return out
    front = (t["fl"] + t["fr"]) / 2
    rear = (t["rl"] + t["rr"]) / 2
    left = (t["fl"] + t["rl"]) / 2
    right = (t["fr"] + t["rr"]) / 2
    overall = (front + rear) / 2
    vehicle = (getattr(ctx, "vehicle", "") or "").lower()
    vclass = (getattr(ctx, "vehicle_class", "") or "").lower()
    window = tyre_window(vehicle, vclass)
    fwd = is_fwd(vehicle)
    # 1.7.1: gelernte Achs-Fenster (Profil-Datenbank) schlagen das
    # Festfenster, wenn vorhanden (profile.windows()).
    learned = getattr(ctx, "tyre_windows", None) or {}
    # 1.7.0: relative Schwelle statt fix 5 °C — niedrige Temperaturniveaus
    # (kleine Autos, kuehle Strecken) schlagen sonst immer fehl.
    spread = max(5.0, overall * 0.08)
    if front - rear > spread:
        _sev = "low" if fwd else "high"
        _kpa = kpa_for_axle_spread(front - rear)
        _advice = ([{"de": "Bei Fronttrieblern normal — keine Setup-Änderung nötig.",
                     "en": "Normal for front-wheel drive — no setup change needed."}]
                   if fwd else
                   [{"de": "Stabi vorne eine Stufe weicher (weniger N/mm) und/oder Bremsbalance 1–2 % nach hinten verschieben (R3E-Menü: Fahrwerk/Bremsen).",
                     "en": "Soften the front anti-roll bar one step and/or move brake balance 1–2 % rearward (R3E menu: Suspension/Brakes)."},
                    {"de": f"Reifendruck vorne um {_kpa} kPa senken.",
                     "en": f"Lower front tyre pressure by {_kpa} kPa."}])
        out.append(Finding(
            "tyre_temp_balance", "tyres", _sev,
            {"de": f"Vorderreifen deutlich heißer als Hinterreifen (vorne {front:.1f} °C, hinten {rear:.1f} °C) — die Vorderachse leistet deutlich mehr Arbeit (Traktion, Bremsen, Lenken; bei Fronttrieblern normal, sonst Front entlasten).",
             "en": f"Front tyres much hotter than rears (front {front:.1f} °C, rear {rear:.1f} °C) — the front axle is doing far more work (traction, braking, steering; normal for FWD, otherwise unload the front)."},
            _advice,
            data={"direction": "front_hot", "front": round(front, 1), "rear": round(rear, 1), "kpa": _kpa}))
    elif rear - front > spread:
        out.append(Finding(
            "tyre_temp_balance", "tyres", "high",
            {"de": f"Hinterreifen deutlich heißer als Vorderreifen (hinten {rear:.1f} °C, vorne {front:.1f} °C) — Heck rutscht / zu wenig Heck-Abstützung.",
             "en": f"Rear tyres much hotter than fronts (rear {rear:.1f} °C, front {front:.1f} °C) — rear sliding / not enough rear support."},
            _kpa = kpa_for_axle_spread(rear - front)
            [{"de": "Stabi hinten eine Stufe weicher (weniger N/mm) (R3E-Menü: Fahrwerk).",
              "en": "Soften the rear anti-roll bar one step (R3E menu: Suspension)."},
             {"de": f"Reifendruck hinten um {_kpa} kPa senken.",
              "en": f"Lower rear tyre pressure by {_kpa} kPa."}],
            data={"direction": "rear_hot", "front": round(front, 1), "rear": round(rear, 1), "kpa": _kpa}))
    if abs(left - right) > max(4.0, overall * 0.06):
        hot = "left" if left > right else "right"
        cold = "right" if hot == "left" else "left"
        hot_de = "links" if hot == "left" else "rechts"
        cold_de = "rechts" if hot == "left" else "links"
        hot_en = hot
        cold_en = cold
        diff = abs(left - right)
        _kpa = kpa_for_deviation(diff)
        out.append(Finding(
            "tyre_temp_side", "tyres", "low",
            {"de": f"Reifentemperatur links/rechts ungleich ({left:.1f} °C vs. {right:.1f} °C) — {hot_de} Seite läuft {diff:.1f} °C heißer.",
             "en": f"Left/right tyre temp imbalance ({left:.1f} °C vs. {right:.1f} °C) — {hot_en} side runs {diff:.1f} °C hotter."},
            [{"de": f"Reifendruck {hot_de} ({'VL+HL' if hot=='left' else 'VR+HR'}) um {_kpa} kPa senken, {cold_de} ({'VR+HR' if hot=='left' else 'VL+HL'}) um {_kpa} kPa erhöhen — Schere ausgleichen.",
              "en": f"Lower {hot_en} tyre pressure ({'FL+RL' if hot=='left' else 'FR+RR'}) by {_kpa} kPa, raise {cold_en} by {_kpa} kPa — even out the split."}],
            data={"hotter": hot, "colder": cold, "kpa": _kpa,
                  "left": round(left, 1), "right": round(right, 1)}))
    # 1.1.0.1: Temperaturfenster je Achse, nur über die letzten 30 % der
    # Session. Der frühere Gesamt-Ø über die ganze Session verfälschte das
    # Bild: Warmfahr-/Ausrollrunden und die kältere andere Achse (bei
    # Fronttrieblern fast immer das Heck) zogen den Ø nach unten, während
    # die arbeitende Achse real am Fensterrand lag — und die Druck-Advice
    # ("rundum erhöhen") widersprach der Achs-Balance-Advice ("vorne senken").
    n = len(mask)
    tail_from = int(n * 0.7)
    for axle, a_l, a_r, lbl_de, lbl_en in (
            ("front", "fl", "fr", "Vorderachse", "front axle"),
            ("rear", "rl", "rr", "Hinterachse", "rear axle")):
        col_l = session.col(f"tyre_temp_{a_l}")
        col_r = session.col(f"tyre_temp_{a_r}")
        sel = [(col_l[i] + col_r[i]) / 2 for i in range(tail_from, n)
               if mask[i] and col_l[i] is not None and col_r[i] is not None]
        if len(sel) < 20:
            continue
        axle_avg = sum(sel) / len(sel)
        win = learned.get(axle) or window
        if axle_avg < win[0]:
            state = "cold"
            change_de = "erhöhen"
            change_en = "raise"
        elif axle_avg > win[1]:
            state = "hot"
            change_de = "senken"
            change_en = "lower"
        else:
            continue
        if learned:
            src_de = f" (gelernt aus {learned.get('sessions', 0)} eigenen Sessionen)"
            src_en = f" (learned from {learned.get('sessions', 0)} of your own sessions)"
        else:
            src_de = ""
            src_en = ""
        _kpa = kpa_for_deviation((win[0] - axle_avg) if state == "cold" else (axle_avg - win[1]))
        out.append(Finding(
            "tyre_temp_window", "tyres", "medium",
            {"de": f"{lbl_de} zu {'kalt' if state == 'cold' else 'heiß'} (Ø {axle_avg:.1f} °C in den letzten Runden, Ziel {win[0]:.0f}–{win[1]:.0f} °C{src_de}).",
             "en": f"{lbl_en} too {'cold' if state == 'cold' else 'hot'} (avg {axle_avg:.1f} °C over the last laps, target {win[0]:.0f}–{win[1]:.0f} °C{src_en})."},
            [{"de": f"Reifendruck {axle} um {_kpa} kPa {change_de}.",
              "en": f"{change_en.capitalize()} {axle} tyre pressure by {_kpa} kPa."}],
            data={"axle": axle, "state": state, "avg": round(axle_avg, 1),
                  "window": [round(win[0], 1), round(win[1], 1)],
                  "kpa": _kpa, "learned": bool(learned)}))
    return out


def rule_handling(session, ctx):
    out = []
    if not (session.has("steer") and session.has("g_lat")):
        return out
    speed = session.col("speed")
    steer = session.col("steer")
    glat = session.col("g_lat")
    n = min(len(steer), len(glat))
    corner = []
    for i in range(n):
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        if s >= ctx.min_speed and glat[i] is not None and abs(glat[i]) >= 0.8:
            corner.append(i)
    if len(corner) < 20:
        return out
    mean_steer = sum(abs(steer[i]) for i in corner if steer[i] is not None) / len(corner)
    corrections = 0
    prev_d = None
    prev_s = None
    for i in corner:
        s = steer[i]
        if s is None:
            continue
        if prev_s is not None:
            d = s - prev_s
            if prev_d is not None and prev_d * d < 0 and abs(d) > 0.5:
                corrections += 1
            prev_d = d
        prev_s = s
    time = session.col("time")
    duration_min = ((time[-1] - time[0]) / 60.0) if len(time) > 1 and time[0] is not None and time[-1] is not None else 1.0
    corrections_per_min = corrections / max(duration_min, 1e-9)
    if mean_steer > 12:
        out.append(Finding(
            "understeer", "handling", "high",
            {"de": f"Auffälliges Untersteuern in Kurven (mittlerer Lenkwinkel {mean_steer:.1f}° bei >0,8 g).",
             "en": f"Clear understeer in corners (mean steering angle {mean_steer:.1f}° at >0.8 g)."},
            [{"de": "Frontflügel eine Stufe hoch (R3E-Menü: Aero).",
              "en": "Raise front wing one step (R3E menu: Aero)."},
             {"de": "Stabi vorne eine Stufe weicher (weniger N/mm) oder Federn vorne weicher (R3E-Menü: Fahrwerk).",
              "en": "Soften front anti-roll bar one step or front springs (R3E menu: Suspension)."},
             {"de": "Bremsbalance 1–2 % nach vorne (R3E-Menü: Bremsen).",
              "en": "Move brake balance 1–2 % forward (R3E menu: Brakes)."}],
            data={"mean_steer": round(mean_steer, 1)}))
    elif corrections_per_min > 6:
        out.append(Finding(
            "oversteer", "handling", "medium",
            {"de": f"Viele Lenkkorrekturen in Kurven ({corrections_per_min:.1f}/min) — Heck neigt zum Übersteuern.",
             "en": f"Many steering corrections in corners ({corrections_per_min:.1f}/min) — rear tends to oversteer."},
            [{"de": "Heckflügel eine Stufe hoch (R3E-Menü: Aero).",
              "en": "Raise rear wing one step (R3E menu: Aero)."},
             {"de": "Stabi hinten weicher (weniger N/mm) oder Differential öffnen (R3E-Menü: Fahrwerk/Getriebe).",
              "en": "Soften rear anti-roll bar or open the differential (R3E menu: Suspension/Drivetrain)."}],
            data={"corrections_per_min": round(corrections_per_min, 1)}))
    return out


def rule_brakes(session, ctx):
    """Bremsbalance-Check auf Lockup-Basis.

    0.4.1: brake_temp-Scheibentemperaturen sind in R3E KEIN zuverlaessiger
    Indikator fuer die Bremsbalance (blockierende Reifen leisten weniger
    Scheiben-Reibung -> Scheiben werden nicht waermer). Nur erkannte Lockups
    (brake > 0.9 + g_long < -0.9 bei Speed) feuern ein Finding; Richtung
    (vorne/hinten) ist aus den Daten nicht ableitbar, deshalb schrittweiser
    Hinweis ohne feste Prozentzahl.
    """
    out = []
    if not session.has("brake"):
        return out
    speed = session.col("speed")
    brake = session.col("brake")
    g_long = session.col("g_long")
    n = len(brake)
    lockups = 0
    for i in range(n):
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        if (brake[i] is not None and brake[i] > 0.9 and s >= ctx.min_speed
                and i < len(g_long) and g_long[i] is not None and g_long[i] < -0.9):
            lockups += 1
    if lockups < 10:
        return out
    out.append(Finding(
        "brake_lockups", "brakes", "medium",
        {"de": f"Häufiges Blockieren erkannt ({lockups} Lockups) — Bremsbalance nicht optimal verteilt.",
         "en": f"Frequent wheel lock-up detected ({lockups} lock-ups) — brake balance not optimally distributed."},
        [{"de": "Bremsbalance schrittweise um 1–2 % nach hinten verschieben, falls die Vorderräder blockieren; umgekehrt bei Heck-Blockieren (R3E-Menü: Bremsen).",
          "en": "Move brake balance 1–2 % rearward step by step if the front wheels lock; forward if the rears lock (R3E menu: Brakes)."}],
        data={"lockups": lockups}))
    return out
def rule_ride_height(session, ctx):
    out = []
    cols = {c: session.col(f"susp_travel_{c}") for c in CORNERS if session.has(f"susp_travel_{c}")}
    if not cols:
        return out
    throttle = session.col("throttle")
    glat = session.col("g_lat")
    speed = session.col("speed")
    n = min((len(c) for c in cols.values()), default=0)
    straight_vals = []
    for i in range(n):
        th = throttle[i] if i < len(throttle) else None
        g = glat[i] if i < len(glat) else None
        s = speed[i] if i < len(speed) and speed[i] is not None else ctx.min_speed
        if th is not None and th > 0.95 and s >= ctx.min_speed and (g is None or abs(g) < 0.2):
            for c in cols.values():
                if i < len(c) and c[i] is not None:
                    straight_vals.append(c[i])
    if not straight_vals:
        return out
    min_travel = min(straight_vals)
    if min_travel <= 2.0:
        out.append(Finding(
            "bottoming", "suspension", "medium",
            {"de": f"Federweg auf Geraden nahe dem Anschlag (min. {min_travel:.1f} mm) — Fahrzeug schlägt durch.",
             "en": f"Suspension travel on straights near the bump stop (min {min_travel:.1f} mm) — car bottoms out."},
            [{"de": "Fahrzeughöhe vorn/hinten je eine Stufe erhöhen (R3E-Menü: Fahrwerk).",
              "en": "Raise ride height front/rear by one step (R3E menu: Suspension)."},
             {"de": "Federn eine Stufe härter, falls die Höhe nicht weiter angehoben werden soll.",
              "en": "Stiffen springs one step if ride height should stay as is."}],
            data={"min_travel": round(min_travel, 1)}))
    return out


def rule_consistency(session, ctx):
    out = []
    if not session.has("lap_time"):
        return out
    lap_time = session.col("lap_time")
    lap_no = session.col("lap_no") if session.has("lap_no") else None
    dist = session.col("lap_distance") if session.has("lap_distance") else None
    laps = []
    if lap_no is not None and dist is not None:
        # 1.1.0.1: nur vollständige Runden werten — lap_time direkt vor
        # einem lap_no-Wechsel. Fenster-Artefakte (Reset mitten in der
        # Runde, Standstart-Reste, Werte um 10 s) fallen so raus.
        n = min(len(lap_time), len(lap_no), len(dist))
        for i in range(n - 1):
            v = lap_time[i]
            if (v is not None and v > 30
                    and lap_no[i] is not None and lap_no[i + 1] is not None
                    and lap_no[i + 1] > lap_no[i]
                    and dist[i] is not None and dist[i] > 500
                    and (not laps or abs(laps[-1] - v) > 1e-6)):
                laps.append(v)
    if len(laps) < 3:
        # Fallback für alte Logs ohne lap_no/lap_distance
        prev = None
        for v in lap_time:
            if v is not None and v > 30 and v != prev:
                laps.append(v)
            if v is not None:
                prev = v
    if len(laps) < 3:
        return out
    best = min(laps)
    med = sorted(laps)[len(laps) // 2]
    delta = (med - best) / best * 100.0
    if delta > 1.0:
        out.append(Finding(
            "consistency", "consistency", "low",
            {"de": f"Rundenzeiten schwanken um {delta:.1f} % zwischen Best- ({best:.2f} s) und Mittellap ({med:.2f} s).",
             "en": f"Lap times vary by {delta:.1f} % between best ({best:.2f} s) and median lap ({med:.2f} s)."},
            [{"de": "Setup-Schritte einzeln testen und nur beibehalten, wenn die Streuung sinkt.",
              "en": "Test setup changes one at a time and keep them only if the spread shrinks."}],
            data={"delta_pct": round(delta, 1)}))
    return out


def rule_aero(session, ctx):
    """0.9.4.0: Abtriebsbalance aus dem Lenkaufwand Schnell- vs. Langsamkurven.

    Physik: In Schnellkurvenlastet der Abtrieb, in Langsamkurven spielt er
    kaum eine Rolle. Benötigt das Auto in Schnellkurven deutlich mehr
    Lenkwinkel pro g Querbeschleunigung als in Langsamkurven, fehlt Abtrieb
    vorn (hecklastige Aero-Balance); wird das Heck in Schnellkurven bei
    kleinem Lenkaufwand unruhig (viele Korrekturen), fehlt Abtrieb hinten.
    """
    out = []
    if not (session.has("steer") and session.has("g_lat") and session.has("speed")):
        return out
    speed, steer, glat = session.col("speed"), session.col("steer"), session.col("g_lat")
    n = min(len(speed), len(steer), len(glat))
    fast_pg, slow_pg = [], []
    prev_fast = None
    prev_d = None
    fast_corrections = 0
    for i in range(n):
        s, g, st = speed[i], glat[i], steer[i]
        if (s is None or g is None or st is None
                or abs(g) < 0.8 or s < ctx.min_speed):
            continue
        pg = abs(st) / max(abs(g), 0.1)
        if s >= ctx.aero_fast_speed:
            fast_pg.append(pg)
            if prev_fast is not None:
                d = st - prev_fast
                if prev_d is not None and prev_d * d < 0 and abs(d) > 0.5:
                    fast_corrections += 1
                prev_d = d
            prev_fast = st
        elif s <= ctx.aero_slow_speed:
            slow_pg.append(pg)
    if len(fast_pg) < ctx.aero_min_samples or len(slow_pg) < ctx.aero_min_samples:
        return out
    fast_avg = sum(fast_pg) / len(fast_pg)
    slow_avg = sum(slow_pg) / len(slow_pg)
    if slow_avg <= 0.2:
        return out
    ratio = fast_avg / slow_avg
    time = session.col("time")
    duration_min = ((time[-1] - time[0]) / 60.0) if len(time) > 1 and time[0] is not None and time[-1] is not None else 1.0
    fast_corr_min = fast_corrections / max(duration_min, 1e-9)
    if ratio > 1.4:
        out.append(Finding(
            "aero_understeer", "aero", "medium",
            {"de": f"Zu viel Lenkaufwand in Schnellkurven ({fast_avg:.1f}° pro g über {ctx.aero_fast_speed:.0f} km/h "
                   f"gegenüber {slow_avg:.1f}° pro g in Langsamkurven) — Abtriebsbalance ist zu hecklastig.",
             "en": f"Excess steering effort in fast corners ({fast_avg:.1f}° per g above {ctx.aero_fast_speed:.0f} km/h "
                   f"vs. {slow_avg:.1f}° per g in slow corners) — aero balance is too rear-heavy."},
            [{"de": "Frontflügel eine Stufe höher (R3E-Menü: Aero).",
              "en": "Raise front wing one step (R3E menu: Aero)."},
             {"de": "Alternativ Heckflügel eine Stufe niedriger — senkt Luftwiderstand und hält Abtrieb vorn.",
              "en": "Alternatively lower rear wing one step — less drag, keeps front downforce."}],
            data={"fast_steer_per_g": round(fast_avg, 1),
                  "slow_steer_per_g": round(slow_avg, 1),
                  "ratio": round(ratio, 2),
                  "fast_speed": ctx.aero_fast_speed}))
    elif ratio < 0.7 and fast_corr_min > 6.0:
        out.append(Finding(
            "aero_oversteer", "aero", "medium",
            {"de": f"Heck in Schnellkurven unruhig ({fast_corr_min:.1f} Lenkkorrekturen/min bei "
                   f"{fast_avg:.1f}° pro g) — Abtrieb hinten fehlt.",
             "en": f"Rear is nervous in fast corners ({fast_corr_min:.1f} steering corrections/min at "
                   f"{fast_avg:.1f}° per g) — rear downforce is missing."},
            [{"de": "Heckflügel eine Stufe höher (R3E-Menü: Aero).",
              "en": "Raise rear wing one step (R3E menu: Aero)."},
             {"de": "Stabi hinten eine Stufe weicher (weniger N/mm), falls mehr Abtrieb nicht erwünscht.",
              "en": "Soften rear anti-roll bar one step if more downforce is not wanted."}],
            data={"fast_steer_per_g": round(fast_avg, 1),
                  "slow_steer_per_g": round(slow_avg, 1),
                  "ratio": round(ratio, 2),
                  "fast_corrections_per_min": round(fast_corr_min, 1),
                  "fast_speed": ctx.aero_fast_speed}))
    return out


def rule_wheel_temp_detail(session, ctx):
    """Band-5-Datenanalyse als Setup-Regel: Stint-Verlauf je Rad.

    Schärfer als der Achs-Durchschnitt der letzten Runden
    (rule_tyre_temps):
      * Stint-Trend: Liegt eine Achse am Ende UEBER dem Fenster und
        steigt weiter, arbeitet der Reifen zu viel -> Druck zu niedrig.
        Liegt sie deutlich UNTER dem Fenster und kommt nicht an ->
        Druck zu hoch / Reifen erreicht Arbeitsbereich nie.
      * Seiten-Spreizung je Achse: Ein Rad deutlich heisser als sein
        Partner = Lastverschiebung/Streckengeometrie (Hinweis, R3E hat
        Sturz/Druck nicht pro Seite einstellbar).
    """
    out = []
    wd = wheel_temp_stint(session)
    if not wd or not wd.get("series"):
        return out
    series = wd["series"]
    n = max((len(v) for v in series.values()), default=0)
    if n < 20:
        return out
    vehicle = (getattr(ctx, "vehicle", "") or "").lower()
    vclass = (getattr(ctx, "vehicle_class", "") or "").lower()
    window = tyre_window(vehicle, vclass)
    learned = getattr(ctx, "tyre_windows", None) or {}
    for axle, l, r, lbl_de, lbl_en in (
            ("front", "fl", "fr", "Vorderachse", "front axle"),
            ("rear", "rl", "rr", "Hinterachse", "rear axle")):
        sl, sr = series.get(l), series.get(r)
        if not sl or not sr:
            continue
        axle_series = []
        for a, b in zip(sl, sr):
            axle_series.append((a + b) / 2 if (a is not None and b is not None) else None)
        vals = [v for v in axle_series if v is not None]
        if len(vals) < 20:
            continue
        end_avg = sum(vals[int(len(vals) * 0.75):]) / max(len(vals) - int(len(vals) * 0.75), 1)
        v60 = vals[int(len(vals) * 0.6)]
        rise = end_avg - v60
        win = learned.get(axle) or window
        if end_avg > win[1] and rise > 2.0:
            _kpa = kpa_for_deviation(end_avg - win[1])
            out.append(Finding(
                "wheel_temp_trend", "tyres", "medium",
                {"de": f"{lbl_de} über Fenster UND steigt weiter (Ø {end_avg:.1f} °C am Stint-Ende, "
                       f"Ziel {win[0]:.0f}–{win[1]:.0f} °C, +{rise:.1f} °C über die letzten Runden) — "
                       f"Reifen arbeitet zu viel, Druck zu niedrig.",
                 "en": f"{lbl_en} above target and still rising (avg {end_avg:.1f} °C at stint end, "
                       f"target {win[0]:.0f}–{win[1]:.0f} °C, +{rise:.1f} °C over the last laps) — "
                       f"tyre overworked, pressure too low."},
                [{"de": f"Reifendruck {axle} um {_kpa} kPa erhöhen.",
                  "en": f"Raise {axle} tyre pressure by {_kpa} kPa."}],
                data={"axle": axle, "direction": "hot", "end_avg": round(end_avg, 1),
                      "window": [round(win[0], 1), round(win[1], 1)],
                      "rise": round(rise, 1), "kpa": _kpa}))
        elif end_avg < win[0] - 3.0 and rise <= 2.0:
            # 0.3.1.3: KEIN Setup-Griff mehr hier. Der Kalt-Zweig riet
            # frueher "Druck senken", waehrend tyre_temp_window fuer
            # dieselbe Achse "Druck erhoehen" riet (Marcels Session:
            # Vorderachse 69,3/69,4 °C -> +10 vs. -10 kPa im selben
            # Bericht). Die Druck-Empfehlung fuer zu kalte Reifen kommt
            # jetzt ausschliesslich aus dem Temperaturfenster-Befund;
            # hier bleibt nur die Beobachtung (severity low, advice.py
            # leitet aus low-Findings keine Setup-Aenderung ab).
            out.append(Finding(
                "wheel_temp_trend", "tyres", "low",
                {"de": f"{lbl_de} kommt ins Ziel-Fenster ({win[0]:.0f}–{win[1]:.0f} °C) nicht "
                       f"(Ø {end_avg:.1f} °C am Stint-Ende, {rise:+.1f} °C Trend) — "
                       f"Reifen läuft kalt; Druck-Empfehlung siehe Temperaturfenster-Befund.",
                 "en": f"{lbl_en} never reaches the target window ({win[0]:.0f}–{win[1]:.0f} °C) "
                       f"(avg {end_avg:.1f} °C at stint end, {rise:+.1f} °C trend) — "
                       f"tyre runs cold; see the temp-window finding for the pressure advice."},
                [{"de": "Beobachten: Wenn der Reifen auch nach der Druck-Anpassung aus dem "
                        "Temperaturfenster-Befund nicht ansteigt, Ursache suchen (Streckenlast, "
                        "Setup-Verteilung).",
                  "en": "Watch: if the tyre still does not warm up after the pressure change "
                        "from the temp-window finding, look for other causes (track load, "
                        "setup distribution)."}],
                data={"axle": axle, "direction": "cold", "end_avg": round(end_avg, 1),
                      "window": [round(win[0], 1), round(win[1], 1)],
                      "rise": round(rise, 1)}))
        # Seiten-Spreizung je Achse (letzte 30 %)
        diffs = []
        for i in range(int(n * 0.7), n):
            a, b = sl[i], sr[i]
            if a is not None and b is not None:
                diffs.append(a - b)
        if diffs:
            mean_diff = sum(diffs) / len(diffs)
            if abs(mean_diff) > 8.0:
                hot_de = "linken" if mean_diff > 0 else "rechten"
                hot_en = "left" if mean_diff > 0 else "right"
                out.append(Finding(
                    "wheel_side_hot", "tyres", "low",
                    {"de": f"Ein Rad der {lbl_de} deutlich heißer ({abs(mean_diff):.1f} °C Ø-Spreizung, "
                           f"{hot_de} Seite) — Lastverschiebung/Streckengeometrie; Sturz und Druck sind "
                           f"in R3E nur pro Achse einstellbar, kein direkter Setup-Hebel.",
                     "en": f"One {lbl_en} wheel much hotter ({abs(mean_diff):.1f} °C avg split, {hot_en} side) "
                           f"— load shift/track geometry; camber and pressure are per-axle only in R3E, "
                           f"no direct setup lever."},
                    [{"de": "Hinweis, keine Setup-Änderung nötig.",
                      "en": "Informational, no setup change needed."}],
                    data={"axle": axle, "side": "left" if mean_diff > 0 else "right",
                          "spread": round(abs(mean_diff), 1)}))
    return out


def rule_gg_usage(session, ctx):
    """Band-5-g-g-Diagramm als Regel: Fahrer- von Setup-Befunden trennen.

    * Bremsverzögerung weit unter Querg-Potenzial -> Fahrer-Befund
      (später/härter bremsen), KEIN Setup-Fehler — bewusst ohne
      Setup-Vorschlag, damit der Coach nicht am Auto "repariert",
      was der Fahrer noch nicht abruft.
    * Kaum KURVEN-Zeit am Grip-Limit -> Hinweis (Übergrip da, mehr
      trauen). 0.3.3.2: Geraden zaehlen nicht mehr — der Anteil wird
      nur ueber Samples mit |g_lat| >= 0.3 g gebildet, lange Geraden
      drueckten ihn sonst kuenstlich unter die Schwelle.
    """
    out = []
    stats = gg_stats(gg_points(session))
    if not stats:
        return out
    ml, mb = stats["max_lat_g"], stats["max_brake_g"]
    if ml >= 1.0 and mb < 0.75 * ml:
        out.append(Finding(
            "gg_brake_margin", "driver", "medium",
            {"de": f"Bremsverzögerung ({mb:.2f} g) deutlich unter dem Querg-Potenzial "
                   f"({ml:.2f} g) — später und härter bremsen (Fahrer-Befund, kein Setup-Fehler).",
             "en": f"Peak deceleration ({mb:.2f} g) well below the lateral potential "
                   f"({ml:.2f} g) — brake later and harder (driver finding, not a setup issue)."},
            [],
            data={"max_brake_g": mb, "max_lat_g": ml}))
    nc = stats.get("near_limit_corner_pct")
    ref = stats.get("ref_radius_g", stats["max_radius_g"])
    if (nc is not None and nc < 5.0
            and stats.get("corner_pct", 0.0) >= 5.0 and ref >= 0.8):
        out.append(Finding(
            "gg_limit_usage", "driver", "low",
            {"de": f"Nur {nc:.0f} % der Kurvenzeit über 90 % des Grip-Radius — "
                   f"Übergrip vorhanden, mehr ausnutzen (Hinweis).",
             "en": f"Only {nc:.0f} % of corner time above 90 % of the grip radius — "
                   f"grip in reserve, use it (informational)."},
            [],
            data={"near_limit_corner_pct": nc,
                  "corner_pct": stats.get("corner_pct"),
                  "ref_radius_g": ref}))
    return out


RULES = [rule_tyre_temps, rule_handling, rule_aero, rule_brakes, rule_ride_height,
         rule_consistency, rule_wheel_temp_detail, rule_gg_usage]
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def analyze(session, ctx=None):
    ctx = ctx or Ctx()
    # 1.7.0: Fahrzeugname aus dem Coachlog-Meta (falls vorhanden)
    if not getattr(ctx, "vehicle", ""):
        try:
            ctx.vehicle = (getattr(session, "meta", None) or {}).get("vehicle") or ""
        except Exception:
            pass
    findings = []
    # 1.1.0: kurvenweise Balance-Analyse geht vor; mit yaw-Kanälen ersetzt
    # sie die Lenkwinkel-/Aero-Heuristiken (desselbe Signale, echte Messung).
    from .balance import analyze_balance
    bal = analyze_balance(session, ctx)
    findings.extend(bal)
    bal_us_fast = any(f.rule == "balance_understeer" and f.data.get("band") == "fast"
                     for f in bal)
    for rule in RULES:
        if bal and rule is rule_handling:
            continue
        if bal_us_fast and rule is rule_aero:
            continue
        findings.extend(rule(session, ctx))
    # 0.3.1.2 Weber: Bottoming (Federanschlag) je Achse - haengt nicht
    # an der Kurvenanalyse und laeuft auch ohne erkannte Kurven.
    from .balance import bottoming_findings
    findings.extend(bottoming_findings(session, ctx))
    findings.sort(key=lambda f: SEVERITY_ORDER.get(f.severity, 3))
    return findings
