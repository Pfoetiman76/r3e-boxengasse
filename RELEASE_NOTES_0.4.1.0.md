# v0.4.1.0 — Reifendruck, STCC, Bremsbalance

- **Reifendruck konservativer:** kpa_for_deviation 0.55→0.25 °C/kPa, max 15 kPa (vorher 40), kpa_for_axle_spread max 10 kPa (vorher 20). Marcels Feedback: alte Werte passten zu 99 % nicht.
- **STCC/STW/Super Touring/Laguna:** eigenes Reifenfenster 60–95 °C (vorher Fallback 75–100); Heckflügel NICHT mehr als verstellbar gelistet.
- **Bremsbalance:** brake_temp-Scheibentemperaturen sind in R3E kein zuverlässiger Indikator (blockierende Reifen werden nicht wärmer an der Scheibe). rule_brakes jetzt rein Lockup-basiert; Texte "nach vorne/hinten verschieben" statt "senken/erhöhen".
