"""r3e_core: Qt-freie Engine-Module der R3E Suite.

Übernommen aus dem R3E Setup-Coach (github.com/Pfoetiman76/R3E_Setup-Coach,
r3e_coach-Paket) — unverändert, damit beide Projekte wartbar bleiben:
PitBoss R3E und der Setup-Coach selbst bleiben von der Suite unberührt.

Module:
  r3e_shared  — $R3E-Shared-Memory-Reader (API v3.6) + TelemetryFrame
  recorder    — .coachlog-Aufzeichnung (44 Spalten, 50 Hz)
  logdata     — .coachlog lesen/schreiben, Session-Aufbau
  telemetry   — Kanal-Mapping (Session)
  channels    — Kanalnamen/-Normalisierung
  strategy    — Pitstop-Strategie (LiveStrategy, compute_strategy, handoff_dict)
  balance     — kurvenweise Balance-Analyse (Unter-/Übersteuern)
  rules       — Regel-Engine (Findings) inkl. Auto-/Klassen-Whitelists
  advice      — Setup-Vorschläge aus Findings
  profile     — Reifen-Profil-Datenbank (gelernte Fenster je Auto)
  viewer      — Runden-Segmentierung für Karte/Graph
  replay3d    — 3D-Replay-HTML-Export
  voice       — Sprachsteuerung (VOSK, optional)
  pitmenu     — Pit-MFD-Menü-Automatik (Tastensimulation, Trockenlauf)
  report      — Text-/JSON-Reports
  queries     — Session-Abfragen (Bestzeiten etc.)
  setup_sheet — Setup-Zettel-Export
  store       — App-Ordner/Config/Setups/Bestzeiten
  theme       — Farben/Konstanten
  bridge_config — Config-Brücke (Coach-Kompatibilität)
"""

__version__ = "0.1.0.0"
