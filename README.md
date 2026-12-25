# R3E Boxengasse

**PitBoss-Basis mit integriertem Setup-Coach** — RaceRoom Racing Experience.

Die Boxengasse ist die PitBoss-Oberfläche (Live-Overlays, Spotter, Coach, VR-Tafel,
Piper-Sprachausgabe, Profil, Reports, In-App-Updater) mit den Kernfunktionen des
R3E Setup-Coach als zusätzlichem Navi-Reiter **SETUP-COACH**:

| Unterreiter | Funktion | Kern |
| --- | --- | --- |
| Pitstop & Strategie | Live-Telemetrie, Tankmenge/Reifen-Empfehlung (Eigenmessung), externer Coach-Handoff, optionale TTS-Ansage bei Boxeneinfahrt | `r3e_core.strategy`, `coach_strategy`, `tts` |
| Aufzeichnen | 44-Spalten-`.coachlog` (50 Hz) | `r3e_core.recorder` |
| Analyse | Regel- + kurvenweise Balance-Analyse, Setup-Vorschläge, Reifen-Profil-DB | `r3e_core.rules/balance/advice/profile` |
| Viewer & 3D-Replay | Runde A vs. schnellste gültige Runde, 3D-Replay-HTML-Export | `r3e_core.viewer/replay3d` |

## Verhältnis zu den Bestands-Apps

- **PitBoss R3E** und **R3E Setup-Coach** bleiben eigenständige Apps (eigene Repos,
  eigene Releases) und laufen parallel zur Boxengasse.
- Die Boxengasse nutzt eigene Datenordner (`Dokumente\R3E Boxengasse`) und schreibt
  ihr eigenes Handoff (`r3e-boxengasse-pitstop.json`) — keine Konflikte mit PitBoss
  oder dem externen Coach, wenn beide gleichzeitig laufen.
- Basis: PitBoss main.py (Stand 0.5.16.4) mit eigenem Branding; der Adaptive-KI-Reiter
  ist (wie bei PitBoss 0.5.17.0 gewünscht) nicht enthalten.

## Build & Release

- Release bei Push auf `v*`-Branch/Tag (PitBoss-Kanal): PyInstaller onedir +
  Inno-Installer mit gebündelter Piper-Stimme, Fail-Loud-Checks, SHA256.
- Assets (Icon/Logo) erzeugt `tools/gen_assets.py` im Build; Original-Grafiken in
  `assets/` werden nicht überschrieben.
- In-App-Updater prüft bei Start + per Menü und installiert den nächsten Installer.

## Entwicklung

```bash
pip install PySide6 pywin32 pytest
pytest
python tools/gen_assets.py
python main.py
```
