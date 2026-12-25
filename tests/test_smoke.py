"""Smoketests der R3E Suite: alle Kernmodule importierbar, Strategie- und
Handoff-Pipeline funktional. Qt-frei (GUI separat per py_compile)."""

import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_import_r3e_core():
    import r3e_core.r3e_shared  # noqa: F401
    import r3e_core.recorder  # noqa: F401
    import r3e_core.strategy  # noqa: F401
    import r3e_core.balance  # noqa: F401
    import r3e_core.rules  # noqa: F401
    import r3e_core.advice  # noqa: F401
    import r3e_core.logdata  # noqa: F401
    import r3e_core.profile  # noqa: F401
    import r3e_core.viewer  # noqa: F401
    import r3e_core.replay3d  # noqa: F401
    import r3e_core.voice  # noqa: F401
    import r3e_core.pitmenu  # noqa: F401
    import r3e_core.report  # noqa: F401
    import r3e_core.store  # noqa: F401


def test_import_pitboss_core():
    import pitboss_core.coach_strategy  # noqa: F401
    import pitboss_core.raceroom_sm  # noqa: F401
    import pitboss_core.blindspot  # noqa: F401
    try:
        import pitboss_core.tts  # noqa: F401
    except Exception:
        pass  # Windows-Backends optional


def test_strategy_compute():
    from r3e_core.strategy import StrategyInput, compute_strategy
    res = compute_strategy(StrategyInput(
        fuel_left=20.0, fuel_capacity=60.0, fuel_per_lap=2.0,
        laps_completed=5, laps_total=20, session_minutes_left=0.0,
        tire_wear=(0.6, 0.6, 0.6, 0.6)))
    assert res.refuel_liters > 0
    assert res.change_tires
    assert res.reasons


def test_strategy_live_fake_frame():
    from r3e_core.strategy import LiveStrategy

    class Frame:
        running = True
        lap_no = 2
        fuel_left = 40.0
        fuel_capacity = 60.0
        fuel_per_lap = 2.5
        laps_total = 10
        session_minutes_left = 0.0
        tire_grip = (0.9, 0.9, 0.85, 0.85)
        session_type = 2

    live = LiveStrategy()
    out = live.update(Frame())
    assert out is not None
    snap, res = out
    assert snap.get("lap") == 2
    assert res is not None or snap  # Pipeline liefert mindestens Snapshot


def test_handoff_poll():
    from pitboss_core.coach_strategy import CoachHandoff
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "r3e-coach-pitstop.json"
        now = time.time()
        p.write_text(json.dumps({
            "lap": 3, "laps_total": 12, "session_type": 2,
            "fuel_left": 30.0, "fuel_capacity": 60.0,
            "refuel_liters": 25.0, "change_tires": True,
            "tire_recommendation": "wechseln", "reasons": ["Verschleiß"],
            "announce": ["Motor ausschalten"], "ts": now}), encoding="utf-8")
        h = CoachHandoff(override=str(p))
        data = h.poll()
        assert data and data["refuel_liters"] == 25.0
        ann = h.pending_announcements(data)
        assert ann == ["Motor ausschalten"]
        assert h.summary(data)
