# Präzisions-Taschenrechner

Ein wissenschaftlicher Taschenrechner im Look des Windows-Rechners (Windows 11,
wissenschaftliche Ansicht) – mit **einstellbarer Genauigkeit**.

> GitHub: https://github.com/Pr0polis/precision-calculator · Englische Anleitung:
> [README_EN.md](README_EN.md) · Lizenz: MIT (`LICENSE`)

## Starten

Doppelklick auf **`Taschenrechner.bat`** (im Ordner `C:\Users\Nutzer\Taschenrechner`).
Alternativ:

```powershell
pythonw "C:\Users\Nutzer\Taschenrechner\taschenrechner.py"
```

Es wird kein Konsolenfenster benötigt. Python 3.13 und Tkinter sind erforderlich
auf diesem Rechner bereits vorhanden.

## Genauigkeit

Die Schaltfläche **`Genauigkeit: <Zahl>`** oben rechts öffnet den Dialog
„Genauigkeit einstellen“.

- Einstellbar von **0 bis 5000** Stellen nach dem Komma.
- Schnellwahl-Knöpfe: 2, 16, 32, 200, 1000, 5000.
- Standardwert beim ersten Start: **16** (Windows-Rechner-typisch); die aktuelle
  Einstellung wird in `einstellungen.json` gespeichert und beim Start geladen.
- Beispiel **200**: `Genauigkeit` → `200` → `Übernehmen`. `1 ÷ 3 =` zeigt dann
  `0,333…` mit 200 Nachkommastellen (Komma als Dezimalzeichen).
- Angezeigt werden maximal die eingestellten Stellen; nachlaufende Nullen werden
  wie beim Windows-Rechner ausgeblendet (`2 + 2` bleibt `4`, `0,25` bleibt `0,25`).
- Intern wird mit zusätzlichen Schutzstellen und mindestens 256 Dezimalstellen
  gerechnet. Bei einer Erhöhung der Einstellung werden das letzte Ergebnis und
  der Verlauf neu mit der neuen Präzision berechnet, soweit sie noch vorhanden sind.
- Sehr lange Ergebnisse werden in der Anzeige mehrzeilig umbrochen; mit dem
  Mausrad kann in der Anzeige gescrollt werden. `Strg+C` bzw. Rechtsklick →
  `Kopieren` übernimmt die Anzeige in die Zwischenablage.

## Bedienung (wie Windows-Rechner)

- Tastenfeld: Zahlen, `,` (Dezimalzeichen), Operatoren `+ − × ÷`, Klammern `( )`,
  `x²`, `1/x`, `|x|`, `√x`, `n!`, `exp`, `10^x`, `log` (10er-Log), `ln`, `mod`,
  `x^y`, `±`, `C` (alles löschen), `⌫` (Backspace), `=` (Berechnung; mehrfaches `=` wiederholt die letzte Operation).
- `2nd` schaltet das Trigonometrie-Menü zwischen direkten und inversen Funktionen
  um (`sin`, `cos`, `tan`, `sinh`, `cosh`, `tanh` bzw. `sin⁻¹`, `cos⁻¹`, `tan⁻¹`,
  `sinh⁻¹`, `cosh⁻¹`, `tanh⁻¹`).
- `Trigonometrie ⌄` wendet die gewählte Funktion auf die aktuelle Zahl an.
- `Funktion ⌄`: `floor`, `ceil`, `round`, `trunc`, `sign`.
- `π` und `e` setzen die Konstanten mit voller interner Präzision ein.
- Winkelmodus **`DEG` / `RAD` / `GRAD`** (Durchklicken der Schaltfläche); `DEG`
  ist Standard, die Einstellung wird gespeichert.
- **`F-E`** schaltet die exponentielle Schreibweise (`1,23e+2`) ein/aus.
- Speicher: `MS` (speichern), `MR` (abrufen), `M+`, `M−`, `MC` (löschen),
  `M∨` (Speichermenü mit Einfügen/Löschen). Ein aktives `M` rechts neben den
  Modus-Knöpfen zeigt an, dass ein Speicherwert vorhanden ist.
- `Verlauf` öffnet die Liste der Berechnungen (mit neuer Präzision aktualisiert).
- Tastatur: Ziffern, `+ - * / ^ ( ) , .`, `Enter`/Numpad-Enter (`=`), `Backspace`,
  `Escape` (`C`), `Delete` (aktuellen Eintrag löschen), `Strg+C` (Kopieren).
- `☰` oben links öffnet ein kleines Menü (Genauigkeit, Verlauf, Info, Beenden).

## Rechenarten und Grenzen

- Addition, Subtraktion, Multiplikation, Division, Potenz (`^`, rechtsassoziativ),
  `mod`, Klammern, Vorzeichen, trigonometrische Funktionen (direkt/invers),
  Hyperbelfunktionen, `exp`, `10^x`, `ln`, `log10`, `√x`, `x²`, `1/x`, `|x|`,
  `n!`, `floor`, `ceil`, `round`, `trunc`, `sign`.
- **Rundung**: kaufmännisch (`ROUND_HALF_UP`) auf die eingestellte Anzahl Stellen.
- **Grenzen**: maximal 5000 Nachkommastellen; `n!` bis 5000; maximal 5000
  Ziffern pro Eingabe. Sehr große Winkel/Potenzen können eine verständliche
  Fehlermeldung erzeugen (z. B. „Ergebnis zu groß für die Berechnung.“).
- Fehler werden in der Anzeige angezeigt und mit der nächsten Eingabe/`C` zurückgesetzt
  (Division durch 0, Wurzel aus negativen Zahlen, Logarithmus ≤ 0, Fakultät negativ,
  Tangens an 90° usw.).

## Dateien

| Datei | Inhalt |
| --- | --- |
| `taschenrechner.py` | GUI (Tkinter), Layout im Windows-Rechner-Stil, Menüs/Dialoge, Tastatur |
| `calc_engine.py` | Zustandsmodell und reine Rechen-Engine mit Decimal; Parsing, Funktionen, Formatierung |
| `tests/test_calc_engine.py` | 26 automatisierte Tests (u. a. 200-Nachkommastellen, Trigonometrie, Parsing, Speicher) |
| `tests/mpmath_compare.py` | optionaler Hochpräzisions-Vergleich mit mpmath (0 Abweichungen bei 32/100/200/500 Stellen) |
| `Taschenrechner.bat` | startet die GUI ohne Konsolenfenster |
| `README.md` | diese Kurzdokumentation |
| `WIEDERVORAUTNAHME.md` | Wiederaufnahme-Prompt für den Fall, dass die Arbeit länger als 3 Stunden dauert |
| `einstellungen.json` | gespeicherte Einstellung (wird beim Start/Ändern angelegt; von Git ignoriert) |
| `screenshot_200.png` | Ansicht mit 200 Nachkommastellen (Demo-Screenshot) |
| `README_EN.md` | englische Anleitung |
| `LICENSE` | MIT-Lizenz |
| `requirements-dev.txt` | nur für den optionalen mpmath-Vergleich |

## Tests

```powershell
cd C:\Users\Nutzer\Taschenrechner
python -m unittest discover -s tests
```

Die Tests rechnen u. a. `1 ÷ 3` und `2 ÷ 3` mit 200 Stellen, prüfen bekannte
Ziffern von π/e/√2/ln 2/exp 1, Trigonometrie in Grad und Radiant, Fakultät 200,
Modulo, Potenzen, Ausdruck-Priorität, Klammern, Wiederholungs-`=`, Speicher,
Fehlerfälle sowie Genauigkeits-/Notation-Umschaltung.

Zusätzlicher Vergleich gegen **mpmath** (einmalig installieren mit
`python -m pip install --user mpmath`):

```powershell
python tests\mpmath_compare.py 200
python tests\mpmath_compare.py 500
```

Der Vergleich prüft Arithmetik, Potenzen/Wurzeln/Exponential-/Logarithmusfunktionen,
Trigonometrie/Hyperbelfunktionen (direkt/invers und Winkelmodi), Modulo,
Ganzzahlfunktionen, Konstanten und kombinierte Ausdrücke. Bei 32, 100, 200 und
500 Nachkommastellen ergaben sich **0 Abweichungen** von mpmath (Referenz mit
900/1200 Stellen). Dabei wurde ein Präzisionsfehler in `asinh` gefunden und
behoben (Vorzeichen-Multiplikation lief außerhalb des Hochpräzisions-Kontexts mit
28 Stellen); ein Regressionstest deckt ihn ab.

## Kurz zur Umsetzung

- Rechenkern: Python `decimal.Decimal` mit dynamischer Präzision je Operation
  (Anzeige-Stellen + Schutzstellen + Mindestvorrat), kaufmännische Rundung.
- π wird per Gauss-Legendre-Algorithmus mit hoher Präzision berechnet und
  zwischengespeichert; Trigonometrie reduziert Winkel vor der Taylor-Reihe.
- Der Ausdruck wird als Token-/AST-Modell geparst, sodass Priorität, Klammern,
  unäre Funktionen und wiederholtes `=` reproduzierbar sind.
- `einstellungen.json` enthält `decimals`, `angle_mode` und `scientific`.
- Die Anzeige nutzt Komma als Dezimalzeichen und verkleinert bei langen Zahlen
  automatisch die Schriftgröße (200 Stellen ⇒ etwa 11 pt, mehrere Zeilen).

## Kurzes Beispiel

1. `Genauigkeit` → `200` → `Übernehmen`.
2. `1` `÷` `3` `=` → 200 Nachkommastellen (`0,333…`).
3. `Genauigkeit` → `2` → `Übernehmen` → die letzte Rechnung wird mit 2 Stellen neu angezeigt (`0,33`).
4. `π` `Trigonometrie` → `cos` (bei `DEG` liefert das cos(π in Grad) ≈ 0,998497…; für cos(π in Radiant) vorher `DEG` auf `RAD` umschalten).
5. `Trigonometrie` → `sin`, vorher `30` eingeben und in `DEG` → `0,5`; `2nd` aktivieren für `sin⁻¹` usw.
