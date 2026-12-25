"""R3E Boxengasse — PitBoss + Setup-Coach in einem Fenster.

Vereint die Qt-freien Kerne beider Apps (r3e_core aus dem Setup-Coach,
pitboss_core aus PitBoss R3E) in einer eigenen GUI. Die beiden
Bestands-Apps (R3E Setup-Coach, PitBoss R3E) bleiben vollständig
unberührt und parallel lauffähig.

Reiter:
  Dashboard   — Live-Telemetrie + Pitstop-Strategie (eigene SHM-Poll-Instanz)
                + Anzeige des Setup-Coach-Handoffs (falls der Coach läuft)
                + optionale TTS-Ansage bei Boxeneinfahrt (PitBoss-Stimme)
  Aufzeichnen — Recorder (44-Spalten-.coachlog, 50 Hz)
  Analyse     — Regel-/Balance-Analyse eines Coachlogs mit Setup-Vorschlägen
  Viewer      — Runden-Auswahl + 3D-Replay-HTML-Export
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path

from PySide6.QtCore import QTimer, QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog,
    QGridLayout, QGroupBox, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QProgressDialog, QPushButton, QPlainTextEdit, QTabWidget, QVBoxLayout,
    QWidget,
)

from . import updater

APP_NAME = "R3E Boxengasse"
__version__ = "0.2.0.0"

from r3e_core.r3e_shared import R3EMemory
from r3e_core.strategy import LiveStrategy, handoff_dict
from r3e_core.logdata import read_log, session_from_log
from r3e_core.rules import Ctx, analyze
from r3e_core.advice import build_advice
from r3e_core.report import render_text
from r3e_core import profile
from r3e_core.viewer import load_viewer
from r3e_core.replay3d import export_replay

from pitboss_core.coach_strategy import CoachHandoff


def app_dir() -> Path:
    """Konfigurations-/Datenordner der Suite (neben der Exe bzw. Skript)."""
    base = getattr(sys, "_MEIPASS", None)
    for cand in (Path(sys.argv[0]).resolve().parent if sys.argv[0] else None,
                 Path.home()):
        if cand and cand.exists():
            return cand
    return Path.home()


def suite_handoff_path() -> Path:
    """JSON-Handoff der Suite (eigene Datei, kollidiert nicht mit dem Coach)."""
    return app_dir() / "r3e-boxengasse-pitstop.json"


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

        lay = QVBoxLayout(self)

        live_box = QGroupBox("Live-Telemetrie & Pitstop-Strategie (Suite)")
        grid = QGridLayout(live_box)
        self.live_label = QLabel("Kein Rennroom-Datenstrom ($R3E nicht gefunden).")
        self.live_label.setWordWrap(True)
        grid.addWidget(self.live_label, 0, 0, 1, 2)
        self.rec_label = QLabel("Empfehlung: —")
        self.rec_label.setWordWrap(True)
        grid.addWidget(self.rec_label, 1, 0, 1, 2)
        self.tts_check = QCheckBox("Sprachansage bei Boxeneinfahrt (PitBoss-Stimme)")
        grid.addWidget(self.tts_check, 2, 0, 1, 2)
        lay.addWidget(live_box)

        coach_box = QGroupBox("Setup-Coach-Handoff (falls der Coach parallel läuft)")
        cg = QVBoxLayout(coach_box)
        self.coach_label = QLabel("—")
        self.coach_label.setWordWrap(True)
        cg.addWidget(self.coach_label)
        lay.addWidget(coach_box)

        lay.addStretch(1)

        self.tts = None  # pitboss_core.tts.SpeechEngine, lazy
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        self.timer.start(1000)

    # ---------- Poll ----------

    def _poll(self):
        # Suite-eigener SHM-Poll (unabhängig von Recorder und Coach-GUI).
        if self.mem is None:
            self.mem = R3EMemory.try_open(0.0)
        frame = None
        if self.mem is not None:
            try:
                frame = self.mem.read_frame()
            except Exception:
                frame = None
        out = None
        if frame is not None:
            out = self.live.update(frame)
        if out is not None:
            self._last_snap, self._last_res = out
            self._render_live(out)
            self._write_handoff()
            self._maybe_announce(frame)
        else:
            self.live_label.setText(
                "Keine laufende Session (im Spiel ins Rennen/Training wechseln).")
            self._announced_pit = False

        # Externer Coach-Handoff (JSON, falls die Coach-App läuft).
        data = self.handoff.poll()
        if data:
            self.coach_label.setText(self.handoff.summary(data))
        else:
            self.coach_label.setText("— (keine r3e-coach-pitstop.json aktiv)")

    def _render_live(self, out):
        snap, res = out
        def f(v, nd=1):
            try:
                return f"{float(v):.{nd}f}"
            except (TypeError, ValueError):
                return "–"
        wear_txt = " / ".join(f"{100 * float(w or 0):.0f} %" for w in (snap.get("wear") or ())) or "–"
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
            self.rec_label.setText("Empfehlung: " + (" · ".join(parts) or "kein Stopp nötig"))

    def _write_handoff(self):
        if self._last_snap is None:
            return
        try:
            d = handoff_dict(self._last_snap, self._last_res)
            d["ts"] = time.time()
            d["source"] = "r3e-boxengasse"
            with open(suite_handoff_path(), "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False)
        except Exception:
            pass

    def _maybe_announce(self, frame):
        """Ansage genau einmal pro echtem Boxenstopp (Lesson 0.5.11.1/0.5.11.2)."""
        # r3e_shared.TelemetryFrame hat kein pit_state — PitBoss-eigene Signale
        # (0.5.11.2-Lesson) kommen in Phase 2 über raceroom_sm dazu; hier:
        # Boxengasse + Stehen = echter Stopp, Drive-Through zählt nicht.
        in_pit = bool(getattr(frame, "in_pitlane", False))
        speed = float(getattr(frame, "speed_kmh", 0.0) or 0.0)
        stopped = in_pit and speed < 5.0
        if not in_pit:
            self._announced_pit = False
            return
        if not stopped or self._announced_pit:
            return
        self._announced_pit = True
        if not self.tts_check.isChecked():
            return
        if self.tts is None:
            try:
                from pitboss_core.tts import SpeechEngine
                self.tts = SpeechEngine()
                self.tts.set_auto_read(True)
            except Exception:
                self.tts = None
        if self.tts is not None and self.tts.is_available():
            lines = ["Motor ausschalten"]
            if self._last_res is not None:
                if getattr(self._last_res, "refuel_liters", 0):
                    lines.insert(0, f"Tanken {self._last_res.refuel_liters:.0f} Liter")
                if getattr(self._last_res, "change_tires", False):
                    lines.insert(1, "Reifen wechseln")
            self.tts.speak("Boxenstopp: " + ", ".join(lines))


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
        self.dir_label = QLabel(str(Path.home() / "Documents" / "R3E-Suite"))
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

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, "Zielordner", self.dir_label.text())
        if d:
            self.dir_label.setText(d)

    def _toggle(self):
        if self.recorder is not None:
            self.recorder.stop()
            self.start_btn.setText("Aufzeichnung starten")
            return
        from r3e_core.recorder import Recorder
        self.recorder = Recorder(out_dir=self.dir_label.text())
        self.thread = threading.Thread(target=self.recorder.run, daemon=True)
        self.thread.start()
        self.start_btn.setText("Aufzeichnung stoppen")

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
    """Regel- + Balance-Analyse mit Setup-Vorschlägen (Reiter-2-Pipeline)."""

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
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        grid.addWidget(self.out, 2, 0, 1, 3)
        lay.addWidget(box)
        lay.setRowStretch(0, 1)
        self.path = None

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(
            self, "Coachlog wählen", str(Path.home()),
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
            try:
                profile.learn(session, vehicle)
                windows = profile.windows(vehicle)
            except Exception:
                windows = None
            ctx = Ctx(vehicle=vehicle or "")
            if windows:
                ctx.tyre_windows = windows
            findings = analyze(session, ctx)
            advice = build_advice(findings, vehicle=vehicle)
            self.out.setPlainText(render_text(findings, session, lang="de", advice=advice))
        except Exception as exc:
            self.out.setPlainText(f"Analyse fehlgeschlagen: {exc}")


class ViewerTab(QWidget):
    """Runden-Auswahl + 3D-Replay-Export (Runde A vs. schnellste Runde)."""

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
        lay.setRowStretch(0, 1)

    def _pick(self):
        p, _ = QFileDialog.getOpenFileName(
            self, "Coachlog wählen", str(Path.home()),
            "Coachlog (*.coachlog);;Alle Dateien (*)")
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
            self.lap_combo.addItem(f"Runde {lap.lap_no} · {lap.lap_time:.2f} s{mark}")
        best = self.data.fastest
        self.best_label.setText(
            f"Referenz (Runde B): automatisch schnellste gültige Runde "
            + (f"(Runde {best.lap_no}, {best.lap_time:.2f} s)" if best else "— keine"))
        self.status_label.setText(f"{len(self.data.laps)} Runden geladen.")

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


class UpdateCheckWorker(QThread):
    """Automatische Update-Pruefung beim Start im Hintergrund (PitBoss-Stil)."""
    result = Signal(object, str)  # (info | None, fehler)

    def run(self):
        try:
            info = updater.check_for_update(__version__)
            self.result.emit(info, "")
        except Exception as e:
            self.result.emit(None, str(e))


class UpdateDownloadWorker(QThread):
    """Laedt den Installer im Hintergrund und meldet Fortschritt."""
    progress = Signal(int, int)
    finished_result = Signal(str, str)  # (pfad, fehler)

    def __init__(self, url, dest, parent=None):
        super().__init__(parent)
        self.url = url
        self.dest = dest

    def run(self):
        try:
            updater.download_asset(self.url, self.dest,
                                   progress_cb=lambda d, t: self.progress.emit(int(d), int(t)))
            self.finished_result.emit(self.dest, "")
        except Exception as e:
            self.finished_result.emit("", str(e))


class SuiteGui(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} – {__version__} – AI generated")
        self.setMinimumSize(760, 520)
        self.resize(980, 680)
        tabs = QTabWidget()
        tabs.addTab(DashboardTab(self), "Dashboard")
        tabs.addTab(RecordTab(self), "Aufzeichnen")
        tabs.addTab(AnalyseTab(self), "Analyse")
        tabs.addTab(ViewerTab(self), "Viewer & 3D-Replay")
        self.setCentralWidget(tabs)

        # ---- Update-Kanal wie PitBoss: Menü + Auto-Check beim Start ----
        m = self.menuBar().addMenu("&Update")
        a = m.addAction("Nach Updates suchen …")
        a.triggered.connect(self._check_updates)
        self._auto_check_updates()

    # ---------- Update (PitBoss-Ablauf: Installer laden + starten) ----------

    def _check_updates(self):
        try:
            info = updater.check_for_update(__version__)
        except Exception as e:
            QMessageBox.warning(self, "Update", f"Update-Prüfung fehlgeschlagen: {e}")
            return
        if info is None:
            QMessageBox.information(self, "Update", f"Du bist aktuell (v{__version__}).")
            return
        self._show_update_dialog(info)

    def _auto_check_updates(self):
        """Beim Start: im Hintergrund pruefen; nur melden, wenn neueres Release."""
        self._upd_check = UpdateCheckWorker()

        def on_result(info, err):
            if err:
                pass  # still: keine Meldung ohne Netz
            elif info is not None:
                self._show_update_dialog(info)

        self._upd_check.result.connect(on_result)
        self._upd_check.start()

    def _show_update_dialog(self, info):
        box = QMessageBox(self)
        box.setWindowTitle("Update verfügbar")
        box.setText(f"Neue Version {info['version']} verfügbar.\nInstalliert: {__version__}.")
        if info.get("notes"):
            box.setInformativeText(info["notes"][:600])
        dl_btn = None
        if info.get("asset_url"):
            dl_btn = box.addButton("Herunterladen & installieren", QMessageBox.AcceptRole)
        open_btn = box.addButton("Download-Seite öffnen", QMessageBox.AcceptRole)
        box.addButton("Später", QMessageBox.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if dl_btn is not None and clicked is dl_btn:
            self._download_and_launch(info)
        elif clicked is open_btn:
            QDesktopServices.openUrl(QUrl(info["url"]))

    def _download_and_launch(self, info):
        url = info.get("asset_url") or ""
        if not url:
            QDesktopServices.openUrl(QUrl(info["url"]))
            return
        updates_dir = Path(app_dir()) / "updates"
        try:
            updates_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        fname = url.split("/")[-1] or f"R3E-Boxengasse-Setup-{info.get('version', '')}.exe"
        dest = str(updates_dir / fname)
        dlg = QProgressDialog("Lade Update …", "Abbrechen", 0, 100, self)
        dlg.setWindowTitle("Update")
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setValue(0)
        self._upd_worker = UpdateDownloadWorker(url, dest)

        def on_prog(d, t):
            dlg.setValue(int(d * 100 / t) if t else 0)

        def on_done(path, err):
            dlg.close()
            if err or not path:
                QMessageBox.warning(self, "Update", f"Download fehlgeschlagen: {err}\n\nIch öffne die Download-Seite.")
                QDesktopServices.openUrl(QUrl(info["url"]))
                return
            try:
                if hasattr(os, "startfile"):
                    os.startfile(path)
                else:
                    import subprocess
                    subprocess.Popen([path])
            except Exception as e:
                QMessageBox.warning(self, "Update", f"Installer-Start fehlgeschlagen: {e}\nDatei liegt im Ordner 'updates'.")
                return
            QApplication.quit()

        self._upd_worker.progress.connect(on_prog)
        self._upd_worker.finished_result.connect(on_done)
        dlg.canceled.connect(self._upd_worker.requestInterruption)
        self._upd_worker.start()
        dlg.exec()


def main_gui():
    app = QApplication(sys.argv)
    win = SuiteGui()
    win.show()
    sys.exit(app.exec())
