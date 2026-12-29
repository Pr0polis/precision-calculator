# Precision Calculator

Repository: **https://github.com/Pr0polis/precision-calculator**

A scientific calculator styled after the Windows Calculator (Windows 11,
scientific view) — with **adjustable precision**.

## Launch

Double-click **`Taschenrechner.bat`** in `C:\Users\Nutzer\Taschenrechner`, or run:

```powershell
pythonw "C:\Users\Nutzer\Taschenrechner\taschenrechner.py"
```

No console window is needed. Python 3.13 and Tkinter are already installed on
this machine. The German original documentation is in [README.md](README.md).

## Precision

The **`Genauigkeit: <number>`** button in the upper-right corner opens the
“Genauigkeit einstellen” dialog.

- Range: **0 to 5000** digits after the decimal point.
- Quick presets: 2, 16, 32, 200, 1000, 5000.
- First-run default: **16** (typical Windows Calculator style); the current
  setting is stored in `einstellungen.json` and loaded on startup.
- Example **200**: `Genauigkeit` → `200` → `Übernehmen`. Then `1 ÷ 3 =` shows
  `0,333…` with 200 decimal digits (comma is the decimal separator).
- At most the configured number of digits are shown; trailing zeros are hidden
  like in Windows Calculator (`2 + 2` stays `4`, `0,25` stays `0,25`).
- Internally the engine calculates with guard digits and at least 256 decimal
  places. Raising the setting recalculates the last result and history entries
  with the new precision wherever their source expression is still available.
- Long results wrap across multiple lines in the display; use the mouse wheel
  to scroll the display. `Ctrl+C` or right-click → `Kopieren` copies the display.
- Rounding is half-up (`ROUND_HALF_UP`) to the configured number of places.
  Results are computed with guard digits before rounding; an extra digit is
  therefore available before the final cut/rounding step.

## Controls (Windows Calculator style)

- Keypad: digits, `,` (decimal separator), operators `+ − × ÷`, parentheses
  `( )`, `x²`, `1/x`, `|x|`, `√x`, `n!`, `exp`, `10^x`, `log` (base-10 log), `ln`,
  `mod`, `x^y`, `±`, `C` (clear all), `⌫` (backspace), `=` (evaluate; repeated `=`
  repeats the last operation).
- `2nd` toggles the Trigonometry menu between direct and inverse functions
  (`sin`, `cos`, `tan`, `sinh`, `cosh`, `tanh` vs. `sin⁻¹`, `cos⁻¹`, `tan⁻¹`,
  `sinh⁻¹`, `cosh⁻¹`, `tanh⁻¹`).
- `Trigonometrie ⌄` applies the selected function to the current value.
- `Funktion ⌄`: `floor`, `ceil`, `round`, `trunc`, `sign`.
- `π` and `e` insert constants at full internal precision.
- Angle mode **`DEG` / `RAD` / `GRAD`** (click to cycle); `DEG` is the default and
  the choice is stored.
- **`F-E`** toggles exponential notation (`1,23e+2`).
- Memory: `MS` (store), `MR` (recall), `M+`, `M−`, `MC` (clear), `M∨` (memory
  menu with insert/clear). An active `M` next to the mode buttons indicates a
  stored value.
- `Verlauf` opens the calculation history (updated to the current precision).
- Keyboard: digits, `+ - * / ^ ( ) , .`, `Enter`/Numpad-Enter (`=`), `Backspace`,
  `Escape` (`C`), `Delete` (clear current entry), `Ctrl+C` (copy).
- `☰` at the upper left opens a small menu (precision, history, info, quit).

## Operations and limits

- Addition, subtraction, multiplication, division, power (`^`, right-associative),
  `mod`, parentheses, sign toggle, trigonometric functions (direct/inverse),
  hyperbolic functions, `exp`, `10^x`, `ln`, `log10`, `√x`, `x²`, `1/x`, `|x|`,
  `n!`, `floor`, `ceil`, `round`, `trunc`, `sign`.
- **Rounding:** half-up (`ROUND_HALF_UP`) to the configured decimal places.
- **Limits:** at most 5000 decimal places; `n!` up to 5000; at most 5000 input
  digits. Very large angles/powers can produce a readable error message (for
  example “Ergebnis zu groß für die Berechnung.”).
- Errors are shown in the display and reset by the next input/`C` (division by
  zero, square root of negative numbers, logarithm ≤ 0, negative factorial,
  tangent at 90°, etc.).

## Files

| File | Content |
| --- | --- |
| `taschenrechner.py` | GUI (Tkinter), Windows-Calculator-style layout, menus/dialogs, keyboard |
| `calc_engine.py` | Calculator state model and pure Decimal engine; parser, functions, formatting |
| `tests/test_calc_engine.py` | 26 automated tests (including 200 decimal places, trigonometry, parsing, memory) |
| `tests/mpmath_compare.py` | Optional high-precision cross-check against mpmath (0 deviations at 32/100/200/500 places) |
| `Taschenrechner.bat` | starts the GUI without a console window |
| `README.md` | German documentation |
| `README_EN.md` | this English documentation |
| `WIEDERVORAUTNAHME.md` | resume prompt in case work is interrupted / exceeds 3 hours |
| `einstellungen.json` | stored settings (created on start/change; ignored by Git) |
| `screenshot_200.png` | demo view with 200 decimal places |
| `LICENSE` | MIT license |

## Tests

```powershell
cd C:\Users\Nutzer\Taschenrechner
python -m unittest discover -s tests
```

The tests cover `1 ÷ 3` and `2 ÷ 3` at 200 places, known digits of π/e/√2/ln 2/
exp 1, trigonometry in degrees and radians, factorial 200, modulo, powers,
expression precedence, parentheses, repeated `=`, memory, error cases and
precision/notation switching.

Optional mpmath cross-check (install once with `python -m pip install --user mpmath`):

```powershell
python tests\mpmath_compare.py 200
python tests\mpmath_compare.py 500
```

The comparison script checks arithmetic, powers, roots, exponentials/logarithms,
trigonometric and hyperbolic functions (including inverse/hyperbolic and angle
modes), modulo, integer functions, constants and combined expressions. At 32,
100, 200 and 500 decimal places there were **0 deviations** from mpmath
(900/1200-digit reference precision). While doing this, a precision bug in
`asinh` (negative sign multiplication outside the high-precision context, 28
digits) was found and fixed; a regression test covers it.

## Implementation notes

- Arithmetic core: Python `decimal.Decimal` with dynamic per-operation precision
  (display digits + guard digits + minimum reserve), half-up rounding.
- π is computed with the Gauss-Legendre algorithm at high precision and cached;
  trigonometry reduces angles before the Taylor series.
- Expressions are parsed from a token/AST model, so precedence, parentheses,
  unary functions and repeated `=` are reproducible.
- `einstellungen.json` stores `decimals`, `angle_mode` and `scientific`.
- Display uses comma as decimal separator and automatically shrinks the font for
  long numbers (200 places ⇒ about 11 pt, multiple lines).

## Quick example

1. `Genauigkeit` → `200` → `Übernehmen`.
2. `1` `÷` `3` `=` → 200 decimal digits (`0,333…`).
3. `Genauigkeit` → `2` → `Übernehmen` → the last calculation is redisplayed with 2 places (`0,33`).
4. `π` `Trigonometrie` → `cos` (in `DEG`, cos(π as degrees) ≈ 0.998497…; switch `DEG` to `RAD` first for cos(π radians)).
5. `Trigonometrie` → `sin` with `30` entered and `DEG` → `0,5`; enable `2nd` for `sin⁻¹` etc.
