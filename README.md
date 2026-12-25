# R3E Boxengasse


**PitBoss-Kern + Setup-Coach-Kern in einer App** — RaceRoom Racing Experience.

Die Suite vereint die Qt-freien Kernmodule beider Apps in einem Fenster:

| Reiter | Funktion | Kern |
| --- | --- | --- |
| Dashboard | Live-Telemetrie, Pitstop-Strategie (Eigenmessung Verbrauch), Setup-Coach-Handoff-Anzeige, optionale TTS-Ansage bei Boxeneinfahrt | `r3e_core.strategy` + `pitboss_core.coach_strategy` + `pitboss_core.tts` |
| Aufzeichnen | 44-Spalten-`.coachlog` (50 Hz) | `r3e_core.recorder` |
| Analyse | Regel- + kurvenweise Balance-Analyse mit Setup-Vorschlägen, Reifen-Profil-Datenbank | `r3e_core.rules/balance/advice/profile` |
| Viewer & 3D-Replay | Runden-Auswahl (Runde A vs. schnellste gültige Runde), 3D-Replay-HTML-Export | `r3e_core.viewer/replay3d` |

## Verhältnis zu den Bestands-Apps

- **R3E Setup-Coach** und **PitBoss R3E** bleiben vollständig unberührt und
  parallel lauffähig. Die Suite kopiert deren Qt-freie Kernmodule
  (`r3e_core/`, `pitboss_core/`) als eigenen Stand.
- Die Suite schreibt ihr eigenes Handoff (`r3e-boxengasse-pitstop.json`) und
  **nicht** die Coach-Datei, damit es keine Konflikte gibt, wenn der
  Coach parallel läuft. Der Dashboard-Reiter zeigt zusätzlich den
  Handoff des laufenden Coaches an.
- Spätere Phasen: Karte/Speed-Graph in-App, VR-Tafel-Anbindung,
  Sprachsteuerung (VOSK), Pit-MFD-Menü-Automatik.

## Start

```bash
pip install -e .   # oder: pip install PySide6
python suite_gui_entry.py
```

## Tests

```bash
pip install pytest
pytest
```
