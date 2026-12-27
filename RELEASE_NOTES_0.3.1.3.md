# R3E Boxengasse 0.3.1.3

## Neues

- **Fahrwerk-Befunde nach Achsen gebündelt** — Rollen (stark/kritisch) erscheint jetzt als EIN Befund, im Text nach Vorder- und Hinterachse aufgeschlüsselt; die Stabi-Empfehlung koppelt weiterhin mit der Balance (bei Roll Stabi härter statt weicher, Weber).
- **Balance-Befunde nach Kurventempo gebündelt** — Untersteuern/Übersteuern erscheint je Kurvenphase (Mitte/Einlenken/Ausgang) als EIN Befund, aufgeschlüsselt nach Langsam-/Mittel-/Schnellkurven, statt mehrfach untereinander.
- **Bottoming-Erkennung (Federanschlag)** — neuer Fahrwerk-Befund `susp_bottoming`: erreicht der Federweg sein Maximum und verharrt dort (Plateau, mind. 0,16 s), meldet der Coach den Anschlag je Achse mit Weber-Empfehlung (Federn härter / Bodenfreiheit erhöhen).

## Behoben

- **Reifendruck-Regelkonflilt** — für einen zu kalten Reifen rieten zwei Regeln gleichzeitig „Druck +10 kPa" und „Druck −10 kPa". Die Druck-Empfehlung für kalte Reifen kommt jetzt ausschließlich aus dem Temperaturfenster-Befund; der Stint-Trend bleibt als Beobachtung ohne Setup-Griff.
