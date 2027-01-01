"""Regressionstests fuer die gemeinsame Live-/Recording-Telemetrie.

Die beiden Main-Methoden werden direkt aus der AST gezogen. Dadurch laeuft der
Test Qt-frei, prueft aber den tatsaechlichen Code statt einer Kopie der Logik.
"""

import ast
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _main_method(name):
    tree = ast.parse((ROOT / "main.py").read_text(encoding="utf-8"))
    main_class = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == "Main"
    )
    method = next(
        node for node in main_class.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name
    )
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    namespace = {}
    exec(compile(module, str(ROOT / "main.py"), "exec"), namespace)
    return namespace[name]


class _Status:
    def __init__(self):
        self.text = ""

    def setText(self, text):
        self.text = text


class _Reader:
    def __init__(self, sample):
        self.sample = sample
        self.calls = 0

    def read_sample(self):
        self.calls += 1
        return self.sample


class _CaptureHarness:
    capture_tick = _main_method("capture_tick")

    def __init__(self, live_sample):
        self.last_live_sample = live_sample
        self.calls = []

    def snapshot(self, **kwargs):
        self.calls.append(kwargs)


class _SnapshotHarness:
    snapshot = _main_method("snapshot")

    def __init__(self, reader_sample):
        self.reader = _Reader(reader_sample)
        self.status = _Status()
        self.recording_signature = None
        self.accepted = []

    def accept_recording_sample(self, sample):
        self.accepted.append(sample)
        return False  # früher Return; der Rest von snapshot() ist hier irrelevant

    def sample_vehicle_label(self, signature):
        return "Testfahrzeug"


def test_capture_reuses_new_live_sample_without_reading_again():
    first = object()
    harness = _CaptureHarness(first)

    harness.capture_tick()

    assert harness.calls == [{"silent": True, "sample": first}]
    assert harness._last_capture_sample is first


def test_capture_skips_missing_and_already_captured_live_sample():
    harness = _CaptureHarness(None)
    harness.capture_tick()
    assert harness.calls == []

    sample = object()
    harness.last_live_sample = sample
    harness.capture_tick()
    harness.capture_tick()

    assert harness.calls == [{"silent": True, "sample": sample}]


def test_capture_accepts_next_live_sample_after_timer_reordering():
    first = object()
    second = object()
    harness = _CaptureHarness(first)
    harness.capture_tick()

    harness.last_live_sample = second
    harness.capture_tick()

    assert [call["sample"] for call in harness.calls] == [first, second]


def test_snapshot_uses_provided_sample_without_shared_memory_read():
    provided = object()
    harness = _SnapshotHarness(reader_sample=object())

    harness.snapshot(silent=True, sample=provided)

    assert harness.reader.calls == 0
    assert harness.accepted == [provided]


def test_manual_snapshot_still_reads_fresh_sample():
    fresh = object()
    harness = _SnapshotHarness(reader_sample=fresh)

    harness.snapshot(silent=True)

    assert harness.reader.calls == 1
    assert harness.accepted == [fresh]
