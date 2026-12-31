# Release 0.3.3.3

## Reparatur: Installer trug falsche Versionsnummer

- **Problem:** Der als 0.3.3.2 veröffentlichte Installer enthielt intern noch APP_VERSION 0.3.0.0 - beim Release-Rennen (Release-Zweig anlegen + Version-Bump-Push fast gleichzeitig) hatte der Workflow-Lauf VOR dem Bump gewonnen und sein Build-Produkt veröffentlicht. Folge: Nach der Installation zeigte die App "0.3.0.0" und der Updater meldete endlos ein verfügbares Update.
- **Fix (Inhalt dieses Releases):** Gleicher Funktionsstand wie 0.3.3.2 (Kurvenzeit-Metrik des Übergrip-Hinweises inklusive). Neu ist der Workflow-Guard "Version-Konsistenz prüfen": Jeder Build bricht ab, wenn main.py nicht die Version des Release-Zweigs/Tags trägt - ein falsch versionierter Installer kann so nicht mehr erscheinen.
- Enthält weiterhin alles aus 0.3.3.0/0.3.3.1 (Analyse-Reiter mit Maßnahmen/Vollständig, robuste g-g-Referenz via 99. Perzentil) und 0.3.2.0 (Fahrzeugklassen-Klarnamen, A110 ohne Fahrhöhen-Empfehlung).
