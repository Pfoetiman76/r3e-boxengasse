"""Tests für die CSV-Viewer-Bridge (0.3.1.1): Boxengasse-Live-CSV im Viewer & 3D-Replay."""
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import r3e_core.logdata as logdata
from r3e_core.logdata import read_log, session_from_log
from r3e_core.viewer import load_viewer


HDR = [
    "timestamp", "game_version", "track", "vehicle_model", "lap_number",
    "lap_dist_m", "current_lap_time", "speed_kmh", "pos_x", "pos_y", "pos_z",
    "steering", "throttle", "brake", "g_force_lat", "g_force_long",
    "tire_fl_temp_c_c", "tire_fr_temp_c_c", "tire_rl_temp_c_c", "tire_rr_temp_c_c",
]


def _csv_text():
    """2 Runden à 40 Samples, je 3200 m Strecke.

    Runde 2 fährt mit 0,8 s Sample-Abstand und ist damit eindeutig
    schneller (31,2 s vs. 39 s) — bei identischen Zeiten wäre min()
    nicht deterministisch.
    """
    lines = [",".join(HDR)]
    base = datetime(2026, 12, 26, 19, 0, 0)
    t = 0.0
    for lap, dt in ((1, 1.0), (2, 0.8)):
        for i in range(40):
            ts = (base + timedelta(seconds=t)).isoformat()
            t += dt
            lines.append(
                f"{ts},306,Testtrack,Testcar,{lap},{i * 80.0:.3f},{i:.3f},"
                f"120.0,{10.0 + i:.2f},5.0,20.0,0.1,0.9,0.0,0.5,-0.2,"
                f"80.0,79.0,60.0,59.0")
    return "\n".join(lines) + "\n"


def _write_csv(tmp_path):
    p = tmp_path / "r3e_live_recorder_samples_test.csv"
    p.write_text(_csv_text(), encoding="utf-8")
    return p


def test_read_csv_maps_channels(tmp_path):
    meta, columns, units, rows = read_log(_write_csv(tmp_path))
    assert meta["format"] == "boxengasse_csv"
    assert meta["track"] == "Testtrack"
    assert meta["vehicle"] == "Testcar"
    for name in ("time", "lap_time", "speed", "pos_x", "pos_z",
                 "lap_distance", "lap_no", "g_lat", "tyre_temp_fl"):
        assert name in columns, name
    assert "susp_travel_fl" not in columns  # fehlt im synthetischen Header
    assert len(rows) == 80
    assert abs(rows[0][columns.index("time")]) < 1e-9  # relativ ab t0
    assert abs(rows[-1][columns.index("time")] - 71.2) < 1e-6
   

def test_viewer_loads_csv(tmp_path):
    vd = load_viewer(_write_csv(tmp_path))
    assert vd.meta["format"] == "boxengasse_csv"
    laps = [l for l in vd.laps if l.valid]
    assert len(laps) == 2
    fastest = min(laps, key=lambda l: l.lap_time)
    assert fastest.lap_no == 2
    assert abs(fastest.lap_time - 31.2) < 1.0
    assert fastest.end - fastest.start == 40
    assert abs(vd.x[fastest.start] - 10.0) < 1e-6
    assert abs(vd.x[fastest.end - 1] - 49.0) < 1e-6
    assert vd.fastest is fastest
    

def test_session_from_csv(tmp_path):
    sess = session_from_log(_write_csv(tmp_path))
    assert len(sess) == 80
    assert abs(sess.columns["g_lat"][10] - 0.5) < 1e-9
    assert abs(sess.columns["tyre_temp_fl"][10] - 80.0) < 1e-9
    

def test_coachlog_roundtrip_still_works(tmp_path):
    """Regression: normale .coachlog-Logs werden weiterhin genauso gelesen."""
    meta, columns, units, rows = read_log(_write_csv(tmp_path))
    p = tmp_path / "roundtrip.coachlog"
    logdata.write_log(p, meta, columns, units, rows)
    assert p.read_text(encoding="utf-8").startswith("[coachlog]")
    meta2, columns2, units2, rows2 = read_log(p)
    assert columns2 == columns
    assert len(rows2) == len(rows)
    assert all(abs(a - b) < 1e-9 for a, b in zip(rows[0], rows2[0]))
    assert meta2["track"] == meta["track"]
    assert meta2["vehicle"] == meta["vehicle"]
