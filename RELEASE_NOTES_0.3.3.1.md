# Release 0.3.3.1

## Grip-Ausnutzung (g-g-Diagramm): robuste Referenz

- **Problem:** Auf gebankten Passagen (Nordschleife: Karussell) misst der Beschleunigungssensor die Schwerkraft mit. Ein paar Sekunden Steilkurve pro Runde erzeugten Schein-Spitzen von 2,5-3 g - gegen dieses "Maximum" konnte keine flache Kurve die 90-%-Schwelle erreichen, und die Kennzahl "Zeit am Grip-Limit" zeigte 0 % trotz ordentlicher Fahrt.
- **Fix:** Referenzwert für die 90-%-Schwelle ist jetzt das 99. Perzentil aller Messpunkte statt des absoluten Maximums. Ausreißer durch Banking/Steilkurven verzerren die Kennzahl damit nicht mehr; auf flachen Strecken ändert sich praktisch nichts.
- Neuer Wert `ref_radius_g` in der g-g-Statistik; `max_radius_g` zeigt weiterhin das echte Maximum (inkl. Artefakt).
- Tests: tests/test_gg_stats.py.
