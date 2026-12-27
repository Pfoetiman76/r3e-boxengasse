"""0.8.0: Eigenes Logformat des Setup-Coach (.coachlog) — lesbar und
schreibbar ohne externe Software (MoTeC i2 wird nicht mehr gebraucht).

Aufbau (Text, UTF-8):

    [coachlog]
    version=1
    track=Sachsenring
    layout=Sachsenring
    vehicle=Audi R8 LMS
    recorded_at=2026-11-22T09:00:00
    columns=time|lap_time|speed|throttle|...
    units=s|s|km/h|...
    [data]
    time,lap_time,speed,throttle,...
    0.020,95.0,142.8,0.42,...

Die Spaltennamen in 'columns' sind die intern normalisierten Kanalnamen
(time, speed, throttle, brake, steer, g_lat, g_long, tyre_temp_fl, ...),
die telemetry.Session direkt über das bestehende Kanal-Mapping einliest.

0.3.1.1: read_log erkennt ZUSAETZLICH die Boxengasse-Live-CSV
(r3e_live_recorder_samples_*.csv) und mappt sie auf dieselben
normalisierten Kanalnamen — Viewer & 3D-Replay, g-g-Diagramm und
Reifentemperatur-Stint funktionieren damit ohne Anpassung.
"""

import csv as _csv
import io
import os
from datetime import datetime

MAGIC = "[coachlog]"
FORMAT_VERSION = 1


def _clean(value):
    return str(value if value is not None else "").replace("\n", " ").replace("\r", " ").strip()


def _float_text(v):
    if v is None:
        return ""
    return f"{v:.4f}"


def write_log(path, meta, columns, units, rows):
    """Schreibt eine .coachlog-Datei.

    meta: dict (u. a. track, layout, vehicle, recorded_at)
    columns: Liste normalisierter Kanalnamen
    units:   Liste gleicher Länge (Anzeige-Einheiten)
    rows:     Liste von Zeilen; jede Zeile eine Liste mit Zahlen/None
    """
    assert len(columns) == len(units), "columns/units muessen gleich lang sein"
    lines = [MAGIC]
    m = dict(meta or {})
    m.setdefault("version", FORMAT_VERSION)
    if not m.get("recorded_at"):
        m["recorded_at"] = datetime.now().isoformat(timespec="seconds")
    for key, value in m.items():
        if value is None:
            continue
        lines.append(f"{key}={_clean(value)}")
    lines.append("columns=" + "|".join(_clean(c) for c in columns))
    lines.append("units=" + "|".join(_clean(u) for u in units))
    lines.append("[data]")
    lines.append(",".join(_clean(c) for c in columns))
    for row in rows:
        lines.append(",".join(_float_text(row[i]) for i in range(len(columns))))
    path = os.fspath(path)
    directory = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(directory, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, path)
    return path


def _is_number(text):
    try:
        float(text)
        return True
    except (TypeError, ValueError):
        return False


# 0.3.1.1: Boxengasse-Live-CSV -> normalisierte Coachlog-Kanalnamen.
# 'time' wird aus dem ISO-timestamp als relative Sekunden abgeleitet,
# 'lap_time' aus current_lap_time (Rundenzeit am Rundenende).
_CSV_MAP = (
    ("timestamp", "time"),
    ("current_lap_time", "lap_time"),
    ("speed_kmh", "speed"),
    ("throttle", "throttle"),
    ("brake", "brake"),
    ("steering", "steer"),
    ("g_force_lat", "g_force_lat" === "x" ? "" : "g_lat"),
    ("g_force_long", "g_long"),
    ("lap_dist_m", "lap_distance"),
    ("lap_number", "lap_no"),
    ("pos_x", "pos_x"),
    ("pos_y", "pos_y"),
    ("pos_z", "pos_z"),
    ("heading_deg", "yaw"),
    ("fuel_l", "fuel_left"),
)
for _c in ("fl", "fr", "rl", "rr"):
    _CSV_MAP += (
        (f"tire_{_c}_temp_c_c", f"tyre_temp_{_c}"),
        (f"tire_{_c}_pressure_kpa", f"tyre_press_{_c}"),
        (f"tire_{_c}_grip_fract", f"tyre_grip_{_c}"),
        (f"tire_{_c}_wear_pct", f"tyre_wear_{_c}"),
        (f"susp_travel_{_c}", f"susp_travel_{_c}"),
    )


def _ts_seconds(text):
    """ISO-Zeitstempel oder Epoch-Float -> Sekunden (float) oder None."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text).timestamp()
    except ValueError:
        return None


def _read_boxengasse_csv(raw, path):
    """Liest eine Boxengasse-Live-CSV als (meta, columns, units, rows)."""
    reader = _csv.reader(io.StringIO(raw))
    try:
        header = next(reader)
    except StopIteration:
        raise ValueError(f"Leere CSV: {path}")
    header = [c.strip() for c in header]
    idx = {name: i for i, name in enumerate(header)}
    pairs = [(src, norm) for src, norm in _CSV_MAP if src in idx]
    if not any(norm == "lap_distance" for _, norm in pairs):
        raise ValueError(f"Keine Boxengasse-Recorder-CSV (lap_dist_m fehlt): {path}")
    columns = [norm for _, norm in pairs]
    units = ["s" if norm == "time" else "" for norm in columns]
    rows = []
    times = []
    for cells in reader:
        if not cells or not any(c.strip() for c in cells):
            continue
        vals = []
        for src, norm in pairs:
            i = idx[src]
            txt = cells[i].strip() if i < len(cells) else ""
            if not txt:
                vals.append(None)
                continue
            if norm == "time":
                t = _ts_seconds(txt)
                times.append(t)
                vals.append(t)
            elif _is_number(txt):
                vals.append(float(txt))
            else:
                vals.append(None)
        rows.append(vals)
    # time: relative Sekunden ab erstem gueltigen Zeitstempel
    t0 = next((t for t in times if t is not None), None)
    if t0 is not None:
        for row in rows:
            for j, (_, norm) in enumerate(pairs):
                if norm == "time":
                    v = row[j]
                    row[j] = (v - t0) if v is not None else None
    meta = {"format": "boxengasse_csv", "version": FORMAT_VERSION}
    # Kopfdaten aus der ersten Datenzeile (Textspalten sind dort noch roh)
    first_cells = None
    reread = _csv.reader(io.StringIO(raw))
    next(reread, None)
    for cells in reread:
        if any(c.strip() for c in cells):
            first_cells = cells
            break
    if first_cells is not None:
        def _txt(name):
            i = idx.get(name, -1)
            return first_cells[i].strip() if 0 <= i < len(first_cells) else ""
        meta["track"] = _txt("track") or "unbekannt"
        meta["layout"] = meta["track"]
        meta["vehicle"] = _txt("vehicle_model") or _txt("vehicle_name") or _txt("vehicle_class")
        meta["recorded_at"] = _txt("timestamp")
    return meta, columns, units, rows


def read_log(path):
    """Liest eine .coachlog-Datei: (meta, columns, units, rows).

    meta enthält die Kopfdaten als Strings; jede Datenzeile wird als
    Float-Liste gelesen (leere Zelle -> None).
    """
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        raw = fh.read()
    first = next((ln.strip() for ln in raw.splitlines() if ln.strip()), "")
    if not first.startswith(MAGIC) and "game_version" in first and "lap_dist_m" in first:
        return _read_boxengasse_csv(raw, path)
    meta = {}
    columns = []
    units = []
    rows = []
    section = None
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        if line == MAGIC:
            section = "meta"
            continue
        if line == "[data]":
            section = "data"
            continue
        if section == "meta" and "=" in line:
            key, _, value = line.partition("=")
            meta[key.strip().lower()] = value
        elif section == "data":
            cells = [c.strip() for c in line.split(",")]
            if cells and cells[0] and _is_number(cells[0]):
                rows.append([float(c) if c else None for c in cells])
    if "|" in meta.get("columns", ""):
        columns = meta["columns"].split("|")
    if "|" in meta.get("units", ""):
        units = meta["units"].split("|")
    if not columns:
        raise ValueError(f"Keine Spaltendefinition in {path}")
    if not units or len(units) != len(columns):
        units = [""] * len(columns)
    return meta, columns, units, rows


def session_from_log(path):
    """Liest eine Logdatei und liefert direkt eine telemetry.Session.

    Die Spaltennamen der Coach-Logs sind bereits normalisiert; das
    bestehende Kanal-Mapping (channels.resolve) ordnet sie zuverlässig zu.
    """
    from .telemetry import Session

    meta, columns, units, rows = read_log(path)
    s = Session(columns, units, rows, source=os.fspath(path))
    # 1.7.0: Meta (u. a. Fahrzeug) der Session mitgeben — die Regeln
    # koennen darauf Auto-spezifische Zielfenster/Drive-Typ nutzen.
    s.meta = meta
    return s
