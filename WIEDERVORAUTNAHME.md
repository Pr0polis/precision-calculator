# Wiederaufnahme-Prompt

**Arbeitsbeginn:** 2026-12-29T15:48:45+01:00  
**Frist (3 Stunden):** 2026-12-29T18:48:45+01:00  
**Abschluss:** 2026-12-29T16:14:40+01:00  
**Status:** abgeschlossen – Frist nicht erreicht.  
**Projektordner:** `C:\Users\Nutzer\Taschenrechner`

## Prompt zur Wiederaufnahme (falls die Arbeit unterbrochen wurde / nicht fertig war)

Du bist Magnitude auf dem Windows-Rechner im Arbeitsordner `C:\Users\Nutzer` und
sollst den Präzisions-Taschenrechner fertigstellen bzw. prüfen. Arbeite im Ordner
`C:\Users\Nutzer\Taschenrechner` und orientiere dich weiterhin an der
wissenschaftlichen Ansicht des Windows-Rechners mit **einem** Button
`Genauigkeit: <Zahl>` für die Anzahl der Stellen nach dem Komma (Beispiel 200).

1. Lies zuerst `README.md`, `calc_engine.py`, `taschenrechner.py` und
   `tests/test_calc_engine.py` (nur die relevanten Abschnitte; keine endlosen
   Ausgaben mit vielen Null-Zeilen erzeugen).
2. Starte die Tests:

   ```powershell
   cd C:\Users\Nutzer\Taschenrechner
   python -m unittest discover -s tests -v
   ```

   Alle Tests sollten grün sein. Falls nicht, korrigiere zuerst die Engine/das
   Zustandsmodell in `calc_engine.py` (Decimal-Präzision, Parser, Funktionen,
   Formatierung) und danach die GUI-Anbindung in `taschenrechner.py`.

   Optionaler mpmath-Hochpräzisionsvergleich (einmalig `python -m pip install --user mpmath`):

   ```powershell
   python tests\mpmath_compare.py 200
   python tests\mpmath_compare.py 500
   ```

   Erwartung: 0 Fehlmatches; dabei wurde bereits ein `asinh`-Vorzeichenfehler
   gefunden und behoben.
3. Öffne die GUI mit `pythonw taschenrechner.py` (oder `Taschenrechner.bat`).
   Prüfe sichtbar:
   - Button `Genauigkeit: …` öffnet den Dialog; Eingabe `200`, `Übernehmen`;
     `1 ÷ 3 =` zeigt 200 Nachkommastellen (Komma, mehrere Zeilen, vollständig
     sichtbar; lange Anzeige per Mausrad/Ctrl+C kopierbar).
   - `Genauigkeit` auf `2` zurück: das letzte Ergebnis wird sofort mit 2 Stellen
     angezeigt (`0,33`), danach auf `200` wieder mit 200 Stellen.
   - `DEG/RAD/GRAD`-Zyklus, `F-E`-Notation, `Trigonometrie`-Menü mit `2nd`
     (sin/cos/tan bzw. inverse Funktionen), `Funktion`-Menü, Speicherbuttons
     (`MS/MR/M+/M−/MC/M∨`), `Verlauf`, Klammern und `=`-Wiederholung.
4. Wenn noch etwas fehlt: ergänze es sauber und knapp, aktualisiere `README.md`
   und die Tests. Keine langen Schleifen-/Null-Ausgaben im Terminal.
5. Prüfe abschließend erneut die Tests und aktiviere `Taschenrechner.bat`.
   Berichte kurz: Dateien, Tests, Startbefehl und wie die Genauigkeit (z. B. 200)
   eingestellt wird. Markiere diese Wiederaufnahme-Datei danach als
   `Status: abgeschlossen`.

## Hinweis zur Frist

Da der Status bereits „abgeschlossen“ ist, muss dieser Prompt nur ausgeführt
werden, wenn der Ordner später unvollständig oder beschädigt vorgefunden wird.
Die Frist liegt bei 3 Stunden nach dem oben genannten Arbeitsbeginn.
