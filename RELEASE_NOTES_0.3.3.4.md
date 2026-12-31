# Release 0.3.3.4

## Kritischer Fix: Coachlog-Aufzeichnung war seit 0.3.2.0 stillgelegt

- **Problem:** Seit 0.3.2.0 schrieb die App keine .coachlog-Dateien mehr. Der Hintergrund-Recorder starb beim ersten Telemetrie-Frame mit einem ungesicherten AttributeError: Der neu hinzugefügte Kanal `vehicle_class_id` fehlte in `TelemetryFrame.__slots__`; der Fallback im except-Zweig (`self.vehicle_class_id = 0`) warf denselben Fehler erneut - dieses Mal ungesichert. In der coach-diagnose.txt erkennbar als "SHM GEÖFFNET" und "AUFZEICHNUNG BEENDET" in derselben Sekunde.
- **Fix:** `vehicle_class_id` in `__slots__` nachgetragen; Regressionstest in tests/test_vehicle_class.py.
- **Zusätzlich Fail-Safe:** Der Recorder-Loop fängt jetzt jeglichen Frame-Fehler ab, diagnosiert ihn ("RECORDER FEHLER ...") und läuft weiter (0,5 s Pause) - ein Fehler in einem Frame kann die Aufzeichnung nie mehr stilllegen.
