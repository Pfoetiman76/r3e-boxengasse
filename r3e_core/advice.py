"""0.7.0: Konkrete, priorisierte Setup-Hinweise aus den Fundstellen.

Kombiniert die Diagnosen des Regelwerks mit den gespeicherten Setup-Werten
aus setups.json: Wo ein aktueller Wert vorliegt, nennt der Coach ein
konkretes Ziel (z. B. "Stabi vorne: 4 → 3" oder "Bremsbalance: 56 % → 54 %"),
sonst eine klar gerichtete Stufenänderung ("eine Stufe weicher").

1.1.0: Abbildung der kurvenweisen Balance-Fundstellen (balance.py):
Langsamkurven-Untersteuern -> mechanisch (Stabi vorn), Schnellkurven-
Untersteuern -> Aero (Frontflügel), Übersteuern -> Stabi hinten bzw.
Heckflügel.

0.3.x Weber-Umbau ("Fahrdynamik in Perfektion", Kap. 6.4): Die Balance-
Advice folgt der Weber-Matrix nach Kurvenphase — Eingang: Dämpfer
(nach Bremszone Zugstufe vorn), Mitte: Stabi (bei starkem Roll HärTER
statt weicher), Ausgang: Zugstufe vorn bzw. hinten mehr Einfederung;
Fronttriehler bekommen am Ausgang Nachspur hinten. Dämpfer-Advice
erscheint nur bei Autos, deren Fahrwerk im Spiel frei einstellbar ist
(Auto-Filter greift automatisch).

Qt-frei, reine Python-Standardbibliothek — dieselben Regeln wie
parser/rules/store (R3E-Datenkonzept).
"""

from .rules import adjustable_fields, is_fwd, norm_field
from .rules import kpa_for_deviation as _kpa_for_deviation
from .rules import kpa_for_axle_spread as _kpa_for_axle_spread
from .rules import bias_pct_for_disc_spread as _bias_pct_for_disc_spread

ADVICE_HEADER = {
    "de": "Empfohlene nächste Schritte (priorisiert — oben zuerst testen):",
    "en": "Recommended next steps (prioritized — test the top one first):",
}

NO_ADVICE = {
    "de": "Keine konkreten Setup-Änderungen abgeleitet.",
    "en": "No concrete setup changes derived.",
}

LABELS = {
    "arb_front": {"de": "Stabi vorne", "en": "Front anti-roll bar"},
    "arb_rear": {"de": "Stabi hinten", "en": "Rear anti-roll bar"},
    "ride_height_front": {"de": "Fahrzeughöhe vorn", "en": "Front ride height"},
    "ride_height_rear": {"de": "Fahrzeughöhe hinten", "en": "Rear ride height"},
    "wing_front": {"de": "Frontflügel", "en": "Front wing"},
    "wing_rear": {"de": "Heckflügel", "en": "Rear wing"},
    "camber_front": {"de": "Sturz vorne", "en": "Front camber"},
    "camber_rear": {"de": "Sturz hinten", "en": "Rear camber"},
    "brake_bias": {"de": "Bremsbalance", "en": "Brake bias"},
    "pressure_front": {"de": "Reifendruck vorne", "en": "Front tyre pressure"},
    "pressure_rear": {"de": "Reifendruck hinten", "en": "Rear tyre pressure"},
    # 0.4.2: R3E stellt einzelne Räder ein — pro-Rad-Druckfelder
    "pressure_fl": {"de": "Reifendruck VL", "en": "Front-left tyre pressure"},
    "pressure_fr": {"de": "Reifendruck VR", "en": "Front-right tyre pressure"},
    "pressure_rl": {"de": "Reifendruck HL", "en": "Rear-left tyre pressure"},
    "pressure_rr": {"de": "Reifendruck HR", "en": "Rear-right tyre pressure"},
    # 0.3.x Weber-Umbau ("Fahrdynamik in Perfektion"): Dämpferstufen
    # und Spur hinten (Fronttriehler-Trick) als eigene Advice-Felder.
    # R3E-blank: nur bei Autos mit freiem Fahrwerk sichtbar; der
    # Auto-Filter (adjustable_fields) entfernt sie sonst automatisch.
    "damper_front_rebound": {"de": "Zugstufe vorn", "en": "Front rebound"},
    "damper_rear_rebound": {"de": "Zugstufe hinten", "en": "Rear rebound"},
    "damper_front_bump": {"de": "Druckstufe vorn (Lowspeed)", "en": "Front bump (low-speed)"},
    "damper_rear_bump": {"de": "Druckstufe hinten (Lowspeed)", "en": "Rear bump (low-speed)"},
    "toe_rear": {"de": "Spur hinten", "en": "Rear toe"},
}

UNITS = {
    "brake_bias": "%",
    "pressure_front": "kPa",
    "pressure_rear": "kPa",
}


def _num(v):
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float)) else None


def _fmt(v):
    return f"{v:g}"


def _label(field, lang):
    return LABELS.get(field, {}).get(lang, field)


def _unit(field):
    return UNITS.get(field, "")


def _is_pressure(field):
    return field in ("pressure_front", "pressure_rear")


def _disp(field, v):
    """Anzeigewert: Reifendruck intern bar, Anzeige kPa (1.8.0.1,
    wie im R3E-Setup-Bildschirm)."""
    return v * 100.0 if (_is_pressure(field) and v is not None) else v


def _item(rule, severity, field, current, target, text):
    return {
        "rule": rule,
        "severity": severity,
        "field": field,
        "current": current,
        "target": target,
        "text": text,
    }


def _with_value(rule, severity, field, current, target, direction_de, direction_en,
                reason_de, reason_en):
    unit = _unit(field)
    suffix = f" {unit}" if unit else ""
    cur_s = f"{_fmt(_disp(field, current))}{suffix}"
    tgt_s = f"{_fmt(_disp(field, target))}{suffix}"
    label_de, label_en = _label(field, "de"), _label(field, "en")
    return _item(rule, severity, field, current, target,
                 {"de": f"{label_de}: {cur_s} → {tgt_s} ({direction_de}; Grund: {reason_de}).",
                  "en": f"{label_en}: {cur_s} → {tgt_s} ({direction_en}; reason: {reason_en})."})


def _without_value(rule, severity, field, change_de, change_en):
    label_de, label_en = _label(field, "de"), _label(field, "en")
    return _item(rule, severity, field, None, None,
                 {"de": f"{label_de} {change_de}.",
                  "en": f"{label_en} {change_en}."})


def _step_advice(rule, severity, field, delta, word_de, word_en, reason_de, reason_en, chassis):
    """Stufenfeld (Stabi/Fahrzeughöhe): Ziel = aktueller Wert ± 1 Stufe."""
    if field.startswith("arb_"):
        # 0.4.2.1: Stabi-Werte sind N/mm — härter = mehr N/mm (Marcel)
        word_de = "härter (mehr N/mm)" if delta > 0 else "weicher (weniger N/mm)"
        word_en = "stiffer (more N/mm)" if delta > 0 else "softer (less N/mm)"
    current = _num((chassis or {}).get(field))
    if current is not None:
        return _with_value(rule, severity, field, current, current + delta,
                           f"eine Stufe {word_de}", f"one step {word_en}",
                           reason_de, reason_en)
    return _without_value(rule, severity, field,
                          f"eine Stufe {word_de}", f"one step {word_en}")


def _delta_advice(rule, severity, field, delta, reason_de, reason_en, values):
    """Zielfeld mit Einheit (Druck, Bremsbalance): Ziel = aktueller Wert + delta."""
    current = _num((values or {}).get(field))
    unit = _unit(field)
    amount = _fmt(_disp(field, float(abs(delta))))
    if field == "brake_bias":
        # 0.4.1 Marcel: Bremsbalance nicht "erhöhen/senken", sondern Richtung
        word_de, word_en = ("nach vorne", "forward") if delta > 0 else ("nach hinten", "rearward")
    else:
        word_de, word_en = ("erhöhen", "raise") if delta > 0 else ("senken", "lower")
    if current is not None:
        return _with_value(rule, severity, field, current, current + delta,
                           f"{word_de} um {amount} {unit}", f"{word_en} by {amount} {unit}", reason_de, reason_en)
    return _without_value(rule, severity, field,
                          f"um {amount} {unit} {word_de}", f"{word_en} by {amount} {unit}")


# Faustregel-Helfer (_kpa_for_deviation/_kpa_for_axle_spread) kommen aus
# rules.py — dort nutzen sie auch die Finding-Texte dieselbe Logik.


STATE_WORDS = {
    "cold": {"de_word": "erhöhen", "en_word": "raise", "state_de": "Reifen zu kalt",
             "state_en": "tyres too cold"},
    "hot": {"de_word": "senken", "en_word": "lower", "state_de": "Reifen zu heiß",
            "state_en": "tyres too hot"},
}


def _pressure_window_advice(rule, severity, state, tires, axle=None, data=None):
    words = STATE_WORDS.get(state, STATE_WORDS["hot"])
    out = []
    # Abweichung vom Zielfenster messen (rules liefert avg + window im
    # data-Dict) und die kPa-Menge daraus ableiten statt fix 10 kPa.
    data = data or {}
    avg = _num(data.get("avg"))
    win = data.get("window") or []
    dev_c = None
    if avg is not None and len(win) == 2:
        try:
            lo_t, hi_t = float(win[0]), float(win[1])
            if state == "cold":
                dev_c = lo_t - avg
            else:
                dev_c = avg - hi_t
        except (TypeError, ValueError):
            dev_c = None
    kpa = _kpa_for_deviation(dev_c)
    _given = _num(data.get("kpa"))
    if _given is not None and _given > 0:
        kpa = int(_given)   # von rules vorberechnet (konsistent mit Finding-Text)
    # 1.1.0.1: Fenster-Finding ist achsenspezifisch -> nur diese Achse raten
    if axle == "front":
        fields = ("pressure_front",)
    elif axle == "rear":
        fields = ("pressure_rear",)
    else:
        fields = ("pressure_front", "pressure_rear")
    for field in fields:
        current = _num((tires or {}).get(field))
        delta = (kpa / 100.0) if state == "cold" else -(kpa / 100.0)
        if current is not None:
            out.append(_with_value(rule, severity, field, current, current + delta,
                                   f"{words['de_word']} um {kpa:.0f} kPa", f"{words['en_word']} by {kpa:.0f} kPa",
                                   words["state_de"], words["state_en"]))
        else:
            out.append(_item(
                rule, severity, field, None, None,
                {"de": f"{_label(field, 'de')} um {kpa:.0f} kPa {words['de_word']} ({words['state_de']}).",
                 "en": f"{_label(field, 'en')} {words['en_word']} by {kpa:.0f} kPa ({words['state_en']})."}))
    return out


def build_advice(findings, chassis=None, tires=None, vehicle=None, vehicle_class=""):
    """Priorisierte concrete Änderungsvorschläge aus Finding-Objekten.

    chassis/tires: gespeicherte Werte aus setups.json (optional). Ohne
    gespeicherte Werte bleibt der Hinweis eine Stufenangabe. Die
    Reihenfolge folgt den Fundstellen (analyze sortiert bereits high → low).
    vehicle: Fahrzeugname (Meta) — filtert Vorschläge auf die im Spiel
    einstellbaren Parameter (rules.adjustable_fields, 1.7.0.2).
    Seit dem Setup-Leitfaden (Quicker Laps Engineered) wird die Liste
    abschließend nach dessen Abstimm-Reihenfolge sortiert: 1. Reifendruck,
    2. Stabilisatoren, 3. Bremsbalance, danach Feinschliff (Sturz, Flügel,
    Fahrhöhe, Elektronik). Dedup bleibt davor: die wichtigste Nennung
    eines Feldes gewinnt, hier aendert sich nur die Anzeige-Reihenfolge.
    """
    chassis = chassis or {}
    tires = tires or {}
    out = []
    # 0.3.x Weber: Roll-Befunde (balance.py chassis_roll) koppeln mit der
    # Balance-Advice — bei starkem Roll einer Achse empfiehlt Weber den
    # Stabi dieser Achse HAERTER statt weicher.
    roll_axles = set()
    for f in findings:
        if getattr(f, "rule", "") == "chassis_roll" and getattr(f, "data", None):
            # 0.3.1.2: konsolidierter Roll-Befund traegt alle Achsen in
            # data["axles"]; Einzeltreffer weiter ueber data["axle"].
            axles = f.data.get("axles")
            if axles:
                roll_axles.update(a for a in axles if a)
            else:
                axle = f.data.get("axle")
                if axle:
                    roll_axles.add(axle)
    for f in findings:
        data = getattr(f, "data", None) or {}
        rule, sev = f.rule, f.severity
        if sev == "low":
            # 1.7.0: low = Hinweis (Streckengeometrie, FWD-normal) —
            # keine Setup-Aenderung, keine Advice.
            continue
        if rule == "understeer":
            # 0.3.x Weber: starkes Front-Roll (chassis_roll-Fundstelle)
            # dreht den Stabi-Hebel um — härter statt weicher.
            if "front" in roll_axles:
                out.append(_step_advice(rule, sev, "arb_front", +1, "härter", "stiffer",
                                        "Untersteuern in Kurven bei starkem Front-Roll "
                                        "(Weber: Stabi vorne härter)",
                                        "understeer in corners with heavy front roll "
                                        "(Weber: stiffer front ARB)",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                        "Untersteuern in Kurven", "understeer in corners", chassis))
            # Zweit-Hebel Bremsbalance: keine Messgroesse, deshalb nach
            # Schwere des Befunds staffeln (high -> 3 %, sonst 2 %).
            _bb = 3.0 if sev == "high" else 2.0
            out.append(_delta_advice(rule, sev, "brake_bias", +_bb,
                                      "Untersteuern in Kurven", "understeer in corners", chassis))
        elif rule == "oversteer":
            if "rear" in roll_axles:
                # 0.3.x Weber: Heck rollt stark -> Stabi hinten härter
                out.append(_step_advice(rule, sev, "arb_rear", +1, "härter", "stiffer",
                                        "Übersteuerneigung bei starkem Heck-Roll "
                                        "(Weber: Stabi hinten härter)",
                                        "oversteer tendency with heavy rear roll "
                                        "(Weber: stiffer rear ARB)",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                        "Übersteuerneigung des Hecks", "rear oversteer tendency", chassis))
        elif rule == "aero_understeer":
            # 0.9.4.0: Abtriebsbalance zu hecklastig — mehr Abtrieb vorn
            # (oder weniger hinten, wenn Luftwiderstand zählt).
            out.append(_step_advice(rule, sev, "wing_front", +1, "höher", "higher",
                                    "hoher Lenkaufwand in Schnellkurven — Abtrieb vorn fehlt",
                                    "excess steering effort in fast corners — front downforce missing",
                                    chassis))
            out.append(_step_advice(rule, sev, "wing_rear", -1, "niedriger", "lower",
                                    "Alternative zu mehr Frontabtrieb: Heckflügel senken",
                                    "alternative to more front downforce: lower the rear wing",
                                    chassis))
        elif rule == "aero_oversteer":
            # 0.9.4.0: Heck in Schnellkurven unruhig — Abtrieb hinten fehlt.
            out.append(_step_advice(rule, sev, "wing_rear", +1, "höher", "higher",
                                    "Heck in Schnellkurven unruhig — Abtrieb hinten fehlt",
                                    "nervous rear in fast corners — rear downforce missing",
                                    chassis))
        elif rule == "balance_understeer":
            # 0.3.x Weber-Matrix ("Fahrdynamik in Perfektion",
            # Vorgehensweise bei Untersteuern): Der Hebel haengt an
            # Kurvenphase und Band, nicht mehr pauschal am Stabi.
            band = data.get("band", "slow")
            phase = data.get("phase", "mid")
            if phase == "exit":
                # Ausgang: Zugstufe vorn; Fronttriehler zusaetzlich
                # Nachspur hinten (Weber-Sonderfall Frontantrieb) —
                # nie mit hartem Heckdaempfer kombinieren.
                out.append(_step_advice(rule, sev, "damper_front_rebound", +1, "härter", "stiffer",
                                        "Untersteuern am Kurvenausgang (Weber: vorn mehr Zugstufe)",
                                        "understeer on corner exit (Weber: more front rebound)",
                                        chassis))
                if vehicle and is_fwd(vehicle):
                    out.append(_step_advice(rule, sev, "toe_rear", +1,
                                            "in Richtung Nachspur", "towards toe-in",
                                            "Fronttriehler schiebt unter Gas aus der Kurve "
                                            "(Weber: Nachspur hinten lässt das Heck mitlenken)",
                                            "FWD pushes out of corners under power "
                                            "(Weber: rear toe-in makes the rear follow)",
                                            chassis))
            elif phase == "entry":
                if data.get("entry_brake"):
                    # Weber: Eingang nach harter Bremszone -> vorn mehr Zugstufe
                    out.append(_step_advice(rule, sev, "damper_front_rebound", +1, "härter", "stiffer",
                                            "Untersteuern direkt nach harter Bremszone "
                                            "(Weber: vorn mehr Zugstufe)",
                                            "understeer right after hard braking "
                                            "(Weber: more front rebound)",
                                            chassis))
                else:
                    # Weber: mittel/niedriges Tempo -> vorn weniger
                    # Druckstufe, vorn mehr Sturz
                    out.append(_step_advice(rule, sev, "damper_front_bump", -1, "weicher", "softer",
                                            "Untersteuern beim Einlenken ohne Bremszone "
                                            "(Weber: vorn weniger Druckstufe)",
                                            "understeer on entry without braking "
                                            "(Weber: less front bump)",
                                            chassis))
                    out.append(_step_advice(rule, sev, "camber_front", -1, "negativer", "more negative",
                                            "Untersteuern beim Einlenken (Weber: vorn mehr Sturz)",
                                            "understeer on entry (Weber: more front camber)",
                                            chassis))
            elif band == "fast":
                out.append(_step_advice(rule, sev, "wing_front", +1, "höher", "higher",
                                        "Untersteuern in Schnellkurven (Gierraten-Messung) — Abtrieb vorn fehlt",
                                        "understeer in fast corners (yaw-rate measurement) — front downforce missing",
                                        chassis))
            elif "front" in roll_axles:
                # Weber: Mitte + Front rollt stark -> Stabi vorn HAERTER
                out.append(_step_advice(rule, sev, "arb_front", +1, "härter", "stiffer",
                                        "Untersteuern in der Mitte bei starkem Front-Roll "
                                        "(Weber: Stabi vorne härter statt weicher)",
                                        "mid-corner understeer with heavy front roll "
                                        "(Weber: stiffer front ARB, not softer)",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                        "Untersteuern beim Einlenken (Gierraten-Messung)",
                                        "understeer on corner entry (yaw-rate measurement)",
                                        chassis))
        elif rule == "balance_oversteer":
            # 0.3.x Weber-Matrix (Vorgehensweise bei Übersteuern):
            # phase entscheidet — Eingang: Druckstufen, Mitte: Stabi
            # (härter bei Roll, sonst weicher), Ausgang: hinten mehr
            # Einfederung beim Gas zulassen.
            phase = data.get("phase", "mid")
            if phase == "entry":
                out.append(_step_advice(rule, sev, "damper_front_bump", -1, "weicher", "softer",
                                        "Übersteuern beim Einlenken (Weber: vorn weniger Druckstufe)",
                                        "oversteer on entry (Weber: less front bump)",
                                        chassis))
                out.append(_step_advice(rule, sev, "damper_rear_bump", +1, "härter", "stiffer",
                                        "Übersteuern beim Einlenken (Weber: hinten mehr Druckstufe)",
                                        "oversteer on entry (Weber: more rear bump)",
                                        chassis))
            elif phase == "exit":
                out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                        "Traktions-Übersteuern am Ausgang "
                                        "(Weber: hinten mehr Einfederung beim Gas zulassen)",
                                        "traction oversteer on exit "
                                        "(Weber: allow more rear travel under power)",
                                        chassis))
                out.append(_step_advice(rule, sev, "damper_rear_bump", -1, "weicher", "softer",
                                        "Traktions-Übersteuern am Ausgang (Lowspeed-Druck hinten)",
                                        "traction oversteer on exit (rear low-speed bump)",
                                        chassis))
            else:
                if "rear" in roll_axles:
                    # Weber: Mitte + Heck rollt stark -> Stabi hinten HAERTER
                    out.append(_step_advice(rule, sev, "arb_rear", +1, "härter", "stiffer",
                                            "Übersteuern in der Mitte bei starkem Heck-Roll "
                                            "(Weber: Stabi hinten härter statt weicher)",
                                            "mid-corner oversteer with heavy rear roll "
                                            "(Weber: stiffer rear ARB, not softer)",
                                            chassis))
                else:
                    out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                            "Übersteuern des Hecks (Gierraten-/Gegenlenk-Messung)",
                                            "rear oversteer (yaw-rate/countersteer measurement)",
                                            chassis))
                if data.get("band") == "fast":
                    out.append(_step_advice(rule, sev, "wing_rear", +1, "höher", "higher",
                                            "Übersteuern in Schnellkurven — Abtrieb hinten fehlt",
                                            "oversteer in fast corners — rear downforce missing",
                                            chassis))
        elif rule == "wheel_temp_trend":
            # Band 5: Stint-Verlauf — Achse ueber Fenster UND steigend
            # (Druck zu niedrig) bzw. erreicht Fenster nie (Druck zu hoch).
            # kPa hat rules bereits aus der Abweichung berechnet.
            axle = data.get("axle", "front")
            field = "pressure_front" if axle == "front" else "pressure_rear"
            direction = data.get("direction", "hot")
            _given = _num(data.get("kpa"))
            kpa = int(_given) if (_given is not None and _given > 0) else 10
            delta = (kpa / 100.0) if direction == "hot" else -(kpa / 100.0)
            reason_de = ("Temperatur steigt am Stint-Ende weiter über das Zielfenster"
                         if direction == "hot" else
                         "Reifen erreicht das Zielfenster über den Stint nicht")
            reason_en = ("temperature keeps climbing past the target window at stint end"
                         if direction == "hot" else
                         "tyre never reaches the target window over the stint")
            out.append(_delta_advice(rule, sev, field, delta, reason_de, reason_en, tires))
        elif rule == "tire_wear_axle":
            # 1.1.0: Achs-Verschleiß aus Rest-Grip — Balance-Arbeit lenken
            direction = data.get("direction", "front")
            if direction == "front":
                out.append(_step_advice(rule, sev, "arb_front", -1, "weicher", "softer",
                                        "Vorderachse nutzt sich schneller ab — Front entlasten",
                                        "front axle wears faster — unload the front",
                                        chassis))
            else:
                out.append(_step_advice(rule, sev, "arb_rear", -1, "weicher", "softer",
                                        "Hinterachse nutzt sich schneller ab — Heck entlasten",
                                        "rear axle wears faster — unload the rear",
                                        chassis))
        elif rule == "tire_wear_side":
            # 1.1.0: Rest-Grip-Spreizung je Achse — Sturz-Seite korrigieren
            axle = data.get("axle", "front")
            field = "camber_front" if axle == "front" else "camber_rear"
            lower = data.get("lower", "left")
            low_de = "linken" if lower == "left" else "rechten"
            low_en = "left" if lower == "left" else "right"
            axle_de = "vorne" if axle == "front" else "hinten"
            axle_en = "front" if axle == "front" else "rear"
            out.append(_item(rule, sev, field, None, None,
                             {"de": f"Sturz {axle_de} auf der {low_de} Seite um eine Stufe negativer — "
                                    f"der Reifen dort trägt mehr Last (Rest-Grip-Spreizung).",
                              "en": f"One step more negative camber {axle_en} on the {low_en} side — "
                                    f"that tyre carries more load (remaining-grip split)."}))
        elif rule == "brake_lockups":
            # 0.4.1: Lockup-basiert, kein konkreter Prozentwert (Richtung aus
            # den Daten nicht ableitbar). Freitext-Advice mit Feld brake_bias.
            lockups = _num(data.get("lockups")) or 0
            out.append(_delta_advice(rule, sev, "brake_bias", -2.0,
                                     f"{int(lockups)} Lockups erkannt — Richtung hinten testen",
                                     f"{int(lockups)} lock-ups detected — try rearward",
                                     chassis))
        elif rule == "tyre_temp_balance":
            direction = data.get("direction", "front_hot")
            field = "pressure_front" if direction == "front_hot" else "pressure_rear"
            reason_de = ("Vorderreifen deutlich heißer" if direction == "front_hot"
                         else "Hinterreifen deutlich heißer")
            reason_en = ("front tyres much hotter" if direction == "front_hot"
                         else "rear tyres much hotter")
            # Menge aus der gemessenen Achs-Spreizung statt fix 10 kPa
            spread_c = None
            front, rear = _num(data.get("front")), _num(data.get("rear"))
            if front is not None and rear is not None:
                spread_c = abs(front - rear)
            kpa = _kpa_for_axle_spread(spread_c)
            _given = _num(data.get("kpa"))
            if _given is not None and _given > 0:
                kpa = int(_given)  # von rules vorberechnet
            out.append(_delta_advice(rule, sev, field, -(kpa / 100.0), reason_de, reason_en, tires))
        elif elif rule == "tyre_temp_side":
            # 0.4.2: pro-Rad-Advice — heiße Seite senken, kalte erhöhen
            hot = data.get("hotter", "left")
            cold = "right" if hot == "left" else "left"
            kpa = _num(data.get("kpa")) or 5
            hot_rad = "fl" if hot == "left" else "fr"
            hot_rad_rear = "rl" if hot == "left" else "rr"
            cold_rad = "fr" if hot == "left" else "fl"
            cold_rad_rear = "rr" if hot == "left" else "rl"
            for f, d in ((f"pressure_{hot_rad}", -kpa), (f"pressure_{hot_rad_rear}", -kpa),
                         (f"pressure_{cold_rad}", kpa), (f"pressure_{cold_rad_rear}", kpa)):
                out.append(_delta_advice(rule, sev, f, float(d),
                                         "links/rechts ungleich",
                                         "left/right imbalance", chassis))
        elif rule == "tyre_temp_window":
            out.extend(_pressure_window_advice(rule, sev, data.get("state", "hot"), tires,
                                               data.get("axle"), data=data))
        elif rule == "bottoming":
            for field in ("ride_height_front", "ride_height_rear"):
                out.append(_step_advice(rule, sev, field, +1, "höher", "higher",
                                        "Fahrzeug schlägt auf Geraden durch",
                                        "car bottoms out on straights", chassis))

    # 1.8.0: Auto-Filter — nur Parameter vorschlagen, die im Spiel fuer
    # dieses Auto auch einstellbar sind (3 Stufen: Auto -> Klasse ->
    # universeller Fallback). Ohne Fahrzeugangabe (alte Logs) keine
    # Einschraenkung.
    # 0.3.2.0: Klasse (Klartext) zuerst, Name als Legacy-Fallback
    allowed = adjustable_fields(vehicle, vehicle_class) if (vehicle or vehicle_class) else None
    if allowed is not None:
        out = [a for a in out
               if not a.get("field") or a["field"] in allowed
               or norm_field(a["field"]) in allowed]

    # 1.1.0.3: Redundanz-Filter. Band-Findings desselben Signals (z. B.
    # Untersteuern in Langsam- UND Mittelkurven) mappen auf dieselbe Änderung
    # ("Stabi vorne weicher"), weitere Regeln können dasselbe Setup-Feld
    # erneut nennen. Jedes Setup-Feld landet nur EINMAL in der Liste — die
    # erste (= wichtigste, analyze sortiert high→low) Nennung gewinnt. Das
    # entfernt auch widersprüchliche Zweit-Empfehlungen am selben Feld.
    # Freitext-Hinweise ohne Feld (z. B. Reifendruck je Seite) werden über
    # ihren Wortlaut entdoppelt.
    seen = set()
    uniq = []
    for a in out:
        key = a.get("field") or (a.get("text") or {}).get("de", "")
        if key in seen:
            continue
        seen.add(key)
        uniq.append(a)

    # Setup-Leitfaden: Abstimm-Reihenfolge (Druck -> ARB -> Bremsbalance ->
    # Dämpfer -> Feinschliff). Stabil sortiert: gleiche Prioritaet behaelt die
    # Fundstellen-Reihenfolge (high -> low) bei. Dämpfer (0.3.x Weber:
    # Zugstufe zuerst, Lowspeed-Druck fürs Einlenken) stehen nach der
    # Bremsbalance — Zugstufen-Advice taucht damit vor Druckstufen auf.
    FIELD_ORDER = {
        "pressure_front": 0, "pressure_rear": 0,   # 1. Reifendruck
        "arb_front": 1, "arb_rear": 1,             # 2. Stabilisatoren
        "brake_bias": 2,                           # 3. Bremsbalance
        "damper_front_rebound": 3, "damper_rear_rebound": 3,   # 4. Dämpfer
        "damper_front_bump": 3, "damper_rear_bump": 3,
        "camber_front": 4, "camber_rear": 4,       # Feinschliff ab hier
        "wing_front": 5, "wing_rear": 5,
        "ride_height_front": 6, "ride_height_rear": 6,
        "tc": 7, "abs": 7,
        "toe_rear": 8,
    }

    def _prio(item):
        field = item.get("field")
        if field in FIELD_ORDER:
            return FIELD_ORDER[field]
        # Freitext-Druck-Hinweise (tyre_temp_side) zaehlen zum Reifendruck
        if field is None and item.get("rule") == "tyre_temp_side":
            return 0
        return 9

    ordered = sorted(enumerate(uniq), key=lambda p: (_prio(p[1]), p[0]))
    uniq = [a for _, a in ordered]
    return uniq


def advice_dicts(advice, lang="de"):
    """Maschinenlesbar (Persistenz immer Deutsch — wie finding_dicts)."""
    return [
        {
            "rule": a["rule"],
            "severity": a["severity"],
            "field": a["field"],
            "current": a["current"],
            "target": a["target"],
            "text": a["text"].get(lang, a["text"].get("de", "")),
        }
        for a in advice
    ]


def render_lines(advice, lang="de"):
    """Nummerierte Zeilen (ohne Kopfzeile) für Bericht/GUI."""
    return [f"{i}) {a['text'].get(lang, a['text'].get('de', ''))}"
            for i, a in enumerate(advice, 1)]
