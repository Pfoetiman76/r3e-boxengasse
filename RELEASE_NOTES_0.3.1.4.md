# Release 0.3.1.4

## Fix: "nur Reifendruck" bei unbekannten Autos (z. B. Katsura ST2000)

- Der Auto-Filter der Setup-Empfehlungen filterte bei Autos ohne Auto-/Klassen-Eintrag zu viel weg: der universelle Fallback enthielt nur Sturz und Reifendruck. In den priorisierten naechsten Schritten blieb dadurch nur der Reifendruck-Hinweis uebrig - Stabi, Bremsbalance, Fahrzeughoehe usw. fehlten, obwohl die Analyse sie fand (Katsura-ST2000-Session Nordschleife, 31.12.2026).
- Universeller Fallback erweitert: Stabi vorn/hinten, Bremsbalance, Bodenfreiheit, Sturz, Reifendruck - laut Setup-Screenshot-Inventar (10 Fahrzeuge, 31.12.2026) bei jeder R3E-Klasse einstellbar. Fluegel und TC/ABS bleiben nur per Auto-/Klassen-Eintrag (MX-5/Clio haben keinen Fluegel, einige Klassen keine Elektronik).
- NEU Auto-Eintrag Katsura ST2000 (mit Heckfluegel, Standard 17 deg).
- NEU Klassen-Eintrag DTM (190E Evo II DTM 92, C 63 DTM 2016, AMG GT3 2020 DTM, mit Heckfluegel).
- Tests erweitert (tests/test_adjustable_fallback.py).
