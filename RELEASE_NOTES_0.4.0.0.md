# Release 0.4.0.0: Monitor- und VR-Overlays entfernt

Die Boxengasse koncentriert sich auf Telemetrie, Dashboard, Recording, Analyse und Coaching.

## Entfernt
- Sämtliche separaten Monitor-Overlays einschließlich Menüs, Hotkeys und Sitzungswiederherstellung.
- VR-Spiegel, PBVR-Shared-Memory, VR-Anordnen und Recenter-Funktionen.
- Toter-Winkel- und Überholalarm-Verarbeitung sowie eigene Gegnerlisten und Gap-Fallback.
- Die Module `vr_overlay.py` und `blindspot.py` mit ihren Overlay-Tests.

## Erhalten
- Telemetrie, Dashboard, Recording, Live-Log, Reports, CSV und Referenzrunden.
- Setup-Coach, Pitstop-Strategie, Sprit-Rechner, TTS und Kurvennamen.
- Brems- und Schadenmodelle sowie die vom Spiel gelieferten rohen Zeitabstände.

## Validierung
- GitHub CI für PR #5 erfolgreich.
- Lokaler Funktionstest durch Marcel erfolgreich.
- Vor dem Build prüft der Version-Guard, dass App-Version und Release-Branch übereinstimmen.
