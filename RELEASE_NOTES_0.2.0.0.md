# R3E Boxengasse v0.2.0.0

Erste Installations- und Update-Version (Kanal wie PitBoss):

- **Installer**: Inno-Setup (R3E-Boxengasse-Setup-0.2.0.0.exe), Installation nach %LOCALAPPDATA%\R3E-Boxengasse, Desktop-Verknüpfung optional, SHA256 liegt bei.
- **In-App-Updater (PitBoss-Stil)**: prüft beim Start automatisch im Hintergrund, zusätzlich per Menü "Update > Nach Updates suchen". Dialog mit Release-Notes, "Herunterladen & installieren" lädt den Installer mit Fortschrittsbalken (Ordner "updates") und startet ihn, App beendet sich. Abbrechen jederzeit möglich.
- **Release-Auslösung**: Push auf v*-Branch/Tag baut Tag + Release automatisch (PyInstaller onedir, Tests laufen vorher im Build).
- Kern: Dashboard (Live-Strategie, Coach-Handoff, TTS), Aufzeichnen, Analyse, Viewer & 3D-Replay (Stand v0.1.0.0 unverändert).
