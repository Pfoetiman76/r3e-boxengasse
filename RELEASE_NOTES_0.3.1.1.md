# R3E Boxengasse 0.3.1.1

## Neues

- **Viewer & 3D-Replay: Boxengasse-Live-CSV ladbar** — der Viewer-Tab akzeptiert jetzt die Live-Recorder-CSV (r3e_live_recorder_samples_*.csv) direkt; Karte, Speed-Graph, Rundenvergleich und 3D-Replay funktionieren ohne Coachlog.
- **Weber-Roll-Erkennung mit echten Daten**: Der Recorder schreibt jetzt den Federweg je Rad (susp_travel_fl/fr/rl/rr in mm) in die Live-CSV — die Roll-Erkennung der Kurvenanalyse feuert damit auf echten Aufnahmen.

## Behoben

- **Auto-Bestlap-Timing**: Rundenzeit wird aus allen Zeilen der Runde berechnet statt aus der gefilterten Auswahl — vorher stand zeitweise die Zeit der Vorrunde im Dateinamen/JSON.
- **VR-Defaults auf PitBoss-Layout**: 1,2 m Breite, 0,6 m Abstand, ohne Rahmen/Hintergrund/Verstärkung — VR-Tafel passt jetzt out-of-the-box.
- **Syntax-Fix**: main war nach dem Timing-Push nicht mehr kompilierbar (zwei Kommentarzeilen ohne '#').

## Entfernt (Marcels Wunsch)

- Reifen-Overlay, Pedal-Overlay, FFB-Overlay (im Spiel vorhanden).
- Rundenzeiten-Overlays (Delta/Prognose + Rundenzeiten-Graph): blieben hängen, zeigten falsche Zeiten/Deltas — die AKTUELL-Uhr basierte auf einem Spielwert, der nur unregelmäßig aktualisiert wird, und war nicht zuverlässig fixbar. Die Delta-Engine für Live-Coach/Dashboard bleibt.
