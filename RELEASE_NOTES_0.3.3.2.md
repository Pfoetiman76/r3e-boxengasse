# Release 0.3.3.2

## "Übergrip"-Hinweis: bezieht sich jetzt auf Kurvenzeit, nicht Gesamtzeit

- **Problem:** Der Hinweis "Nur X % der Zeit über 90 % des Grip-Radius" bezog den Anteil auf die gesamte Session. Strecken mit langen Geraden (Hockenheim, Nordschleife) fielen dadurch unter die 5-%-Schwelle, obwohl die Kurven sauber gefahren wurden - der Hinweis löste ohne Grund aus.
- **Fix:** Der Anteil wird nur noch über Kurven-Samples gebildet (|g_lat| >= 0,3 g). Geraden (Vollgas, Rollen, Bremsen auf der Geraden) drücken die Kennzahl nicht mehr künstlich herunter.
- Neue Werte in der g-g-Statistik: `corner_pct` (Anteil Kurven-Samples) und `near_limit_corner_pct` (Limit-Anteil in den Kurven); `near_limit_pct` bleibt für Vergleichszwecke erhalten.
- Die Kopfzeile der g-g-Zusammenfassung zeigt jetzt die Kurvenzeit-Kennzahl.
- Der Hinweis erscheint nicht mehr bei Sessions ohne nennenswerte Kurvenanteile (mindestens 5 % Kurven-Samples) und prüft die Grip-Referenz über das robuste `ref_radius_g` (0.3.3.1) statt des ausreißeranfälligen Maximums.
- Tests: tests/test_gg_stats.py (erweitert).
