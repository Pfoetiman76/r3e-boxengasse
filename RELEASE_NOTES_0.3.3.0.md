# Release 0.3.3.0

## Analyse-Reiter: zwei Ansichten

- **Maßnahmen (Standard):** Zeigt nur die konkreten, priorisierten Setup-Vorschläge (z. B. "Stabi vorne: 4 → 3", "Bremsbalance: 56 % → 53 %") - die Kurzübersicht für die Box.
- **Vollständig:** Der ausführliche Bericht mit allen Findings (Reifen, Fahrverhalten, Bremsen, Fahrwerk), Schweregraden und den abgeleiteten Schritten.
- Umschalten per Klick, ohne die Datei neu zu analysieren.

## Fahrzeug-Fixes seit 0.3.2.0

- **Alpine A110 Cup:** Eigene Liste einstellbarer Parameter. Die Fahrhöhe ist im Spiel nicht einstellbar (Anzeige 10/11 cm ist fix) und wird nicht mehr empfohlen; TC/ABS und Heckflügel sind dafür vorschlagsfähig.
- **ID-Map-Fix:** Klassen-IDs aus r3e_names.json wurden mit Zahl-Schlüsseln gegen String-Schlüssel gesucht und nie gefunden ("1710" = Super Touring) - behoben.
