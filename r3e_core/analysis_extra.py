"""0.3.1: Zusaetzliche Datenanalyse nach Trzesniowski/Eder
(Handbuch Rennwagentechnik Band 5: Datenanalyse, Abstimmung und Entwicklung).

Zwei Methoden aus dem Datenanalyse-Kapitel, die die 44-Spalten-Coachlogs
direkt hergeben:

gg_diagram / gg_points / gg_stats:
    g-g-Diagramm (Beschleunigungs-Punktwolke quer/laengs). Zeigt, wie
    viel des theoretisch verfuegbaren Grip-Bereichs tatsaechlich genutzt
    wird: eine duenn besetzte Punktewolke mit Lueckengaerten am Rand
    (z. B. wenig Verzoegerung bei vollem Querg) bedeutet ungenutztes
    Potenzial, eine kompakte Volllast-Kurve bedeutet sauberes Fahren
    an der Grenze.

wheel_temp_stint:
    Reifentemperatur je Rad ueber den Stint-Verlauf (gebucketet), statt
    nur dem Achs-Durchschnitt der letzten Runden. Zeigt Kaltlauf-
    verhalten, Ueberhitzung einzelner Raeder (z. B. belastete
    Innenseite) und den Effekt von Druckaenderungen zwischen Runden.

Qt-frei, reine Python-Standardbibliothek — dieselben Regeln wie
rules/advice (R3E-Datenkonzept).
"""

from __future__ import annotations

CORNERS = ("fl", "fr", "rl", "rr")
WHEEL_LABELS = {"fl": "FL", "fr": "FR", "rl": "RL", "rr": "RR"}
MAX_POINTS = 3000     # g-g-Punktwolke: Obergrenze (Decimation per Stride)
BUCKETS = 200         # Stint-Verlauf: Zeitauflösung der Kurve
MIN_SPEED = 5.0       # km/h: Standstill- und Rollsamples ausblenden
CORNER_LAT_G = 0.3     # |g_lat| ab hier zaehlt ein Sample als "Kurve"


def _num(v):
    if isinstance(v, bool):
        return None
    return v if isinstance(v, (int, float)) else None


def gg_points(session, max_points=MAX_POINTS, min_speed=MIN_SPEED):
    """g-g-Punktwolke [(g_lat, g_long), ...], dezimiert auf max_points.

    R3E-Konvention: g_lat quer (Vorzeichen egal, Diagramm symmetrisch),
    g_long laengs, Bremsen negativ (vgl. rule_brakes: g_long < -0.9).
    Samples unter min_speed km/h (Standstill, Box) bleiben aus.
    """
    if not (session.has("g_lat") and session.has("g_long")):
        return []
    glat = session.col("g_lat")
    glong = session.col("g_long")
    speed = session.col("speed") if session.has("speed") else None
    n = min(len(glat), len(glong))
    pts = []
    for i in range(n):
        la, lo = _num(glat[i]), _num(glong[i])
        if la is None or lo is None:
            continue
        if min_speed > 0.0 and speed is not None and i < len(speed):
            s = _num(speed[i])
            if s is not None and s < min_speed:
                continue
        pts.append((round(la, 3), round(lo, 3)))
    if len(pts) <= max_points or max_points <= 0:
        return pts
    # Stride-Decimation: gleichmaessig ueber die Session verteilt
    stride = len(pts) / float(max_points)
    out = []
    k = 0.0
    while int(k) < len(pts):
        out.append(pts[int(k)])
        k += stride
        if len(out) >= max_points:
            break
    return out


def gg_stats(points):
    """Kennwerte der g-g-Wolke oder None ohne Punkte.

    max_lat_g     : groesster absoluter Querg-Wert
    max_brake_g   : groesste Bremsverzoegerung (positiv angegeben)
    max_accel_g   : groesste Laengsbeschleunigung
    max_radius_g  : groesster Radius sqrt(lat^2 + long^2)
    ref_radius_g  : robuster Referenzradius (99. Perzentil, s. u.)
    near_limit_pct: Anteil der Punkte mit Radius >= 90 % des REFERENZ-
                    Radius (hoch = viel Fahrt am Limit, nicht nur ein Peak)
    corner_pct          : Anteil der Punkte mit |g_lat| >= CORNER_LAT_G
    near_limit_corner_pct: wie near_limit_pct, aber nur ueber die Kurven-
                    Samples — lange Geraden (Vollgas/Rollen) druecken die
                    Kennzahl nicht mehr kuenstlich herunter (0.3.3.2:
                    Hockenheim/Nordschleife loesten den Uebergrip-Hinweis
                    sonst trotz ordentlicher Kurvenfahrt aus)

    0.3.3.1: Der Referenzwert ist das 99. Perzentil aller Radien statt
    des absoluten Maximums. Auf gebankten Passagen (Nordschleife:
    Karussell) misst der Beschleunigungssensor die Schwerkraft mit -
    ein paar Sekunden Steilkurve pro Runde erzeugen dann Schein-Spitzen
    von 2.5-3 g, gegen die keine flache Kurve "90 % am Limit" erreichen
    kann (Folge: near_limit_pct = 0 trotz ordentlicher Fahrt). Das
    Perzentil ignoriert diesen kleinen Ausreisser-Anteil; auf flachen
    Strecken (ohne Bank-Artefakte) liegt es praktisch am Maximum und
    die Kennzahl aendert sich nicht.
    """
    if not points:
        return None
    max_lat = 0.0
    max_brake = 0.0
    max_accel = 0.0
    max_r = 0.0
    radii = []
    for la, lo in points:
        a, o = abs(la), lo
        if a > max_lat:
            max_lat = a
        if -o > max_brake:
            max_brake = -o
        if o > max_accel:
            max_accel = o
        r = (la * la + lo * lo) ** 0.5
        radii.append(r)
        if r > max_r:
            max_r = r
    if max_r <= 0.0:
        return None
    ref = max_r
    if len(radii) >= 100:
        srt = sorted(radii)
        ref = srt[int(0.99 * (len(srt) - 1))]
        if ref <= 0.0:
            ref = max_r
    thresh = 0.9 * ref
    near = sum(1 for r in radii if r >= thresh)
    corner_idx = [i for i, (la, lo) in enumerate(points) if abs(la) >= CORNER_LAT_G]
    near_corner = sum(1 for i in corner_idx if radii[i] >= thresh)
    return {
        "max_lat_g": round(max_lat, 3),
        "max_brake_g": round(max_brake, 3),
        "max_accel_g": round(max_accel, 3),
        "max_radius_g": round(max_r, 3),
        "ref_radius_g": round(ref, 3),
        "near_limit_pct": round(100.0 * near / len(radii), 1),
        "corner_pct": round(100.0 * len(corner_idx) / len(radii), 1),
        "near_limit_corner_pct": (round(100.0 * near_corner / len(corner_idx), 1)
                                  if corner_idx else 0.0),
    }


def wheel_temp_stint(session, buckets=BUCKETS):
    """Reifentemperatur je Rad ueber die Session, gebucketet auf N Punkte.

    Liefert {"series": {"fl": [t0, t1, ...], ...}, "t_pct": True} mit
    None fuer leere Buckets, oder None ohne Temperaturkanaele. Die
    Kurven sind ueber den Sample-Index (Zeit) geordnet — Stint-Verlauf
    von links (Start, kalt) nach rechts (Ende).
    """
    cols = {}
    for c in CORNERS:
        if session.has(f"tyre_temp_{c}"):
            cols[c] = session.col(f"tyre_temp_{c}")
    if not cols:
        return None
    n = min(len(v) for v in cols.values())
    if n <= 0 or buckets <= 0:
        return None
    if buckets > n:
        buckets = n
    out = {c: [] for c in cols}
    for b in range(buckets):
        i0 = b * n // buckets
        i1 = max(i0 + 1, (b + 1) * n // buckets)
        for c, col in cols.items():
            vals = [v for v in col[i0:i1] if _num(v) is not None]
            out[c].append(round(sum(vals) / len(vals), 1) if vals else None)
    return {"series": out, "buckets": buckets}


def gg_summary_de(stats):
    """Eine Zeile Text fuer die GUI (deutsch)."""
    if not stats:
        return "Keine g-/g-Daten in diesem Log."
    return (f"Max. Querg {stats['max_lat_g']:.2f} g · "
            f"max. Bremsen {stats['max_brake_g']:.2f} g · "
            f"max. Anfahren {stats['max_accel_g']:.2f} g · "
            f"{stats['near_limit_corner_pct']:.0f} % der Kurvenzeit >= 90 % des Grip-Radius")


def wheel_temp_summary_de(data):
    """MinMax-Zeile je Rad fuer die GUI (deutsch)."""
    if not data or not data.get("series"):
        return "Keine Reifentemperatur-Kanaele in diesem Log."
    parts = []
    for c in CORNERS:
        series = data["series"].get(c)
        if not series:
            continue
        vals = [v for v in series if v is not None]
        if not vals:
            continue
        parts.append(f"{WHEEL_LABELS[c]} {min(vals):.0f}–{max(vals):.0f} °C")
    return " · ".join(parts) or "Keine Reifentemperatur-Kanaele in diesem Log."
