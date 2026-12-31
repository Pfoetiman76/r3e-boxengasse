# Release 0.3.2.0

## Fahrzeugklassen sauber hinterlegt und im Setup-Coach wirksam

- **Namensmap dabei:** assets/r3e_names.json (aus PitBoss uebernommen) ist jetzt im Build gebuendelt - Klassen- und Autonamen werden als Klartext angezeigt statt "R3E Class/Car <id>"-Fallback (z. B. 13397 = "Alpine A110 Cup", 1710 = "Super Touring"). Fahrzeug "Katsura ST2000" (ID 14155) ergaenzt.
- **Klasse im Coachlog:** Der Recorder speichert zusaetzlich die R3E-Class-ID im Meta; alte Logs bleiben uneingeschraenkt lesbar.
- **Setup-Coach nutzt die Klasse:** Empfehlungs-Filter (einstellbare Parameter) und Reifenfenster matchen jetzt Auto -> Klasse (Klartext) -> Klasse im Namen (Legacy) -> Fallback. Der Katsura ST2000 laeuft damit korrekt ueber "Super Touring" (Heckfluegel ja, TC/ABS nein - laut Setup-Screenshots), ohne vom Namen abzuhaengen.
- **Super Touring praezisiert:** Basis-Fahrwerk + Heckfluegel statt pauschal "alles einstellbar".
- Tests: tests/test_vehicle_class.py (ID-Map, Klassen-Matching, Legacy-Namen, Reifenfenster).

Basiert auf dem 0.3.1.4-Fix (universeller Fallback zu eng - "nur Reifendruck" bei unbekannten Autos).
