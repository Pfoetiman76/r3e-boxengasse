"""R3E Boxengasse — integrierte Setup-Coach-Reiter (r3e_core).

Diese QWidget-Klassen werden von main.py in den Reiter "Setup-Coach"
eingehaengt (QTabWidget coach_suite_tabs). Sie nutzen die Qt-freien
Kernmodule des Setup-Coach (Paket r3e_core) und laufen damit in der
PitBoss-Basis-App. Der externe R3E Setup-Coach bleibt davon unberuehrt.

Unterreiter:
  Pitstop & Strategie — Live-SHM-Poll + LiveStrategy + Handoff-Anzeige
                        (externer Coach, falls parallel laufend) + TTS
  Aufzeichnen         — 44-Spalten-.coachlog (50 Hz)
  Analyse             — Regel-/Balance-Analyse mit Setup-Vorschlaegen
  Viewer & 3D-Replay   — Runden-Auswahl + 3D-Replay-HTML-Export
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QPainter, QPen, QColor
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFileDialog, QGridLayout, QGroupBox, QLabel,
    QPushButton, QPlainTextEdit, QScrollArea, QVBoxLayout, QWidget,
)

from r3e_core.r3e_shared import R3EMemory
from r3e_core.strategy import LiveStrategy, handoff_dict
from r3e_core.logdata import read_log, session_from_log
from r3e_core.rules import Ctx, analyze, vehicle_class_name
from r3e_core.advice import build_advice
from r3e_core import profile
from r3e_core.viewer import load_viewer
from r3e_core.replay3d import export_replay
from r3e_core.analysis_extra import (
    gg_points, gg_stats, gg_summary_de, wheel_temp_stint, wheel_temp_summary_de,
)

from coach_strategy import CoachHandoff

APP_VERSION = "0.3.0.0"


def data_dir() -> Path:
    """Dokumente\\R3E Boxengasse (eigener Ordner, parallel zu PitBoss)."""
    docs = Path.home() / "Documents"
    base = docs if docs.is_dir() else Path.home()
    out = base / "R3E Boxengasse"
    try:
        out.mkdir(parents=True, exist_ok=True)
    except Exception:
        pass
    return out


def handoff_path() -> Path:
    """JSON-Handoff der Boxengasse (nicht die Coach-Datei: keine Konflikte)."""
    return data_dir() / "r3e-boxengasse-pitstop.json"


class DashboardTab(QWidget):
    """Live-Telemetrie, Suite-Strategie und Coach-Handoff in einem Blick."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.mem = None
        self.live = LiveStrategy()
        self.handoff = CoachHandoff()
        self._announced_pit = False
        self._last_snap = None
        self._last_res = None
        self.tts_engine = None  # lazy: tts.SpeechEngine (PitBoss-Stimme)

        lay = QVBoxLayout(self)
        live_box = QGroupBox("Live-Telemetrie & Pitstop-Strategie")
        grid = QGridLayout(live_box)
        self.live_label = QLabel("Kein RaceRoom-Datenstrom ($R3E nicht gefunden).")
        self.live_label.setWordWrap(True)
        grid.addWidget(self.live_label, 0, 0, 1, 2)
        self.rec_label = QLabel("Empfehlung: —")
        self.rec_label.setWordWrap(True)
        grid.addWidget(self.rec_label, 1, 0, 1, 2)
        self.tts_check = QCheckBox("Sprachansage bei Boxeneinfahrt (PitBoss-Stimme)")
        grid.addWidget(self.tts_check, 2, 0, 1, 2)
        lay.addWidget(live_box)

        coach_box = QGroupBox("Setup-Coach-Handoff (falls der externe Coach parallel läuft)")
        cg = QVBoxLayout(coach_box)
        self.coach_label = QLabel("—")
        self.coach_label.setWordWrap(True)
        cg.addWidget(self.coach_label)
        lay.addWidget(coach_box)
        lay.addStretch(1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(1000)

    def _poll(self):
        if self.mem is None:
            self.mem = R3EMemory.try_open(0.0)
        frame = None
        if self.mem is not None:
            try:
                frame = self.mem.read_frame()
            except Exception:
                frame = None
        out = self.live.update(frame) if frame is not None else None
        if out is not None:
            self._last_snap, self._last_res = out
            self._render_live(out)
            self._write_handoff()
            self._maybe_announce(frame)
        else:
            self.live_label.setText(
                "Keine laufende Session (im Spiel ins Rennen/Training wechseln).")
            self._announced_pit = False

        data = self.handoff.poll()
        if data:
            try:
                self.coach_label.setText(self.handoff.summary(data))
            except Exception:
                self.coach_label.setText("—")
        else:
            self.coach_label.setText("— (keine r3e-coach-pitstop.json aktiv)")

    def _render_live(self, out):
        snap, res = out

        def f(v, nd=1):
            try:
                return f"{float(v):.{nd}f}"
            except (TypeError, ValueError):
                return "–"
        wear_txt = " / ".join(f"{100 * float(w or 0):.0f} %"
                              for w in (snap.get("wear") or ())) or "–"
        txt = (f"Runde {snap.get('lap', '–')} von {snap.get('laps_total') or '∞'} · "
               f"Tempo {f(snap.get('speed_kmh'), 0)} km/h · "
               f"Sprit {f(snap.get('fuel_left'))} / {f(snap.get('fuel_capacity'), 0)} L · "
               f"Verbrauch {f(snap.get('per_lap_used'))} L/Rd (gemessen) · "
               f"Reifen verbraucht FL/FR/RL/RR: {wear_txt}")
        self.live_label.setText(txt)
        if res is not None:
            parts = []
            if getattr(res, "refuel_liters", 0):
                parts.append(f"Tanken {f(res.refuel_liters)} L")
            if getattr(res, "change_tires", False):
                parts.append(f"Reifen: {res.tire_recommendation}")
            parts.extend(getattr(res, "reasons", []) or [])
            self.rec_label.setText("Empfehlung: " +
                                    (" · ".join(parts) or "kein Stopp nötig"))

    def _write_handoff(self):
        if self._last_snap is None:
            return
        try:
            d = handoff_dict(self._last_snap, self._last_res)
            d["ts"] = time.time()
            d["source"] = "r3e-boxengasse"
            with open(handoff_path(), "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False)
        except Exception:
            pass

    def _maybe_announce(self, frame):
        """Ansage genau einmal pro echtem Stopp (Lesson 0.5.11.1/0.5.11.2)."""
        in_pit = bool(getattr(frame, "in_pitlane", False))
        speed = float(getattr(frame, "speed_kmh", 0.0) or 0.0)
        if not in_pit:
            self._announced_pit = False
            return
        if not (speed < 5.0) or self._announced_pit:
            return
        self._announced_pit = True
        if not self.tts_check.isChecked():
            return
        if self.tts_engine is None:
            try:
                from tts import SpeechEngine
                self.tts_engine = SpeechEngine()
                self.tts_engine.set_auto_read(True)
            except Exception:
                self.tts_engine = None
        if self.tts_engine is not None and self.tts_engine.is_available():
            lines = ["Motor ausschalten"]
            if self._last_res is not None:
                if getattr(self._last_res, "refuel_liters", 0):
                    lines.insert(0, f"Tanken {self._last_res.refuel_liters:.0f} Liter")
                if getattr(self._last_res, "change_tires", False):
                    lines.insert(1, "Reifen wechseln")
            self.tts_engine.speak("Boxenstopp: " + ", ".join(lines))


def _fmt_lap_mmss(t):
    """0.3.3.6: Rundenzeiten im Viewer-Tab einheitlich als mm:ss.sss
    (Marcels Wunsch, konsistent zu fmt_lap_time() in main.py)."""
    try:
        x = float(t)
    except Exception:
        return "-"
    if x < 0:
        return "-"
    m = int(x // 60)
    return f"{m:02d}:{x - m * 60:06.3f}"


class RecordTab(QWidget):
    """Recorder: 44-Spalten-.coachlog in eigenem Thread."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.recorder = None
        self.thread = None
        lay = QGridLayout(self)
        box = QGroupBox("Aufzeichnung (.coachlog, 44 Spalten)")
        grid = QGridLayout(box)
        grid.addWidget(QLabel("Zielordner:"), 0, 0)
        self.dir_label = QLabel(str(data_dir() / "recordings"))
        grid.addWidget(self.dir_label, 0, 1)
        pick = QPushButton("Wählen …")
        pick.clicked.connect(self._pick_dir)
        grid.addWidget(pick, 0, 2)
        self.start_btn = QPushButton("Aufzeichnung starten")
        self.start_btn.clicked.connect(self._toggle)
        grid.addWidget(self.start_btn, 1, 0, 1, 3)
        self.status_label = QLabel("Bereit.")
        self.status_label.setWordWrap(True)
        grid.addWidget(self.status_label, 2, 0, 1, 3)
        lay.addWidget(box)
        lay.setRowStretch(0, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._refresh)
        self.timer.start(1000)
        # 0.3.1.2: Auto-Start der Aufzeichnung mit der App (nach dem ersten
        # Event-Loop-Zyklus, damit das Fenster sofort steht).
        QTimer.singleShot(0, self._auto_start)

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Zielordner", self.dir_label.text())
        if d:
            self.dir_label.setText(d)

    def _start(self):
        from r3e_core.recorder import Recorder
        self.recorder = Recorder(out_dir=self.dir_label.text())
        self.thread = threading.Thread(target=self.recorder.run, daemon=True)
        self.thread.start()
        self.start_btn.setText("Aufzeichnung stoppen")

    def _auto_start(self):
        # 0.3.1.2: Aufzeichnung startet automatisch mit der App (Marcels
        # Wunsch). Der Recorder wartet im STATE_WAITING auf RaceRoom und
        # zeichnet los, sobald Telemetrie kommt - ganz ohne Klick.
        if self.recorder is None:
            try:
                self._start()
            except Exception as e:
                self.status_label.setText(f"Auto-Start fehlgeschlagen: {e}")

    def _toggle(self):
        if self.recorder is not None:
            self.recorder.stop()
            self.start_btn.setText("Aufzeichnung starten")
            return
        self._start()

    def _refresh(self):
        if self.recorder is None:
            return
        st = self.recorder.status()
        txt = (f"Status: {st.get('state')} · Samples: {st.get('samples')} · "
               f"Datei: {os.path.basename(str(st.get('file') or '—'))}")
        if st.get("error"):
            txt += f" · Fehler: {st['error']}"
        self.status_label.setText(txt)
        if st.get("state") in ("stopped", "error") and self.thread and not self.thread.is_alive():
            self.recorder = None
            self.thread = None
            self.start_btn.setText("Aufzeichnung starten")


class AnalyseTab(QWidget):
    """Regel- + Balance-Analyse mit Setup-Vorschlägen (Coach-Pipeline)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QGridLayout(self)
        box = QGroupBox("Coachlog analysieren")
        grid = QGridLayout(box)
        grid.addWidget(QLabel("Datei:"), 0, 0)
        self.file_label = QLabel("—")
        grid.addWidget(self.file_label, 0, 1)
        pick = QPushButton("Wählen …")
        pick.clicked.connect(self._pick)
        grid.addWidget(pick, 0, 2)
        run = QPushButton("Analysieren")
        run.clicked.connect(self._run)
        grid.addWidget(run, 1, 0, 1, 3)
        # 0.3.3.0: Ansicht umschalten - "Maßnahmen" (nur die konkreten
        # Setup-Vorschläge, Standard) oder "Vollständig" (der ausführliche
        # Bericht mit allen Findings). Das Ergebnis wird gespeichert,
        # Umschalten analysiert die Datei nicht neu.
        self.mode = "ma"
        self._result = None
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        for col, (key, label) in enumerate((("ma", "Maßnahmen"), ("full", "Vollständig"))):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(key == "ma")
            btn.clicked.connect(lambda *_, k=key: self._set_mode(k))
            self._mode_group.addButton(btn)
            grid.addWidget(btn, 2, col)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        grid.addWidget(self.out, 3, 0, 1, 3)
        lay.addWidget(box)
        lay.setRowStretch(0, 1)
        self.path = None

    def _set_mode(self, mode):
        if mode == self.mode:
            return
        self.mode = mode
        self._render()

    def _render(self):
        """0.3.3.0: Ausgabe je Ansicht - Maßnahmen oder Vollständig."""
        if self._result is None:
            return
        session, findings, advice, vehicle, vehicle_class = self._result
        sub = vehicle or "unbekanntes Fahrzeug"
        if vehicle_class:
            sub += f" · Klasse {vehicle_class}"
        if self.mode == "ma":
            from r3e_core.advice import ADVICE_HEADER, NO_ADVICE, render_lines
            lines = [f"R3E Boxengasse — Maßnahmen ({sub})", "-" * 60, ADVICE_HEADER["de"], ""]
            if advice:
                lines.extend(render_lines(advice, lang="de"))
            else:
                lines.append(NO_ADVICE["de"])
            self.out.setPlainText("\n".join(lines))
        else:
            from r3e_core.report import render_text
            self.out.setPlainText(render_text(findings, session, lang="de", advice=advice))

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(
            self, "Coachlog wählen", str(data_dir() / "recordings"),
            "Coachlog (*.coachlog);;Alle Dateien (*)")
        if p:
            self.path = p
            self.file_label.setText(p)

    def _run(self):
        if not self.path:
            self.out.setPlainText("Zuerst eine .coachlog-Datei wählen.")
            return
        try:
            session = session_from_log(self.path)
            meta, _, _, _ = read_log(self.path)
            vehicle = (meta.get("vehicle") or "").strip() or None
            # 0.3.2.0: Klasse aus dem Meta (neue Logs), sonst aus der
            # R3E-Class-ID aufloesen (assets/r3e_names.json); alter Log: "".
            vehicle_class = (meta.get("vehicle_class") or "").strip()
            if not vehicle_class:
                try:
                    vehicle_class = vehicle_class_name(meta.get("vehicle_class_id")) or ""
                except Exception:
                    vehicle_class = ""
            try:
                profile.learn(session, vehicle)
                windows = profile.windows(vehicle)
            except Exception:
                windows = None
            ctx = Ctx(vehicle=vehicle or "", vehicle_class=vehicle_class)
            if windows:
                ctx.tyre_windows = windows
            findings = analyze(session, ctx)
            advice = build_advice(findings, vehicle=vehicle, vehicle_class=vehicle_class)
            self._result = (session, findings, advice, vehicle or "", vehicle_class)
            self._render()
        except Exception as exc:
            self.out.setPlainText(f"Analyse fehlgeschlagen: {exc}")


WHEEL_COLORS = {
    "fl": QColor("#ef4444"), "fr": QColor("#f59e0b"),
    "rl": QColor("#38bdf8"), "rr": QColor("#a78bfa"),
}
WHEEL_NAMES = {"fl": "FL", "fr": "FR", "rl": "RL", "rr": "RR"}


class GGPlot(QWidget):
    """g-g-Diagramm (Querg/Laengsbeschleunigung) als QPainter-Scatter.

    Band-5-Methode: Die Punktwolke zeigt, wie viel des Grip-Bereichs der
    Fahrer nutzt — kompakter Rand = am Limit gefahren, Lueckengaerten am
    Rand = ungenutztes Potenzial.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.points = []
        self.stats = None
        self.setMinimumHeight(260)

    def set_data(self, points, stats):
        self.points = points or []
        self.stats = stats
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#101013"))
        margin = 24
        cx, cy = w / 2, h / 2
        # Skala: 1 g = min(Halbbreite, Halbhoehe) * 0.9 / g_max
        gmax = 1.0
        if self.stats:
            gmax = max(self.stats.get("max_radius_g", 1.0), 1.0) * 1.05
        scale = (min(cx, cy) - margin) / gmax
        # Gitter + Achsen
        p.setPen(QPen(QColor("#2a2a33"), 1))
        p.drawLine(int(cx), 0, int(cx), h)
        p.drawLine(0, int(cy), w, int(cy))
        p.setPen(QPen(QColor("#23232c"), 1, Qt.DashLine))
        for g in (0.5, 1.0, 1.5, 2.0):
            if g >= gmax:
                break
            p.drawEllipse(int(cx - g * scale), int(cy - g * scale),
                          int(2 * g * scale), int(2 * g * scale))
        # Punkte
        p.setPen(QPen(QColor("#22d3ee")))
        for la, lo in self.points:
            x = cx + la * scale
            y = cy + lo * scale          # Gas oben, Bremse unten
            p.drawPoint(int(x), int(y))
        # Beschriftung
        p.setPen(QPen(QColor("#9ca3af")))
        p.drawText(6, 14, "g-g (Gas oben, Bremse unten; quer links/rechts)")
        if self.stats:
            p.drawText(6, h - 8, gg_summary_de(self.stats))
        else:
            p.drawText(6, h - 8, "Keine Daten")


class WheelTempPlot(QWidget):
    """Reifentemperatur je Rad ueber den Stint als QPainter-Verlauf.

    Flaechen unter der Kurve bleiben frei — vier Linien (FL/FR/RL/RR)
    von links (Start, kalt) nach rechts (Ende), MinMax-Skalierung.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.series = {}
        self.setMinimumHeight(200)

    def set_data(self, wheel_data):
        self.series = (wheel_data or {}).get("series") or {}
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#101013"))
        vals = [v for s in self.series.values() for v in s if v is not None]
        if not vals:
            p.setPen(QPen(QColor("#9ca3af")))
            p.drawText(6, 16, "Keine Daten")
            return
        vmin, vmax = min(vals), max(vals)
        span = max(vmax - vmin, 10.0)
        top, bottom, left = 18, 24, 34
        def xy(i, v, n):
            x = left + (w - left - 6) * (i / max(n - 1, 1))
            y = bottom + (h - top - bottom) * (1 - (v - vmin) / span)
            return x, y
        # Gitter + Beschriftung
        p.setPen(QPen(QColor("#9ca3af")))
        p.drawText(2, 16, f"{vmax:.0f} °C")
        p.drawText(2, h - 4, f"{vmin:.0f} °C")
        for frac in (0.25, 0.5, 0.75):
            y = int(bottom + (h - top - bottom) * (1 - frac))
            p.setPen(QPen(QColor("#23232c"), 1, Qt.DashLine))
            p.drawLine(left, y, w - 6, y)
        # Linien je Rad
        for c, series in self.series.items():
            n = len(series)
            if n < 2:
                continue
            p.setPen(QPen(WHEEL_COLORS.get(c, QColor("#e5e7eb")), 2))
            prev = None
            for i, v in enumerate(series):
                if v is None:
                    prev = None
                    continue
                x, y = xy(i, v, n)
                if prev is not None:
                    p.drawLine(int(prev[0]), int(prev[1]), int(x), int(y))
                prev = (x, y)
        # Legende
        lx = left + 2
        for c, series in self.series.items():
            p.setPen(QPen(WHEEL_COLORS.get(c, QColor("#e5e7eb"))))
            p.drawText(lx, 12, WHEEL_NAMES.get(c, c))
            lx += 26


class ViewerTab(QWidget):
    """Runden-Auswahl + 3D-Replay-Export (Runde A vs. schnellste Runde).

    Akzeptiert .coachlog (Setup-Coach) UND Boxengasse-Live-CSV
    (r3e_live_recorder_samples_*.csv) — read_log mappt letztere.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.data = None
        lay = QGridLayout(self)
        box = QGroupBox("Viewer & 3D-Replay")
        grid = QGridLayout(box)
        grid.addWidget(QLabel("Datei:"), 0, 0)
        self.file_label = QLabel("—")
        grid.addWidget(self.file_label, 0, 1)
        pick = QPushButton("Wählen …")
        pick.clicked.connect(self._pick)
        grid.addWidget(pick, 0, 2)
        grid.addWidget(QLabel("Runde A:"), 1, 0)
        self.lap_combo = QComboBox()
        grid.addWidget(self.lap_combo, 1, 1)
        self.best_label = QLabel("Referenz (Runde B): —")
        grid.addWidget(self.best_label, 2, 0, 1, 3)
        exp = QPushButton("3D-Replay exportieren (Runde A vs. schnellste Runde)")
        exp.clicked.connect(self._export)
        grid.addWidget(exp, 3, 0, 1, 3)
        self.status_label = QLabel("—")
        self.status_label.setWordWrap(True)
        grid.addWidget(self.status_label, 4, 0, 1, 3)
        lay.addWidget(box)

        # Datenanalyse nach Trzesniowski/Eder (Band 5): g-g-Diagramm und
        # Reifentemperatur-Verlauf je Rad, beides aus dem geladenen Log.
        ana_box = QGroupBox("Datenanalyse (Band-5-Methoden)")
        ag = QVBoxLayout(ana_box)
        self.gg_plot = GGPlot()
        ag.addWidget(self.gg_plot)
        self.gg_label = QLabel("g-g-Diagramm: nach Log-Laden automatisch.")
        self.gg_label.setWordWrap(True)
        ag.addWidget(self.gg_label)
        self.wheel_plot = WheelTempPlot()
        ag.addWidget(self.wheel_plot)
        self.wheel_label = QLabel("Reifentemperatur je Rad über den Stint.")
        self.wheel_label.setWordWrap(True)
        ag.addWidget(self.wheel_label)
        lay.addWidget(ana_box)
        lay.setRowStretch(1, 1)

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(
            self, "Coachlog oder Boxengasse-CSV wählen", str(data_dir() / "recordings"),
            "Coachlog (*.coachlog);;Boxengasse-CSV (*.csv);;Alle Dateien (*)")
        if not p:
            return
        try:
            self.data = load_viewer(p)
        except Exception as exc:
            self.status_label.setText(f"Laden fehlgeschlagen: {exc}")
            return
        self.file_label.setText(p)
        self.lap_combo.clear()
        for lap in self.data.laps:
            mark = "" if lap.valid else " (ungültig)"
            self.lap_combo.addItem(f"Runde {lap.lap_no} · {_fmt_lap_mmss(lap.lap_time)}{mark}")
        best = self.data.fastest
        self.best_label.setText(
            "Referenz (Runde B): automatisch schnellste gültige Runde "
            + (f"(Runde {best.lap_no}, {_fmt_lap_mmss(best.lap_time)})" if best else "— keine"))
        self.status_label.setText(f"{len(self.data.laps)} Runden geladen.")
        self._load_analytics(p)

    def _load_analytics(self, path):
        """g-g-Wolke + Reifentemperatur-Stint aus demselben Log (Band 5)."""
        try:
            session = session_from_log(path)
            points = gg_points(session)
            stats = gg_stats(points)
            self.gg_plot.set_data(points, stats)
            self.gg_label.setText(gg_summary_de(stats))
            wheel = wheel_temp_stint(session)
            self.wheel_plot.set_data(wheel)
            self.wheel_label.setText(wheel_temp_summary_de(wheel))
        except Exception as exc:
            self.gg_label.setText(f"Datenanalyse fehlgeschlagen: {exc}")

    def _export(self):
        if self.data is None or not self.data.laps:
            self.status_label.setText("Zuerst ein Coachlog laden.")
            return
        idx = self.lap_combo.currentIndex()
        if idx < 0:
            self.status_label.setText("Keine Runde gewählt.")
            return
        lap_a = self.data.laps[idx]
        lap_b = self.data.fastest
        try:
            out = export_replay(self.data, lap_a, lap_b)
        except Exception as exc:
            self.status_label.setText(f"Export fehlgeschlagen: {exc}")
            return
        self.status_label.setText(f"Exportiert: {out}")
        QDesktopServices.openUrl(QUrl.fromLocalFile(out))
