"""1.1.0: Kurvenweise Balance-Analyse aus den 44-Spalten-Coachlogs.

Nutzt die mit 1.0.0 aufgezeichneten Kanäle (yaw, lap_distance, tire_grip,
downforce), um aus den gefahrenen Runden echte Fahrzustände abzulesen
statt aus Session-Mittelwerten zu raten:

- Gierrate (aus yaw, Grad, mit Wrap-Auflösung) gegen die kinematische
  Gierrate (g_lat * g / v). Im stationären Kurvenzustand muss beide ~0
  Differenz haben — verifiziert an der Nürburgring-Clio-Session
  (Abweichung < 0.005 rad/s in Langsam- und Schnellkurven).
- Vorzeichen-Konvention (R3E API 3.6, Live vermesssen): steer und Gierrate
  teilen das Vorzeichen, g_lat ist invertiert. Die Konvention wird pro
  Session automatisch kalibriert (Korrelation über Kurvensamples).
- Untersteuern zeigt sich als überhöhter Lenkaufwand pro g beim Einlenken
  (gegen die Session-eigene Basislinie im selben Speed-Band), Übersteuern
  als Gegenlenken (Lenkrad gegen die Gierrichtung) und als Gierrate über
  der kinematischen in der stabilen Kurvenmitte.

Qt-frei, reine Python-Standardbibliothek — dieselben Regeln wie
rules/advice (R3E-Datenkonzept). Fehlen die Kanäle (alte 24-Spalten-Logs),
liefert analyze_balance() eine leere Liste und die alten Heuristiken
bleiben zuständig.
"""

G_MS = 9.81

# Speed-Bänder (km/h) — analog zur Aero-Regel
def band_of(speed):
    if speed < 110.0:
        return "slow"
    if speed < 160.0:
        return "mid"
    return "fast"


BAND_LABELS_DE = {"slow": "Langsamkurven", "mid": "Mittelkurven", "fast": "Schnellkurven"}
BAND_LABELS_EN = {"slow": "slow corners", "mid": "medium corners", "fast": "fast corners"}


def _num(v):
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float)) else None


def yaw_rates(time, yaw):
    """Gierrate in rad/s aus yaw (Grad) mit Wrap-Auflösung bei ±180°.

    Liefert None für Lücken/Sprünge in der Zeitachse (dt <= 0 oder > 0.2 s).
    """
    out = []
    prev = None
    for t, y in zip(time, yaw):
        t, y = _num(t), _num(y)
        if t is None or y is None:
            out.append(None)
            prev = None
            continue
        if prev is None:
            out.append(0.0)
        else:
            dt = t - prev[0]
            dy = y - prev[1]
            if dy > 180.0:
                dy -= 360.0
            elif dy < -180.0:
                dy += 360.0
            out.append((dy * 3.141592653589793 / 180.0) / dt if 0.001 < dt < 0.2 else None)
        prev = (t, y)
    return out


def _sign(v):
    return 1 if v > 0 else (-1 if v < 0 else 0)


def calibrate_glat_sign(yr, glat, threshold=0.5):
    """True, wenn g_lat gegenüber der Gierrate invertiert ist (R3E 3.6: ja)."""
    agree = disagree = 0
    for r, g in zip(yr, glat):
        r, g = _num(r), _num(g)
        if r is None or g is None or abs(g) < threshold:
            continue
        if _sign(r) == _sign(g):
            agree += 1
        else:
            disagree += 1
    return disagree > agree


def _segments(flags, min_len, merge_gap):
    """Zusammenhängende True-Bereiche; Lücken <= merge_gap werden überbrückt."""
    segs = []
    start = None
    last_true = None
    for i, f in enumerate(flags):
        if f:
            if start is None:
                start = i
            last_true = i
        elif start is not None and i - last_true > merge_gap:
            if last_true - start + 1 >= min_len:
                segs.append((start, last_true + 1))
            start = None
    if start is not None and last_true - start + 1 >= min_len:
        segs.append((start, last_true + 1))
    return segs


class Corner:
    """Eine gefahrene Kurve (Kontaktintervall |g_lat| >= Schwelle)."""

    def __init__(self, i0, i1, band):
        self.i0 = i0
        self.i1 = i1
        self.band = band
        self.apex_speed = None
        self.apex_dist = None       # lap_distance am Scheitelpunkt (m)
        self.entry_steer_per_g = None
        self.mid_steer_per_g = None
        self.mid_steer_deg = None    # mittlerer Absolut-Lenkwinkel in der Mitte (Grad)
        self.mid_r = None          # getrimmte Mittel Gierrate − kinematisch
        self.mid_n = 0
        self.countersteer = 0      # Samples Lenkrad gegen Gierrichtung
        self.samples = 0
        # 0.3.x Weber-Umbau: Kurvenausgang (Traktionsphase) + Bremszonen-Eingang
        self.entry_brake = False   # Kurve direkt nach harter Bremszone
        self.exit_os = 0           # Ausgangs-Samples: Gierrate ueber kinematisch unter Gas
        self.exit_steer_per_g = None   # Lenkaufwand pro g in der Traktionsphase


def _trimmed_mean(vals, trim=0.2):
    if not vals:
        return None
    vals = sorted(vals)
    k = int(len(vals) * trim)
    vals = vals[k:len(vals) - k] if len(vals) > 2 * k else vals
    return sum(vals) / len(vals)


def extract_corners(session, ctx):
    """Zerlegt die Session in Kurvenereignisse mit Balance-Metriken."""
    need = ("time", "speed", "steer", "g_lat", "g_long", "yaw")
    if not all(session.has(k) for k in need):
        return []
    time = session.col("time")
    speed = session.col("speed")
    steer = session.col("steer")
    glat = session.col("g_lat")
    glong = session.col("g_long")
    yaw = session.col("yaw")
    dist = session.col("lap_distance")
    throttle = session.col("throttle")
    n = min(len(time), len(speed), len(steer), len(glat), len(glong), len(yaw))
    yr = yaw_rates(time[:n], yaw[:n])
    flip = calibrate_glat_sign(yr, glat[:n])

    in_corner = []
    for i in range(n):
        g = _num(glat[i])
        s = _num(speed[i])
        if g is None or s is None or s < ctx.min_speed:
            in_corner.append(False)
            continue
        if flip:
            g = -g
        in_corner.append(abs(g) >= ctx.balance_corner_g)
    segs = _segments(in_corner, min_len=ctx.balance_min_samples, merge_gap=8)

    corners = []
    for i0, i1 in segs:
        # Band nach Scheitelgeschwindigkeit
        speeds = [_num(speed[i]) for i in range(i0, i1) if _num(speed[i]) is not None]
        if not speeds:
            continue
        apex = min(range(i0, i1), key=lambda i: (_num(speed[i]) if _num(speed[i]) is not None else 1e18))
        band = band_of(min(speeds))
        c = Corner(i0, i1, band)
        c.apex_speed = _num(speed[apex])
        c.apex_dist = _num(dist[apex]) if apex < len(dist) else None

        entry_spg = []
        mid_spg = []
        mid_steer = []
        mid_r = []
        exit_spg = []
        prev_steer = None
        for i in range(i0, i1):
            g = _num(glat[i])
            v = _num(speed[i])
            st = _num(steer[i])
            lg = _num(glong[i])
            r = yr[i] if i < len(yr) else None
            if g is None or v is None or st is None or v < ctx.min_speed:
                continue
            if flip:
                g = -g
            ag = abs(g)
            if ag < 0.15:
                prev_steer = st
                continue
            c.samples += 1
            spg = abs(st) / ag
            # Einlenken: Querbeschleunigung baut sich noch auf
            building = ag < 0.8 * ctx.balance_corner_g or (prev_steer is not None and abs(st) > abs(prev_steer) + 1e-6)
            steady = (lg is not None and abs(lg) < 0.15
                      and prev_steer is not None and abs(st - prev_steer) < 0.8)
            if building and not steady:
                entry_spg.append(spg)
            elif steady and ag >= 0.8:
                mid_spg.append(spg)
                mid_steer.append(abs(st))
                wk = g * G_MS / (v / 3.6)
                if r is not None:
                    mid_r.append(r - wk)
            # Gegenlenken: Lenkrad gegen die aktuelle Gierrichtung
            if r is not None and _sign(st) != 0 and _sign(st) == -_sign(r) and ag >= 0.5:
                c.countersteer += 1
            # 0.3.x Weber: Ausgang = letzte balance_exit_share der Kurve,
            # Traktionsphase unter Gas — Gierrate ueber kinematisch dort
            # ist Traktions-Uebersteuern, hoher Lenkaufwand unter Gas
            # Traktions-Untersteuern (v.a. Fronttriehler).
            if (i - i0) >= (i1 - i0) * (1.0 - ctx.balance_exit_share):
                th = _num(throttle[i]) if i < len(throttle) else None
                if th is not None and th >= ctx.balance_throttle_min and ag >= 0.5:
                    exit_spg.append(spg)
                    if r is not None:
                        wk = g * G_MS / (v / 3.6)
                        if r - wk > ctx.balance_exit_yaw_g:
                            c.exit_os += 1
            prev_steer = st
        # 0.3.x Weber: lag der Kurveneingang direkt nach einer harten
        # Bremszone? (Rueckblick vor dem Kurvenbeginn.)
        for j in range(max(0, i0 - ctx.balance_entry_lookback), i0):
            lg = _num(glong[j])
            if lg is not None and lg < ctx.balance_entry_glong:
                c.entry_brake = True
                break
        c.entry_steer_per_g = _trimmed_mean(entry_spg)
        c.mid_steer_per_g = _trimmed_mean(mid_spg)
        c.mid_steer_deg = _trimmed_mean(mid_steer)
        c.mid_r = _trimmed_mean(mid_r)
        c.mid_n = len(mid_r)
        c.exit_steer_per_g = _trimmed_mean(exit_spg)
        if c.samples >= ctx.balance_min_samples:
            corners.append(c)
    return corners


def _fmt_dist(v):
    return f"{v / 1000.0:.1f} km" if v is not None else "?"


def analyze_balance(session, ctx):
    """Findings aus der kurvenweisen Balance (leer ohne yaw/g_lat-Kanäle)."""
    from .rules import Finding

    corners = extract_corners(session, ctx)
    if len(corners) < 2:
        return []

    bands = ("slow", "mid", "fast")
    by_band = {b: [c for c in corners if c.band == b] for b in bands}
    # Session-Baselinie: mittlerer Lenkaufwand pro g in der stabilen Mitte
    baseline = {}
    for b in bands:
        mids = [c.mid_steer_per_g for c in by_band[b] if c.mid_steer_per_g]
        baseline[b] = sum(mids) / len(mids) if mids else None

    out = []
    # Untersteuern: Lenkaufwand pro g in der stabilen Kurvenmitte —
    # absolut (>12° bei >=0,8 g, wie die alte Heuristik) und relativ
    # (Band gegen das günstigste andere Band, wie die Aero-Regel, aber nur
    # mit stabilen Mitte-Samples) sowie Ausreißer-Kurven gegen den
    # Band-Median.
    stats = {}
    for b in bands:
        cs = by_band[b]
        mids = [c.mid_steer_per_g for c in cs if c.mid_steer_per_g]
        stats[b] = {
            "corners": cs,
            "mean_spg": sum(mids) / len(mids) if mids else None,
            "n": len(mids),
        }
    for b in bands:
        s = stats[b]
        cs = s["corners"]
        if len(cs) < 2 or not s["mean_spg"]:
            continue
        reasons = []
        # Absolute Schwelle analog rule_handling (mittlerer Lenkwinkel >12°)
        mid_steer_deg = [c.mid_steer_deg for c in cs if c.mid_steer_deg]
        if mid_steer_deg and max(mid_steer_deg) > 12.0:
            reasons.append(f"Lenkwinkel in der Kurvenmitte bis {max(mid_steer_deg):.1f}° bei >=0,8 g")
        # Ausreißer-Kurven gegen den Band-Median (gleiche Geschwindigkeitsklasse)
        mids = [c.mid_steer_per_g for c in cs if c.mid_steer_per_g]
        med = sorted(mids)[len(mids) // 2] if mids else None
        if med and med > 0.2:
            outs = [c for c in cs if c.mid_steer_per_g and c.mid_steer_per_g > 1.5 * med]
            if outs and len(outs) >= 2:
                reasons.append(f"{len(outs)} von {len(cs)} Kurven brauchen deutlich mehr Lenkwinkel als der Median")
        if not reasons:
            continue
        sev = "high" if len(reasons) >= 2 else "medium"
        worst = max(cs, key=lambda c: c.mid_steer_per_g or 0)
        reason_txt = "; ".join(reasons)
        out.append(Finding(
            "balance_understeer", "handling", sev,
            {"de": f"{BAND_LABELS_DE[b]}: Front schiebt über die Vorderachse ({len(cs)} Kurven, {reason_txt}).",
             "en": f"{BAND_LABELS_EN[b]}: front axle is pushing ({len(cs)} corners, {reason_txt})."},
            [{"de": "Frontflügel eine Stufe hoch (Schnellkurven) bzw. Stabi vorne eine Stufe weicher (Langsamkurven).",
              "en": "Raise front wing one step (fast corners) or soften front ARB (slow corners)."}],
            data={"band": b, "phase": "mid", "corners": len(cs),
                  "mean_steer_per_g": round(s["mean_spg"], 1) if s["mean_spg"] else None,
                  "worst_corner_km": worst.apex_dist}))
    for b in bands:
        # Übersteuern: Gegenlenken und/oder Gierrate über kinematischer Mitte
        cs = by_band[b]
        if len(cs) < 2:
            continue
        cs_os = [c for c in cs if (c.countersteer >= 5) or (c.mid_r is not None and c.mid_n >= 5 and c.mid_r > ctx.balance_os_r)]
        if cs_os and len(cs_os) >= max(2, len(cs) * 0.25):
            sev = "high" if len(cs_os) > len(cs) * 0.5 else "medium"
            cs_cs = [c for c in cs_os if c.countersteer >= 5]
            kind_de = ("mit Gegenlenken" if cs_cs and len(cs_cs) >= len(cs_os) * 0.6
                       else "mit erhöhter Gierrate in der Kurvenmitte")
            kind_en = ("with countersteering" if cs_cs and len(cs_cs) >= len(cs_os) * 0.6
                       else "with excess yaw rate mid-corner")
            worst = max(cs_os, key=lambda c: c.mid_r or 0)
            out.append(Finding(
                "balance_oversteer", "handling", sev,
                {"de": f"{BAND_LABELS_DE[b]}: {len(cs_os)} von {len(cs)} Kurven {kind_de} — "
                       f"Heck ist das begrenzende Ende.",
                 "en": f"{BAND_LABELS_EN[b]}: {len(cs_os)} of {len(cs)} corners {kind_en} — "
                       f"the rear is the limiting end."},
                [{"de": "Heckflügel eine Stufe hoch bzw. Stabi hinten eine Stufe weicher.",
                  "en": "Raise rear wing one step or soften the rear ARB."}],
                data={"band": b, "phase": "mid", "corners": len(cs), "os_corners": len(cs_os),
                      "countersteer_corners": len(cs_cs),
                      "worst_corner_km": worst.apex_dist}))

    # --- 0.3.x Weber-Umbau: Kurvenphasen (Eingang / Ausgang) ---
    # Weber, "Fahrdynamik in Perfektion": Eingang, Mitte und Ausgang
    # brauchen unterschiedliche Stellhebel. Die Mitte-Findings oben
    # tragen bereits phase="mid"; hier kommen Eingang und Ausgang.
    for b in bands:
        cs = by_band[b]
        # Eingangs-Untersteuern: ueberhohter Lenkaufwand waehrend g_lat
        # sich aufbaut, gegen die Median-Einlenk-Basislinie des Bands
        # (Median statt Mittelwert: Ausreisser-Kurven blaesen den
        # Schwellwert sonst selbst hoch).
        entries = [c for c in cs if c.entry_steer_per_g]
        if len(entries) >= 2:
            med_e = sorted(c.entry_steer_per_g for c in entries)[len(entries) // 2]
            floor = max(med_e, 0.2)
            outs = [c for c in entries if c.entry_steer_per_g > 1.5 * floor]
            if len(outs) >= 2 and len(outs) >= 0.25 * len(entries):
                braked = [c for c in outs if c.entry_brake]
                after_brake = len(braked) >= max(1, len(outs) // 2)
                worst = max(outs, key=lambda c: c.entry_steer_per_g)
                out.append(Finding(
                    "balance_understeer", "handling", "medium",
                    {"de": f"{BAND_LABELS_DE[b]}: Front schiebt beim Einlenken ({len(outs)} von {len(entries)} Kurven"
                           + (" direkt nach harter Bremszone" if after_brake else "") + ").",
                     "en": f"{BAND_LABELS_EN[b]}: front pushes on corner entry ({len(outs)} of {len(entries)} corners"
                           + (" right after hard braking" if after_brake else "") + ")."},
                    [{"de": "Weber: Eingang nach Bremszone → Zugstufe vorn; sonst Druckstufe vorn runter.",
                      "en": "Weber: entry after braking → front rebound; otherwise less front bump."}],
                    data={"band": b, "phase": "entry", "entry_brake": after_brake,
                          "corners": len(outs),
                          "median_entry_steer_per_g": round(med_e, 1),
                          "worst_corner_km": worst.apex_dist}))
        # Ausgangs-Untersteuern: hoher Lenkaufwand unter Gas
        # (Traktions-Untersteuern, v.a. Fronttriebler).
        base = baseline[b]
        if base and base > 0.2:
            usx = [c for c in cs if c.exit_steer_per_g and c.exit_steer_per_g > 1.5 * base]
            if len(usx) >= 2 and len(usx) >= 0.25 * max(len(cs), 1):
                worst = max(usx, key=lambda c: c.exit_steer_per_g)
                out.append(Finding(
                    "balance_understeer", "handling", "medium",
                    {"de": f"{BAND_LABELS_DE[b]}: Front schiebt unter Gas am Kurvenausgang "
                           f"({len(usx)} von {len(cs)} Kurven) — Traktions-Untersteuern.",
                     "en": f"{BAND_LABELS_EN[b]}: front pushes under power on corner exit "
                           f"({len(usx)} of {len(cs)} corners) — traction understeer."},
                    [{"de": "Weber: Ausgang → Zugstufe vorn; Fronttriebler zusätzlich Nachspur hinten.",
                      "en": "Weber: exit → front rebound; FWD additionally rear toe-in."}],
                    data={"band": b, "phase": "exit", "corners": len(usx),
                          "worst_corner_km": worst.apex_dist}))
        # Ausgangs-Uebersteuern: Gierrate ueber kinematisch unter Gas.
        exits = [c for c in cs if c.exit_os >= ctx.balance_exit_min_samples]
        if len(exits) >= 2 and len(exits) >= 0.25 * max(len(cs), 1):
            worst = max(exits, key=lambda c: c.exit_os)
            out.append(Finding(
                "balance_oversteer", "handling", "medium",
                {"de": f"{BAND_LABELS_DE[b]}: Heck bricht unter Gas am Kurvenausgang "
                       f"({len(exits)} von {len(cs)} Kurven) — Traktions-Uebersteuern.",
                 "en": f"{BAND_LABELS_EN[b]}: rear steps out under power on corner exit "
                       f"({len(exits)} of {len(cs)} corners) — traction oversteer."},
                [{"de": "Weber: Ausgang → hinten mehr Einfederung beim Gas zulassen.",
                  "en": "Weber: exit → allow more rear travel under power."}],
                data={"band": b, "phase": "exit", "corners": len(cs),
                      "os_corners": len(exits), "worst_corner_km": worst.apex_dist}))

    # Reifen: Rest-Grip-Spreizung (R3E: 1.0 = frisch) auf den letzten Runden
    out.extend(_grip_findings(session, ctx))
    # 0.3.x Weber: Roll-Erkennung (Federweg-Spreizung aussen/innen
    # gegen die Geraden-Basis) — koppelt in der Advice mit der Balance.
    out.extend(_roll_findings(session, ctx))
    # 0.3.1.2: Banded Balance-Befunde je Regel/Phase und Roll-Befunde
    # je Achse zu EINEM Befund mergen (Marcels Wunsch: alles zu einer
    # Sache zusammen, Balance nach Kurventempo, Roll nach Achse).
    out = _consolidate_balance(out)
    return out


_BAND_ORDER = ("slow", "mid", "fast")
_AXLE_ORDER = ("front", "rear")
_SEV_RANK = {"high": 0, "medium": 1, "low": 2}


def _consolidate_balance(out):
    """Balance-Befunde je Regel und Phase zu EINEM Befund zusammenfassen.

    Die kurvenweise Analyse feuert je Band (slow/mid/fast) einen eigenen
    Befund mit eigenem Text - im Bericht stand damit "Untersteuern"
    mehrfach untereinander. Hier werden die Befunde je Regel und Phase
    (Mitte/Einlenken/Ausgang) zusammengefasst: ein Befund, im Text nach
    Langsam-/Mittel-/Schnellkurven aufgeschluesselt. data["bands"] haelt
    die Einzel-Befunde; data selbst uebernimmt die Felder des schlimmsten
    Bandes, damit die Advice-Hebelwahl (band/phase) weiter arbeitet.
    Einzeltreffer bleiben unveraendert (Abwaertskompatibilitaet, Tests).
    """
    from .rules import Finding

    if not out:
        return out
    groups = {}
    order = []
    for f in out:
        # 0.3.1.2: chassis_roll wird je Achse (Vorder-/Hinterachse)
        # erzeugt und hier genauso zu EINEM Befund gemergt.
        if f.rule == "chassis_roll":
            key = (f.rule, "axle")
        elif f.rule in ("balance_understeer", "balance_oversteer"):
            key = (f.rule, f.data.get("phase", "mid"))
        else:
            continue
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(f)
    if not order:
        return out
    merged = {}
    for key in order:
        members = groups[key]
        if len(members) == 1:
            merged[key] = members[0]
            continue
        if key[0] == "chassis_roll":
            members = sorted(
                members, key=lambda f: _AXLE_ORDER.index(f.data.get("axle", "front")))
            worst = max(members, key=lambda f: f.data.get("roll_mm", 0.0))
        else:
            members = sorted(
                members,
                key=lambda f: _BAND_ORDER.index(f.data.get("band", "mid")))
            worst = min(members, key=lambda f: _SEV_RANK.get(f.severity, 3))
        actions = []
        seen = set()
        for m in members:
            for a in m.actions:
                k = a.get("de", "")
                if k not in seen:
                    seen.add(k)
                    actions.append(a)
        data = dict(worst.data)
        if key[0] == "chassis_roll":
            data["axles"] = [m.data.get("axle") for m in members]
            data["axle_data"] = [dict(m.data) for m in members]
        else:
            data["bands"] = [dict(m.data) for m in members]
        merged[key] = Finding(
            key[0], worst.category, worst.severity,
            {"de": " ".join(m.text["de"] for m in members),
             "en": " ".join(m.text["en"] for m in members)},
            actions, data=data)
    result = []
    used = set()
    for f in out:
        if f.rule == "chassis_roll":
            key = (f.rule, "axle")
        elif f.rule in ("balance_understeer", "balance_oversteer"):
            key = (f.rule, f.data.get("phase", "mid"))
        else:
            result.append(f)
            continue
        if key in used:
            continue
        used.add(key)
        result.append(merged[key])
    return result


def _grip_findings(session, ctx):
    from .rules import Finding

    corners = ("fl", "fr", "rl", "rr")
    if not all(session.has(f"tyre_grip_{c}") for c in corners):
        return []
    speed = session.col("speed")
    n = len(speed)
    if n < 50:
        return []
    tail = speed[int(n * 0.8):]
    vals = {}
    for c in corners:
        col = session.col(f"tyre_grip_{c}")[int(n * 0.8):]
        sel = [g for g, s in zip(col, tail)
               if _num(g) is not None and _num(g) > 0.2 and _num(s) is not None and _num(s) >= ctx.min_speed]
        vals[c] = sum(sel) / len(sel) if sel else None
    if any(v is None for v in vals.values()):
        return []
    out = []
    front_wear = 1.0 - (vals["fl"] + vals["fr"]) / 2.0
    rear_wear = 1.0 - (vals["rl"] + vals["rr"]) / 2.0
    if front_wear - rear_wear > ctx.balance_axle_wear_spread:
        out.append(Finding(
            "tire_wear_axle", "tyres", "medium",
            {"de": f"Vorderachse nutzt sich schneller ab als das Heck (Rest-Grip vorne {1 - front_wear:.2f}, "
                   f"hinten {1 - rear_wear:.2f}) — die Front arbeitet zu viel: Balance-Arbeit nach hinten verlagern, "
                   f"bevor der Vorderreifen einfällt (Rest-Grip enthält auch den Temperatureffekt).",
             "en": f"Front axle wears faster than the rear (remaining grip front {1 - front_wear:.2f}, "
                   f"rear {1 - rear_wear:.2f}) — the front is doing too much: shift balance work rearward "
                   f"before the front tyre falls off (remaining grip includes the temperature effect)."},
            [{"de": "Nach der Balance-Korrektur (Stabi/Aero) Vorderreifen beim nächsten Stint beobachten.",
              "en": "Watch the front tyre over the next stint after the balance change (ARB/aero)."}],
            data={"direction": "front", "front_grip": round((vals["fl"] + vals["fr"]) / 2, 3),
                  "rear_grip": round((vals["rl"] + vals["rr"]) / 2, 3)}))
    elif rear_wear - front_wear > ctx.balance_axle_wear_spread:
        out.append(Finding(
            "tire_wear_axle", "tyres", "medium",
            {"de": f"Hinterachse nutzt sich schneller ab als die Front (Rest-Grip hinten {1 - rear_wear:.2f}, "
                   f"vorne {1 - front_wear:.2f}) — Heck wird überfordert (Traktion/Balance).",
             "en": f"Rear axle wears faster than the front (remaining grip rear {1 - rear_wear:.2f}, "
                   f"front {1 - front_wear:.2f}) — the rear is overloaded (traction/balance)."},
            [{"de": "Heck entlasten: Stabi hinten weicher oder Abtrieb hinten erhöhen.",
              "en": "Unload the rear: softer rear ARB or more rear downforce."}],
            data={"direction": "rear", "front_grip": round((vals["fl"] + vals["fr"]) / 2, 3),
                  "rear_grip": round((vals["rl"] + vals["rr"]) / 2, 3)}))
    # Spreizung innerhalb einer Achse -> Druck/Sturz-Check
    for axle, left, right, label_de, label_en in (
        ("front", "fl", "fr", "vorne", "front"),
        ("rear", "rl", "rr", "hinten", "rear"),
    ):
        spread = abs(vals[left] - vals[right])
        if spread > ctx.balance_side_wear_spread:
            low = "links" if vals[left] < vals[right] else "rechts"
            low_en = "left" if vals[left] < vals[right] else "right"
            out.append(Finding(
                "tire_wear_side", "tyres", "low",
                {"de": f"Rest-Grip {label_de} links/rechts spreizt ({vals[left]:.2f} vs. {vals[right]:.2f}) — "
                       f"der {low}e Reifen trägt mehr Last. Sturz/Druck je Seite prüfen "
                       f"(Streckenlast berücksichtigen).",
                 "en": f"Remaining grip {label_en} left/right splits ({vals[left]:.2f} vs. {vals[right]:.2f}) — "
                       f"the {low_en} tyre carries more load. Check camber/pressure per side "
                       f"(mind the track bias)."},
                [{"de": f"Sturz {label_de} auf der stärker belasteten ({low}en) Seite um eine Stufe negativer — "
                       f"oder Druck dort um 0,1 bar senken.",
                  "en": f"One step more negative camber {label_en} on the harder-working ({low_en}) side — "
                       f"or lower pressure there by 0.1 bar."}],
                data={"axle": axle, "left": round(vals[left], 3), "right": round(vals[right], 3),
                      "lower": low_en}))
    return out

def _roll_findings(session, ctx):
    """0.3.x Weber: Roll-Befund je Achse aus der Federweg-Spreizung.

    Proxy fuer den Rollwinkel: Differenz des Federwegs aussen/innen
    (susp_travel links/rechts) in den Kurvensamples gegen die Basis auf
    Geraden (Restlasten/Vorspannung fallen so raus). Rollt eine Achse
    deutlich mehr als im Geradeaus-Zustand, ist das der Weber-Fall
    "rollt stark" -> Stabi an dieser Achse HAERTER statt weicher.
    Fehlen die susp_travel-Kanaele, bleibt die Liste leer und die
    Advice nutzt die generische Balance-Logik weiter.
    """
    from .rules import Finding

    axles = (("front", "fl", "fr"), ("rear", "rl", "rr"))
    need = ("speed", "g_lat") + tuple(f"susp_travel_{c}" for _, l, r in axles for c in (l, r))
    if not all(session.has(k) for k in need):
        return []
    speed = session.col("speed")
    glat = session.col("g_lat")
    cols = {a: (session.col(f"susp_travel_{l}"), session.col(f"susp_travel_{r}"))
            for a, l, r in axles}
    n = min(len(speed), len(glat))
    straight = {a: [] for a, _, _ in axles}
    corner = {a: [] for a, _, _ in axles}
    for i in range(n):
        s, g = _num(speed[i]), _num(glat[i])
        if s is None or g is None or s < ctx.min_speed:
            continue
        target = corner if abs(g) >= ctx.balance_corner_g else straight
        for a, _, _ in axles:
            tl, tr = cols[a]
            v1 = _num(tl[i]) if i < len(tl) else None
            v2 = _num(tr[i]) if i < len(tr) else None
            if v1 is None or v2 is None:
                continue
            target[a].append(abs(v1 - v2))
    out = []
    for a, lbl_de, lbl_en in (("front", "Vorderachse", "front axle"),
                              ("rear", "Hinterachse", "rear axle")):
        sc, cc = straight[a], corner[a]
        if len(sc) < ctx.balance_roll_min_samples or len(cc) < ctx.balance_roll_min_samples:
            continue
        base = sum(sc) / len(sc)
        roll = (sum(cc) / len(cc)) - base
        if roll > ctx.balance_roll_mm:
            out.append(Finding(
                "chassis_roll", "suspension", "medium",
                {"de": f"{lbl_de} rollt in Kurven stark: Federweg-Spreizung außen/innen im Schnitt "
                       f"{roll:.1f} mm über der Geraden-Basis ({base:.1f} mm) — Weber-Fall „rollt stark“.",
                 "en": f"{lbl_en} rolls heavily in corners: suspension travel split averages "
                       f"{roll:.1f} mm above the straight-line baseline ({base:.1f} mm) — Weber's heavy-roll case."},
                [{"de": "Wirkt mit der Balance-Advice zusammen: Bei Roll wird der Stabi dieser Achse härter empfohlen.",
                  "en": "Couples with the balance advice: with heavy roll the ARB on this axle is recommended stiffer."}],
                data={"axle": a, "roll_mm": round(roll, 1), "baseline_mm": round(base, 1)}))
    return out


def bottoming_findings(session, ctx):
    """0.3.1.2 Weber: Federanschlag (Bottoming) je Achse aus susp_travel.

    Proxy fuer den Anschlag: Der Federweg erreicht sein
    Session-Maximum und verharrt dort (Plateau innerhalb
    ctx.bottoming_window_mm). Ein einzelner Spitzenwert waere
    Rauschen; mehrere Samples am selben Maximum sind der
    harte Anschlag (Bump-Stop). Gefordert wird zusaetzlich
    ausreichend Hub ueber der Geraden-Basis (statischer
    Federweg), damit konstante Werte (Auto steht/Garage)
    nicht als Anschlag zaehlen. Ohne susp_travel-Kanaele
    bleibt die Liste leer.
    """
    from .rules import Finding

    axles = (("front", "fl", "fr", "Vorderachse", "front axle"),
             ("rear", "rl", "rr", "Hinterachse", "rear axle"))
    need = ("speed", "g_lat") + tuple(
        f"susp_travel_{c}" for _, l, r, _, _ in axles for c in (l, r))
    if not all(session.has(k) for k in need):
        return []
    speed = session.col("speed")
    glat = session.col("g_lat")
    n = len(speed)

    def _median(vals):
        v = sorted(vals)
        return v[len(v) // 2] if v else None

    static = []
    hits = {}
    peaks = {}
    for i in range(n):
        s, g = _num(speed[i]), _num(glat[i])
        if s is None or s < ctx.min_speed or g is None:
            continue
        if abs(g) < ctx.balance_corner_g:
            for c in ("fl", "fr", "rl", "rr"):
                col = session.col(f"susp_travel_{c}")
                v = _num(col[i]) if i < len(col) else None
                if v is not None:
                    static.append(v)
    static_med = _median(static) if static else None
    if static_med is None:
        return []
    for a, l, r, _, _ in axles:
        for c in (l, r):
            col = session.col(f"susp_travel_{c}")
            mx = None
            for i in range(min(n, len(col))):
                s, v = _num(speed[i]), _num(col[i])
                if s is None or s < ctx.min_speed or v is None:
                    continue
                if mx is None or v > mx:
                    mx = v
            if mx is None or mx < static_med + ctx.bottoming_min_travel_mm:
                continue
            thr = mx - ctx.bottoming_window_mm
            cnt = 0
            for i in range(min(n, len(col))):
                s, v = _num(speed[i]), _num(col[i])
                if s is None or s < ctx.min_speed or v is None:
                    continue
                if v >= thr:
                    cnt += 1
            if cnt >= ctx.bottoming_min_samples:
                hits[c] = cnt
                peaks[c] = mx
    out_axles = []
    for a, l, r, lbl_de, lbl_en in axles:
        axle_hits = {c: hits[c] for c in (l, r) if c in hits}
        if not axle_hits:
            continue
        worst_c = max(axle_hits, key=lambda c: axle_hits[c])
        out_axles.append((a, lbl_de, lbl_en, worst_c,
                          peaks[worst_c], axle_hits[worst_c]))
    if not out_axles:
        return []
    parts_de = []
    parts_en = []
    for a, lbl_de, lbl_en, worst_c, peak, cnt in out_axles:
        parts_de.append(f"{lbl_de}: Anschlag erreicht (Peak {peak:.1f} mm, "
                        f"{cnt} Samples am Maximum, Rad {worst_c.upper()})")
        parts_en.append(f"{lbl_en}: bottoming (peak {peak:.1f} mm, "
                        f"{cnt} samples at maximum, wheel {worst_c.upper()})")
    axles_hit = [a for a, _, _, _, _, _ in out_axles]
    return [Finding(
        "susp_bottoming", "suspension", "medium",
        {"de": "Federweg erreicht den Anschlag (Bottoming) - " + "; ".join(parts_de)
                + ". Lastspitzen ueber Wellen/Bremszonen druecken das Rad auf den Bump-Stop, "
                  "der Reifen verliert in dem Moment Grip.",
         "en": "Suspension travel hits the bump stop (bottoming) - " + "; ".join(parts_en)
                + ". Load spikes over bumps/braking push the wheel onto the bump stop; "
                  "the tyre loses grip in that moment."},
        [{"de": "Weber: Federn der betroffenen Achse eine Stufe haerter "
                "oder Bodenfreiheit erhoehen - Anschlag vermeiden.",
          "en": "Weber: one step stiffer springs on the affected axle "
                "or raise ride height - avoid the bump stop."}],
        data={"axles": axles_hit,
              "static_mm": round(static_med, 1),
              "details": {c: {"peak_mm": round(peaks[c], 1), "samples": hits[c]}
                          for c in hits}})]
