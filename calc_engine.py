"""Rechen-Engine und Zustandsmodell für den Präzisions-Taschenrechner.

Alle Berechnungen laufen mit Python-Decimal. Die Anzahl der Nachkommastellen
bestimmt die Anzeige; intern wird mit zusätzlichen Schutzstellen und einem
Mindestvorrat gerechnet, damit Ergebnisse später ohne Neuberechnung auch bei
höherer Einstellung viele Stellen zeigen können.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import (
    Decimal,
    DecimalException,
    DivisionByZero,
    InvalidOperation,
    Overflow,
    ROUND_CEILING,
    ROUND_DOWN,
    ROUND_FLOOR,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    localcontext,
)
import math
import time
from typing import Any, Iterable, Optional


# ---------------------------------------------------------------------------
# Grundeinstellungen
# ---------------------------------------------------------------------------

MAX_DECIMALS = 5000
DEFAULT_DECIMALS = 16
MIN_DECIMALS = 0

GUARD_DIGITS = 40
MIN_INTERNAL_DECIMALS = 256
CALC_EXTRA = 16
MAX_CALC_PREC = 200_000
MAX_FACTORIAL = 5000
MAX_INPUT_DIGITS = 5000

ANGLE_MODES = ("DEG", "RAD", "GRAD")
OPERATORS = ("+", "-", "*", "/", "^", "mod")

OP_DISPLAY = {
    "+": "+",
    "-": "−",
    "*": "×",
    "/": "÷",
    "^": "^",
    "mod": "mod",
}

FUNC_LABELS = {
    "sin": "sin",
    "cos": "cos",
    "tan": "tan",
    "asin": "sin⁻¹",
    "acos": "cos⁻¹",
    "atan": "tan⁻¹",
    "sinh": "sinh",
    "cosh": "cosh",
    "tanh": "tanh",
    "asinh": "sinh⁻¹",
    "acosh": "cosh⁻¹",
    "atanh": "tanh⁻¹",
    "exp": "exp",
    "log10": "log",
    "ln": "ln",
    "sqrt": "√",
    "square": "x²",
    "reciprocal": "1/x",
    "factorial": "n!",
    "pow10": "10^",
    "abs": "|x|",
    "floor": "floor",
    "ceil": "ceil",
    "round": "round",
    "trunc": "trunc",
    "sign": "sign",
    "neg": "±",
}


class CalcError(Exception):
    """Fehler, die dem Benutzer verständlich angezeigt werden."""


# ---------------------------------------------------------------------------
# Ausdrucksknoten
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ValueNode:
    value: Decimal
    label: str


@dataclass(frozen=True)
class ConstantNode:
    name: str

    @property
    def label(self) -> str:
        return "π" if self.name == "pi" else "e"


@dataclass(frozen=True)
class NegNode:
    operand: "Node"

    @property
    def label(self) -> str:
        return f"−{self.operand.label}"


def _unary_label(func: str, operand_label: str) -> str:
    if func == "abs":
        return f"|{operand_label}|"
    if func == "square":
        return f"({operand_label})²"
    if func == "reciprocal":
        return f"1/({operand_label})"
    if func == "sqrt":
        return f"√({operand_label})"
    if func == "factorial":
        return f"({operand_label})!"
    if func == "pow10":
        return f"10^({operand_label})"
    disp = FUNC_LABELS.get(func, func)
    return f"{disp}({operand_label})"


@dataclass(frozen=True)
class UnaryNode:
    func: str
    operand: "Node"

    @property
    def label(self) -> str:
        return _unary_label(self.func, self.operand.label)


@dataclass(frozen=True)
class GroupNode:
    inner: "Node"

    @property
    def label(self) -> str:
        return f"({self.inner.label})"


@dataclass(frozen=True)
class BinaryNode:
    op: str
    left: "Node"
    right: "Node"

    @property
    def label(self) -> str:
        return f"{self.left.label} {OP_DISPLAY.get(self.op, self.op)} {self.right.label}"


Node = ValueNode | ConstantNode | NegNode | UnaryNode | GroupNode | BinaryNode


# ---------------------------------------------------------------------------
# Konstanten: π und e
# ---------------------------------------------------------------------------

_PI_CACHE: dict[int, Decimal] = {}
_E_CACHE: dict[int, Decimal] = {}


def _cached_or_none(cache: dict[int, Decimal], prec: int) -> Optional[Decimal]:
    for p, val in sorted(cache.items(), reverse=True):
        if p >= prec:
            return val
    return None


def pi_decimal(prec: int = 64) -> Decimal:
    """π mit mindestens ``prec`` signifikanten Stellen (Gauss-Legendre)."""
    prec = max(32, int(prec))
    cached = _cached_or_none(_PI_CACHE, prec)
    if cached is not None:
        return cached

    work_prec = prec + 16
    iterations = max(4, int(math.log2(work_prec)) + 2)

    with localcontext() as ctx:
        ctx.prec = work_prec
        ctx.rounding = ROUND_HALF_UP
        a = Decimal(1)
        b = Decimal(1) / Decimal(2).sqrt()
        t = Decimal(1) / Decimal(4)
        p = Decimal(1)
        for _ in range(iterations):
            a_next = (a + b) / Decimal(2)
            b = (a * b).sqrt()
            diff = a - a_next
            t = t - p * diff * diff
            a = a_next
            p *= 2
        pi = (a + b) * (a + b) / (Decimal(4) * t)

    _PI_CACHE[prec] = pi
    return pi


def e_decimal(prec: int = 64) -> Decimal:
    """e (Eulersche Zahl) mit mindestens ``prec`` signifikanten Stellen."""
    prec = max(32, int(prec))
    cached = _cached_or_none(_E_CACHE, prec)
    if cached is not None:
        return cached

    with localcontext() as ctx:
        ctx.prec = prec + 16
        ctx.rounding = ROUND_HALF_UP
        val = Decimal(1).exp()
    _E_CACHE[prec] = val
    return val


# ---------------------------------------------------------------------------
# Präzisions- und Kontext-Hilfen
# ---------------------------------------------------------------------------

def _target_dp(decimals: int) -> int:
    """Interne Dezimalstellen (Anzeige + Schutzstellen, mindestens 256)."""
    return max(decimals + GUARD_DIGITS, MIN_INTERNAL_DECIMALS)


def _adjusted(x: Decimal) -> int:
    if x.is_zero():
        return 0
    return x.adjusted()


def _digit_count(x: Decimal) -> int:
    """Anzahl der Digits inklusive Exponentenbreite, grob genügend."""
    digits = len(x.as_tuple().digits)
    try:
        return digits + abs(_adjusted(x))
    except Exception:
        return digits


def _prec_for_exp(target_dp: int, e_est: int, extra: int = CALC_EXTRA) -> int:
    """Signifikanten Stellen, um ``target_dp`` Stellen nach dem Komma zu halten."""
    prec = target_dp + e_est + extra
    return max(32, int(prec))


def _check_precision(prec: int) -> int:
    if prec > MAX_CALC_PREC:
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    return prec


def _decimal_from_float(x: float) -> Decimal:
    return Decimal(str(x))


# ---------------------------------------------------------------------------
# Grundrechenarten mit dynamischer Präzision
# ---------------------------------------------------------------------------

def _add_sub(a: Decimal, b: Decimal, decimals: int, subtract: bool = False) -> Decimal:
    target_dp = _target_dp(decimals)
    if a.is_zero() and b.is_zero():
        return Decimal(0)
    e_est = max(_adjusted(a), _adjusted(b)) + 2
    prec = _check_precision(_prec_for_exp(target_dp, e_est))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return a - b if subtract else a + b
        except DecimalException as exc:
            raise CalcError(f"Rechenfehler: {exc}") from exc


def _mul(a: Decimal, b: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if a.is_zero() or b.is_zero():
        return Decimal(0)
    e_est = _adjusted(a) + _adjusted(b) + 3
    prec = _check_precision(_prec_for_exp(target_dp, e_est))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return a * b
        except DecimalException as exc:
            raise CalcError(f"Rechenfehler: {exc}") from exc


def _div(a: Decimal, b: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if b.is_zero():
        raise CalcError("Division durch null.")
    if a.is_zero():
        return Decimal(0)
    e_est = _adjusted(a) - _adjusted(b) + 3
    prec = _check_precision(_prec_for_exp(target_dp, e_est))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return a / b
        except DecimalException as exc:
            raise CalcError(f"Rechenfehler: {exc}") from exc


def _mod(a: Decimal, b: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if b.is_zero():
        raise CalcError("Modulo durch null.")
    e_est = max(_adjusted(a), _adjusted(b), 0) + 2
    prec = _check_precision(max(target_dp + e_est + CALC_EXTRA, 64))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return a % b
        except DecimalException as exc:
            raise CalcError(f"Rechenfehler: {exc}") from exc


def _pow(a: Decimal, b: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if b.is_zero():
        return Decimal(1)
    if a.is_zero():
        if b > 0:
            return Decimal(0)
        raise CalcError("0 hoch einer negativen Zahl ist nicht definiert.")
    if a < 0 and b != b.to_integral_value():
        raise CalcError("Negative Basis mit nicht ganzzahligem Exponenten.")

    abs_a = abs(a)
    ea = _adjusted(abs_a)
    mantissa = abs_a.scaleb(-ea)
    try:
        log10_a = ea + math.log10(float(mantissa))
        b_float = float(b)
    except (OverflowError, ValueError):
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    if not math.isfinite(b_float) or not math.isfinite(log10_a):
        raise CalcError("Ergebnis zu groß für die Berechnung.")

    log10_res = log10_a * b_float
    if not math.isfinite(log10_res) or abs(log10_res) > MAX_CALC_PREC:
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    e_est = int(math.floor(log10_res)) + 2
    prec = _check_precision(_prec_for_exp(target_dp, e_est, extra=24))

    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            res = a ** b
        except DecimalException as exc:
            raise CalcError(f"Potenzfehler: {exc}") from exc
    return res


def _exp_func(x: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if x.is_zero():
        return Decimal(1)
    try:
        fx = float(x)
    except (OverflowError, ValueError):
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    if not math.isfinite(fx):
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    e_est = int(math.floor(fx / math.log(10.0))) + 2
    prec = _check_precision(_prec_for_exp(target_dp, e_est, extra=20))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return x.exp()
        except DecimalException as exc:
            raise CalcError(f"Exponentialfehler: {exc}") from exc


def _sqrt_func(x: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if x < 0:
        raise CalcError("Wurzel aus einer negativen Zahl.")
    if x.is_zero():
        return Decimal(0)
    e_est = int(math.floor(_adjusted(x) / 2.0)) + 2
    prec = _check_precision(_prec_for_exp(target_dp, e_est, extra=20))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return x.sqrt()
        except DecimalException as exc:
            raise CalcError(f"Wurzelfehler: {exc}") from exc


def _log10_func(x: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if x <= 0:
        raise CalcError("Logarithmus von null oder einer negativen Zahl.")
    prec = _check_precision(max(target_dp + 80, 96))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return x.log10()
        except DecimalException as exc:
            raise CalcError(f"Logarithmusfehler: {exc}") from exc


def _ln_func(x: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if x <= 0:
        raise CalcError("Logarithmus von null oder einer negativen Zahl.")
    prec = _check_precision(max(target_dp + 80, 96))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            return x.ln()
        except DecimalException as exc:
            raise CalcError(f"Logarithmusfehler: {exc}") from exc


def _pow10_func(x: Decimal, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    if x.is_zero():
        return Decimal(1)

    if x == x.to_integral_value():
        n = int(x)
        if abs(n) > 100_000:
            raise CalcError("Ergebnis zu groß für die Berechnung.")
        with localcontext() as ctx:
            ctx.prec = max(target_dp + max(n, 0) + 16, 64)
            ctx.rounding = ROUND_HALF_UP
            return Decimal(1).scaleb(n)

    try:
        fx = float(x)
    except (OverflowError, ValueError):
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    if not math.isfinite(fx):
        raise CalcError("Ergebnis zu groß für die Berechnung.")
    e_est = int(math.floor(fx)) + 2
    prec = _check_precision(_prec_for_exp(target_dp, e_est, extra=20))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            ln10 = Decimal(10).ln()
            return (x * ln10).exp()
        except DecimalException as exc:
            raise CalcError(f"Potenzfehler: {exc}") from exc


def _factorial(x: Decimal, decimals: int) -> Decimal:
    if x < 0 or x != x.to_integral_value():
        raise CalcError("Fakultät nur für ganze Zahlen ab 0.")
    n = int(x)
    if n > MAX_FACTORIAL:
        raise CalcError(f"Fakultät nur bis {MAX_FACTORIAL} unterstützt.")
    try:
        return Decimal(math.factorial(n))
    except (ValueError, OverflowError) as exc:
        raise CalcError(f"Fakultätfehler: {exc}") from exc


# ---------------------------------------------------------------------------
# Trigonometrie und Hyperbelfunktionen
# ---------------------------------------------------------------------------

def _angle_to_radians(x: Decimal, angle_mode: str, decimals: int) -> Decimal:
    """Winkel in Radiant, bereits auf einen stabilen Bereich reduziert."""
    target_dp = _target_dp(decimals)
    p = target_dp + 24

    if x.is_zero():
        return Decimal(0)

    if angle_mode in ("DEG", "GRAD"):
        period = Decimal(360 if angle_mode == "DEG" else 400)
        ex = _adjusted(x)
        if abs(ex) > 10_000:
            raise CalcError("Winkel zu groß für die Trigonometrie.")
        # Genug Stellen, um die Reduktion exakt genug auszuführen.
        red_prec = max(64, len(x.as_tuple().digits) + abs(ex) + 48)
        with localcontext() as ctx:
            ctx.prec = red_prec
            ctx.rounding = ROUND_HALF_UP
            rem = x % period
            if rem < 0:
                rem += period
            if rem > period / 2:
                rem -= period
            # rem liegt nun in [-period/2, period/2].
        with localcontext() as ctx:
            ctx.prec = p + 16
            ctx.rounding = ROUND_HALF_UP
            pi = pi_decimal(p + 32)
            denom = Decimal(180 if angle_mode == "DEG" else 200)
            return rem * pi / denom
    else:
        ex = _adjusted(x)
        if abs(ex) > 10_000:
            raise CalcError("Winkel zu groß für die Trigonometrie.")
        pi_prec = p + max(0, ex + 1) + 48
        pi = pi_decimal(pi_prec)
        with localcontext() as ctx:
            ctx.prec = pi_prec
            ctx.rounding = ROUND_HALF_UP
            two_pi = pi * Decimal(2)
            quotient = x / two_pi
            n = quotient.to_integral_value(rounding=ROUND_HALF_EVEN)
            return x - n * two_pi


def _sin_cos_taylor(r: Decimal, decimals: int, cosine: bool) -> Decimal:
    target_dp = _target_dp(decimals)
    p = target_dp + 24
    threshold = Decimal(f"1e-{p + 12}")

    with localcontext() as ctx:
        ctx.prec = p + 20
        ctx.rounding = ROUND_HALF_UP
        r2 = r * r
        if cosine:
            term = Decimal(1)
            total = Decimal(1)
            k = 1
            while True:
                denom = Decimal((2 * k - 1) * (2 * k))
                term = -term * r2 / denom
                total += term
                if abs(term) < threshold:
                    break
                k += 1
                if k > p * 2 + 50:
                    break
            return total
        else:
            term = r
            total = r
            k = 1
            while True:
                denom = Decimal((2 * k) * (2 * k + 1))
                term = -term * r2 / denom
                total += term
                if abs(term) < threshold:
                    break
                k += 1
                if k > p * 2 + 50:
                    break
            return total


def _sin_cos(x: Decimal, angle_mode: str, decimals: int) -> tuple[Decimal, Decimal]:
    """Liefert (sin, cos) mit hoher interner Präzision."""
    target_dp = _target_dp(decimals)
    p = target_dp + 24
    rad = _angle_to_radians(x, angle_mode, decimals)

    with localcontext() as ctx:
        ctx.prec = p + 56
        ctx.rounding = ROUND_HALF_UP
        pi = pi_decimal(p + 48)
        half_pi = pi / Decimal(2)

        # sin: r liegt nach der Eingangsreduktion in [-π, π].
        r_sin = rad
        if r_sin > half_pi:
            r_sin = pi - r_sin
        elif r_sin < -half_pi:
            r_sin = -pi - r_sin
        sin_val = _sin_cos_taylor(r_sin, decimals, cosine=False)

        # cos: außerhalb von ±π/2 wechselt das Vorzeichen.
        r_cos = rad
        cos_sign = Decimal(1)
        if r_cos > half_pi:
            r_cos = pi - r_cos
            cos_sign = Decimal(-1)
        elif r_cos < -half_pi:
            r_cos = -pi - r_cos
            cos_sign = Decimal(-1)
        cos_val = _sin_cos_taylor(r_cos, decimals, cosine=True)
        if cos_sign < 0:
            cos_val = cos_val.copy_negate()
    return sin_val, cos_val


def _sin(x: Decimal, angle_mode: str, decimals: int) -> Decimal:
    sin_val, _ = _sin_cos(x, angle_mode, decimals)
    return sin_val


def _cos(x: Decimal, angle_mode: str, decimals: int) -> Decimal:
    _, cos_val = _sin_cos(x, angle_mode, decimals)
    return cos_val


def _tan(x: Decimal, angle_mode: str, decimals: int) -> Decimal:
    target_dp = _target_dp(decimals)
    p = target_dp + 24
    sin_val, cos_val = _sin_cos(x, angle_mode, decimals)
    if cos_val.is_zero():
        raise CalcError("Tangens ist an diesem Winkel nicht definiert.")
    # Bei exakt 90° (bzw. π/2) wird cos in endlicher Präzision nicht exakt null.
    tiny = Decimal(f"1e-{max(40, p // 2)}")
    if abs(cos_val) < tiny:
        raise CalcError("Tangens ist an diesem Winkel nicht definiert.")
    return _div(sin_val, cos_val, decimals)


def _atan_taylor(y: Decimal, p: int) -> Decimal:
    threshold = Decimal(f"1e-{p + 16}")
    with localcontext() as ctx:
        ctx.prec = p + 24
        ctx.rounding = ROUND_HALF_UP
        y2 = y * y
        term = y
        total = y
        k = 1
        while True:
            term = -term * y2
            add = term / Decimal(2 * k + 1)
            total += add
            if abs(add) < threshold:
                break
            k += 1
            if k > p * 2 + 100:
                break
        return total


def _atan_unit(x: Decimal, p: int) -> Decimal:
    """atan(x) für 0 <= x <= 1."""
    if x.is_zero():
        return Decimal(0)
    with localcontext() as ctx:
        ctx.prec = p + 32
        ctx.rounding = ROUND_HALF_UP
        y = x
        factor = 1
        # Halbwinkel-Identität: atan(x) = 2 * atan(x / (1 + sqrt(1+x²)))
        for _ in range(10):
            if y <= Decimal("0.05"):
                break
            y2 = y * y
            root = (Decimal(1) + y2).sqrt()
            y = y / (Decimal(1) + root)
            factor *= 2
        taylor = _atan_taylor(y, p)
        with localcontext() as inner:
            inner.prec = p + 32
            inner.rounding = ROUND_HALF_UP
            return Decimal(factor) * taylor


def _atan_rad(x: Decimal, p: int) -> Decimal:
    """atan(x) in Radiant, definiert für alle endlichen x."""
    if x.is_zero():
        return Decimal(0)
    if x < 0:
        return _atan_rad(-x, p).copy_negate()
    pi = pi_decimal(p + 48)
    with localcontext() as ctx:
        ctx.prec = p + 48
        ctx.rounding = ROUND_HALF_UP
        if x > 1:
            inv = Decimal(1) / x
            return pi / Decimal(2) - _atan_unit(inv, p)
        return _atan_unit(x, p)


def _asin_rad(x: Decimal, p: int) -> Decimal:
    if x < -1 or x > 1:
        raise CalcError("sin⁻¹ ist nur für Werte zwischen −1 und 1 definiert.")
    if abs(x) == 1:
        with localcontext() as ctx:
            ctx.prec = p + 48
            ctx.rounding = ROUND_HALF_UP
            pi = pi_decimal(p + 48)
            return Decimal(1).copy_sign(x) * pi / Decimal(2)
    with localcontext() as ctx:
        ctx.prec = p + 48
        ctx.rounding = ROUND_HALF_UP
        one_minus = Decimal(1) - x * x
        if one_minus <= 0:
            # Rundungsrand: praktisch ±1.
            return Decimal(1).copy_sign(x) * pi_decimal(p + 48) / Decimal(2)
        root = one_minus.sqrt()
        ratio = x / root
        return _atan_rad(ratio, p)


def _acos_rad(x: Decimal, p: int) -> Decimal:
    if x < -1 or x > 1:
        raise CalcError("cos⁻¹ ist nur für Werte zwischen −1 und 1 definiert.")
    with localcontext() as ctx:
        ctx.prec = p + 48
        ctx.rounding = ROUND_HALF_UP
        pi = pi_decimal(p + 48)
        return pi / Decimal(2) - _asin_rad(x, p)


def _from_radians(rad: Decimal, angle_mode: str, decimals: int) -> Decimal:
    if angle_mode == "RAD":
        return rad
    target_dp = _target_dp(decimals)
    p = target_dp + 32
    pi = pi_decimal(p + 48)
    with localcontext() as ctx:
        ctx.prec = p + 16
        ctx.rounding = ROUND_HALF_UP
        if angle_mode == "DEG":
            return rad * Decimal(180) / pi
        return rad * Decimal(200) / pi


def _sinh(x: Decimal, decimals: int) -> Decimal:
    abs_x = abs(x)
    e_pos = _exp_func(abs_x, decimals)
    with localcontext() as ctx:
        ctx.prec = max(64, len(e_pos.as_tuple().digits) + 24)
        ctx.rounding = ROUND_HALF_UP
        e_neg = Decimal(1) / e_pos
        sinh_abs = (e_pos - e_neg) / Decimal(2)
    if x < 0:
        return sinh_abs.copy_negate()
    return sinh_abs


def _cosh(x: Decimal, decimals: int) -> Decimal:
    e_pos = _exp_func(abs(x), decimals)
    with localcontext() as ctx:
        ctx.prec = max(64, len(e_pos.as_tuple().digits) + 24)
        ctx.rounding = ROUND_HALF_UP
        e_neg = Decimal(1) / e_pos
        return (e_pos + e_neg) / Decimal(2)


def _tanh(x: Decimal, decimals: int) -> Decimal:
    if x.is_zero():
        return Decimal(0)
    negative = x < 0
    ax = abs(x)
    # (e^(2x) - 1)/(e^(2x) + 1) ist auch für große x numerisch freundlich.
    e2 = _exp_func(Decimal(2) * ax, decimals)
    with localcontext() as ctx:
        target_dp = _target_dp(decimals)
        ctx.prec = max(target_dp + 80, 96)
        ctx.rounding = ROUND_HALF_UP
        val = (e2 - Decimal(1)) / (e2 + Decimal(1))
    if negative:
        return val.copy_negate()
    return val


def _asinh(x: Decimal, decimals: int) -> Decimal:
    negative = x < 0
    ax = abs(x)
    if ax.is_zero():
        return Decimal(0)
    target_dp = _target_dp(decimals)
    prec = _check_precision(_prec_for_exp(target_dp, _adjusted(ax) * 2 + 16, extra=24))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        root = (ax * ax + Decimal(1)).sqrt()
        val = (ax + root).ln()
    if negative:
        return val.copy_negate()
    return val


def _acosh(x: Decimal, decimals: int) -> Decimal:
    if x < 1:
        raise CalcError("cosh⁻¹ ist nur für Werte ab 1 definiert.")
    if x == 1:
        return Decimal(0)
    target_dp = _target_dp(decimals)
    prec = _check_precision(_prec_for_exp(target_dp, _adjusted(x) * 2 + 16, extra=24))
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        root = (x * x - Decimal(1)).sqrt()
        return (x + root).ln()


def _atanh(x: Decimal, decimals: int) -> Decimal:
    if x <= -1 or x >= 1:
        raise CalcError("tanh⁻¹ ist nur für Werte zwischen −1 und 1 (exklusiv) definiert.")
    if x.is_zero():
        return Decimal(0)
    target_dp = _target_dp(decimals)
    with localcontext() as ctx:
        ctx.prec = max(target_dp + 80, 96)
        ctx.rounding = ROUND_HALF_UP
        quotient = (Decimal(1) + x) / (Decimal(1) - x)
        return quotient.ln() / Decimal(2)


# ---------------------------------------------------------------------------
# Unäre und binäre Operationen
# ---------------------------------------------------------------------------

def _apply_unary(func: str, x: Decimal, decimals: int, angle_mode: str) -> Decimal:
    target_dp = _target_dp(decimals)

    if func == "neg":
        return -x
    if func == "abs":
        return abs(x)
    if func == "sign":
        if x > 0:
            return Decimal(1)
        if x < 0:
            return Decimal(-1)
        return Decimal(0)
    if func == "floor":
        return x.to_integral_value(rounding=ROUND_FLOOR)
    if func == "ceil":
        return x.to_integral_value(rounding=ROUND_CEILING)
    if func == "trunc":
        return x.to_integral_value(rounding=ROUND_DOWN)
    if func == "round":
        return x.to_integral_value(rounding=ROUND_HALF_UP)

    if func == "square":
        return _mul(x, x, decimals)
    if func == "reciprocal":
        return _div(Decimal(1), x, decimals)
    if func == "sqrt":
        return _sqrt_func(x, decimals)
    if func == "factorial":
        return _factorial(x, decimals)
    if func == "exp":
        return _exp_func(x, decimals)
    if func == "pow10":
        return _pow10_func(x, decimals)
    if func == "log10":
        return _log10_func(x, decimals)
    if func == "ln":
        return _ln_func(x, decimals)

    if func == "sin":
        return _sin(x, angle_mode, decimals)
    if func == "cos":
        return _cos(x, angle_mode, decimals)
    if func == "tan":
        return _tan(x, angle_mode, decimals)
    if func in ("asin", "acos", "atan"):
        p = target_dp + 32
        if func == "asin":
            rad = _asin_rad(x, p)
        elif func == "acos":
            rad = _acos_rad(x, p)
        else:
            rad = _atan_rad(x, p)
        return _from_radians(rad, angle_mode, decimals)

    if func == "sinh":
        return _sinh(x, decimals)
    if func == "cosh":
        return _cosh(x, decimals)
    if func == "tanh":
        return _tanh(x, decimals)
    if func == "asinh":
        return _asinh(x, decimals)
    if func == "acosh":
        return _acosh(x, decimals)
    if func == "atanh":
        return _atanh(x, decimals)

    raise CalcError(f"Unbekannte Funktion: {func}")


def _apply_binary(op: str, left: Decimal, right: Decimal, decimals: int) -> Decimal:
    if op == "+":
        return _add_sub(left, right, decimals, subtract=False)
    if op == "-":
        return _add_sub(left, right, decimals, subtract=True)
    if op == "*":
        return _mul(left, right, decimals)
    if op == "/":
        return _div(left, right, decimals)
    if op == "mod":
        return _mod(left, right, decimals)
    if op == "^":
        return _pow(left, right, decimals)
    raise CalcError(f"Unbekannter Operator: {op}")


def eval_node(node: Node, decimals: int = DEFAULT_DECIMALS, angle_mode: str = "DEG") -> Decimal:
    """Wertet einen Ausdrucksknoten mit der aktuellen Präzisionseinstellung aus."""
    if isinstance(node, ValueNode):
        return node.value
    if isinstance(node, ConstantNode):
        target_dp = _target_dp(decimals)
        if node.name == "pi":
            return pi_decimal(target_dp + 16)
        if node.name == "e":
            return e_decimal(target_dp + 16)
        raise CalcError(f"Unbekannte Konstante: {node.name}")
    if isinstance(node, NegNode):
        return -eval_node(node.operand, decimals, angle_mode)
    if isinstance(node, UnaryNode):
        val = eval_node(node.operand, decimals, angle_mode)
        return _apply_unary(node.func, val, decimals, angle_mode)
    if isinstance(node, GroupNode):
        return eval_node(node.inner, decimals, angle_mode)
    if isinstance(node, BinaryNode):
        left = eval_node(node.left, decimals, angle_mode)
        right = eval_node(node.right, decimals, angle_mode)
        return _apply_binary(node.op, left, right, decimals)
    raise CalcError("Ungültiger Ausdruck.")


# ---------------------------------------------------------------------------
# Parser: Tokenliste -> Ausdrucksbaum
# ---------------------------------------------------------------------------

class _Parser:
    def __init__(self, tokens: Iterable[Any]):
        self.tokens = list(tokens)
        self.pos = 0

    def peek(self) -> Any:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def next(self) -> Any:
        tok = self.peek()
        if tok is None:
            raise CalcError("Unvollständiger Ausdruck.")
        self.pos += 1
        return tok

    def parse(self) -> Node:
        if not self.tokens:
            raise CalcError("Ausdruck ist leer.")
        node = self.parse_sum()
        if self.pos < len(self.tokens):
            raise CalcError("Ungültiger Ausdruck.")
        return node

    def parse_sum(self) -> Node:
        node = self.parse_term()
        while isinstance(self.peek(), str) and self.peek() in ("+", "-"):
            op = self.next()
            right = self.parse_term()
            node = BinaryNode(op, node, right)
        return node

    def parse_term(self) -> Node:
        node = self.parse_power()
        while isinstance(self.peek(), str) and self.peek() in ("*", "/", "mod"):
            op = self.next()
            right = self.parse_power()
            node = BinaryNode(op, node, right)
        return node

    def parse_power(self) -> Node:
        node = self.parse_primary()
        if self.peek() == "^":
            self.next()
            right = self.parse_power()
            node = BinaryNode("^", node, right)
        return node

    def parse_primary(self) -> Node:
        tok = self.peek()
        if tok is None:
            raise CalcError("Unvollständiger Ausdruck.")
        if isinstance(tok, str) and tok == "(":
            self.next()
            # In der Tokenliste gibt es keine ')' Marken: offene Klammern werden
            # am Ende des Ausdrucks automatisch geschlossen.
            inner = self.parse_sum()
            return GroupNode(inner)
        if isinstance(tok, (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode)):
            self.next()
            return tok
        raise CalcError("Unvollständiger Ausdruck.")


def parse_tokens_to_ast(tokens: Iterable[Any]) -> Node:
    return _Parser(tokens).parse()


# ---------------------------------------------------------------------------
# Anzeigeformatierung
# ---------------------------------------------------------------------------

def _quantum(decimals: int) -> Decimal:
    if decimals <= 0:
        return Decimal(1)
    return Decimal(f"1e-{decimals}")


def _trim_fixed_string(s: str) -> str:
    if "." in s:
        s = s.rstrip("0")
        if s.endswith("."):
            s = s[:-1]
    return s


def _format_fixed(value: Decimal, decimals: int) -> str:
    if value.is_zero():
        return "0"
    if not value.is_finite():
        return str(value)

    int_digits = max(1, value.adjusted() + 1) if value.adjusted() >= 0 else 1
    prec = max(64, int_digits + decimals + 24)
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        try:
            q = value.quantize(_quantum(decimals), rounding=ROUND_HALF_UP)
        except DecimalException as exc:
            raise CalcError(f"Anzeigefehler: {exc}") from exc
        if q.is_zero():
            q = Decimal(0)
        s = format(q, "f")
    s = _trim_fixed_string(s)
    return s.replace(".", ",")


def _format_scientific(value: Decimal, decimals: int) -> str:
    if value.is_zero():
        return "0"
    if not value.is_finite():
        return str(value)

    exponent = value.adjusted()
    prec = max(64, len(value.as_tuple().digits) + decimals + 32)
    with localcontext() as ctx:
        ctx.prec = prec
        ctx.rounding = ROUND_HALF_UP
        mantissa = value.scaleb(-exponent)
        try:
            q = mantissa.quantize(_quantum(decimals), rounding=ROUND_HALF_UP)
        except DecimalException as exc:
            raise CalcError(f"Anzeigefehler: {exc}") from exc
        if abs(q) >= Decimal(10):
            q = q.scaleb(-1)
            exponent += 1
        s_mant = format(q, "f")
    s_mant = _trim_fixed_string(s_mant)
    mant_text = s_mant.replace(".", ",")
    return f"{mant_text}e{exponent:+d}"


def format_decimal(value: Decimal, decimals: int = DEFAULT_DECIMALS, scientific: bool = False) -> str:
    """Formatiert eine Zahl deutsch (Komma) mit den eingestellten Stellen."""
    if scientific:
        return _format_scientific(value, decimals)
    return _format_fixed(value, decimals)


def display_raw(raw: str) -> str:
    """Zeigt eine im Eingabetext gehaltene Zahl mit Komma an."""
    return raw.replace(".", ",")


# ---------------------------------------------------------------------------
# Eingabemodell / Zustand des Taschenrechners
# ---------------------------------------------------------------------------

@dataclass
class HistoryEntry:
    ast: Node
    timestamp: float = 0.0


class CalculatorModel:
    """Reine Zustands- und Rechenlogik, ohne GUI-Abhängigkeiten."""

    def __init__(
        self,
        decimals: int = DEFAULT_DECIMALS,
        angle_mode: str = "DEG",
        scientific: bool = False,
    ) -> None:
        self.decimals = max(MIN_DECIMALS, min(MAX_DECIMALS, int(decimals)))
        self.angle_mode = angle_mode if angle_mode in ANGLE_MODES else "DEG"
        self.scientific = bool(scientific)
        self.second_mode = False

        self.tokens: list[Any] = []
        self.current_text: Optional[str] = "0"
        self.expression_override: Optional[str] = None
        self.error_message: Optional[str] = None

        self.last_ast: Optional[Node] = None
        self.last_result: Optional[Decimal] = None
        self.repeat_op: Optional[str] = None
        self.repeat_operand: Optional[Node] = None
        self.repeat_valid = False
        self._repeat_ready = False
        self._result_token_from_last_ast = False

        self.memory_node: Optional[Node] = None
        self.history: list[HistoryEntry] = []

    # -- Zustands-Hilfen ---------------------------------------------------

    def _clear_error(self) -> None:
        self.error_message = None

    def _invalidate_repeat(self) -> None:
        self.repeat_valid = False
        self._repeat_ready = False

    def _set_error(self, text: str) -> None:
        self.error_message = text if text.startswith("Fehler:") else f"Fehler: {text}"

    def _finalize_current(self) -> Optional[ValueNode]:
        if self.current_text is None:
            return None
        raw = self.current_text
        try:
            value = Decimal(raw)
        except Exception as exc:
            raise CalcError(f"Ungültige Zahl: {raw}") from exc
        label = display_raw(raw)
        node = ValueNode(value, label)
        self.tokens.append(node)
        self.current_text = None
        return node

    def _replace_active_operand(self, node: Node) -> None:
        if self.current_text is not None:
            self.current_text = None
            self.tokens.append(node)
        elif self.tokens and isinstance(self.tokens[-1], (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode)):
            self.tokens[-1] = node
        else:
            self.tokens.append(node)

    def _current_display_node(self) -> Optional[Node]:
        if self.current_text is not None:
            try:
                return ValueNode(Decimal(self.current_text), display_raw(self.current_text))
            except Exception:
                return None
        for tok in reversed(self.tokens):
            if isinstance(tok, (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode)):
                return tok
        return None

    # -- Eingaben ----------------------------------------------------------

    def input_digit(self, digit: str) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        if digit not in "0123456789":
            return

        if self.current_text is not None:
            raw = self.current_text
            # Führende Null bei neuer Eingabe ersetzen (0 bleibt 0).
            if raw in ("0", "-0"):
                if digit == "0":
                    return
                raw = ("-" if raw.startswith("-") else "") + digit
                self.current_text = raw
                return

            if "." in raw:
                frac = raw.split(".", 1)[1]
                if len(frac) >= self.decimals:
                    return
            if len(raw.replace(".", "").replace("-", "")) >= MAX_INPUT_DIGITS:
                return
            self.current_text = raw + digit
            return

        # Neues Argument: eventuell ein vorhandenes Ergebnis/Argument ersetzen.
        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            self.tokens.pop()
        self.current_text = digit

    def input_decimal(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        if self.decimals <= 0:
            return
        if self.current_text is not None:
            if "." not in self.current_text:
                self.current_text += "."
            return
        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            self.tokens.pop()
        self.current_text = "0."

    def toggle_sign(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        if self.current_text is not None:
            if self.current_text.startswith("-"):
                self.current_text = self.current_text[1:]
            else:
                self.current_text = "-" + self.current_text
            return

        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            last = self.tokens[-1]
            if isinstance(last, NegNode):
                self.tokens[-1] = last.operand
            else:
                self.tokens[-1] = NegNode(last)
            return

        self.current_text = "-0"

    def input_operator(self, op: str) -> None:
        if op not in OPERATORS:
            return
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        if self.current_text is not None:
            self._finalize_current()

        if self.tokens and isinstance(self.tokens[-1], str) and self.tokens[-1] in OPERATORS:
            self.tokens[-1] = op
            self.current_text = None
            return

        if not self.tokens:
            self.tokens.append(ValueNode(Decimal(0), "0"))
        elif isinstance(self.tokens[-1], str) and self.tokens[-1] == "(":
            # Operator direkt nach '(': mit 0 als erstem Argument beginnen.
            self.tokens.append(ValueNode(Decimal(0), "0"))

        self.tokens.append(op)
        self.current_text = None

    def open_paren(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        raw = self.current_text
        if raw is not None:
            is_zero = raw in ("0", "-0")
            preceded_by_open = bool(self.tokens) and (
                isinstance(self.tokens[-1], str)
                and (self.tokens[-1] == "(" or self.tokens[-1] in OPERATORS)
            )
            if is_zero and (not self.tokens or preceded_by_open):
                self.current_text = None
                self.tokens.append("(")
                return
            self._finalize_current()

        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            self.tokens.append("*")
        self.tokens.append("(")
        self.current_text = None

    def close_paren(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        if "(" not in self.tokens:
            self._set_error("Keine passende öffnende Klammer.")
            return

        if self.current_text is not None:
            try:
                self._finalize_current()
            except CalcError as exc:
                self._set_error(str(exc))
                return

        idx = max(i for i, tok in enumerate(self.tokens) if tok == "(")
        segment = self.tokens[idx + 1 :]
        if not segment:
            self._set_error("Leere Klammer.")
            return
        try:
            inner = parse_tokens_to_ast(segment)
        except CalcError as exc:
            self._set_error(str(exc))
            return
        self.tokens[idx:] = [GroupNode(inner)]
        self.current_text = None

    def apply_unary(self, func: str) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False

        operand: Optional[Node] = None
        if self.current_text is not None:
            try:
                operand = self._finalize_current()
            except CalcError as exc:
                self._set_error(str(exc))
                return
        elif self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            operand = self.tokens[-1]
        else:
            operand = ValueNode(Decimal(0), "0")
            self.tokens.append(operand)

        node = UnaryNode(func, operand)
        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            self.tokens[-1] = node
        else:
            self.tokens.append(node)
        self.current_text = None

    def insert_constant(self, name: str) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False
        node = ConstantNode(name)
        self._replace_active_operand(node)

    # -- Speicher ----------------------------------------------------------

    def has_memory(self) -> bool:
        return self.memory_node is not None

    def memory_store(self) -> None:
        self._clear_error()
        self._invalidate_repeat()
        node = self._current_display_node()
        if node is None:
            node = ValueNode(Decimal(0), "0")
        self.memory_node = node

    def memory_clear(self) -> None:
        self._clear_error()
        self.memory_node = None

    def _memory_addend_node(self) -> Node:
        node = self._current_display_node()
        return node if node is not None else ValueNode(Decimal(0), "0")

    def memory_add(self) -> None:
        self._clear_error()
        self._invalidate_repeat()
        current = self._memory_addend_node()
        if self.memory_node is None:
            self.memory_node = current
        else:
            self.memory_node = BinaryNode("+", self.memory_node, current)

    def memory_subtract(self) -> None:
        self._clear_error()
        self._invalidate_repeat()
        current = self._memory_addend_node()
        if self.memory_node is None:
            self.memory_node = NegNode(current)
        else:
            self.memory_node = BinaryNode("-", self.memory_node, current)

    def memory_recall(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._invalidate_repeat()
        self._result_token_from_last_ast = False
        if self.memory_node is not None:
            self._replace_active_operand(self.memory_node)

    def memory_value_text(self) -> str:
        if self.memory_node is None:
            return ""
        try:
            val = eval_node(self.memory_node, self.decimals, self.angle_mode)
            return format_decimal(val, self.decimals, self.scientific)
        except CalcError as exc:
            return f"Fehler: {exc}"

    # -- Rechnen / Abbruch -------------------------------------------------

    def equals(self) -> None:
        repeat_ready = self._repeat_ready
        self._clear_error()
        self._repeat_ready = False
        self._result_token_from_last_ast = False

        # Wiederholtes '=' führt die letzte zweistellige Operation erneut aus.
        if (
            repeat_ready
            and self.current_text is None
            and len(self.tokens) == 1
            and isinstance(self.tokens[0], ValueNode)
            and self.repeat_op is not None
            and self.repeat_operand is not None
        ):
            left_node = self.tokens[0]
            ast = BinaryNode(self.repeat_op, left_node, self.repeat_operand)
            self.expression_override = ast.label + " ="
            try:
                result = eval_node(ast, self.decimals, self.angle_mode)
            except CalcError as exc:
                self._set_error(str(exc))
                self.last_ast = ast
                self.last_result = None
                self._repeat_ready = False
                return
            self.tokens = [ValueNode(result, format_decimal(result, self.decimals, self.scientific))]
            self.current_text = None
            self.last_ast = ast
            self.last_result = result
            self._result_token_from_last_ast = True
            self.history.append(HistoryEntry(ast, time.time()))
            self._repeat_ready = True
            return

        if self.current_text is not None:
            try:
                self._finalize_current()
            except CalcError as exc:
                self._set_error(str(exc))
                return

        if not self.tokens:
            self.tokens.append(ValueNode(Decimal(0), "0"))

        # Ein trailing-Operator wird wie bei klassischen Rechnern mit dem letzten
        # Operanden als zweitem Argument abgeschlossen.
        if isinstance(self.tokens[-1], str) and self.tokens[-1] in OPERATORS:
            previous_node = None
            for tok in reversed(self.tokens[:-1]):
                if isinstance(
                    tok,
                    (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
                ):
                    previous_node = tok
                    break
            if previous_node is None:
                self._set_error("Unvollständiger Ausdruck.")
                return
            self.tokens.append(previous_node)

        try:
            ast = parse_tokens_to_ast(self.tokens)
        except CalcError as exc:
            self._set_error(str(exc))
            return

        self.expression_override = ast.label + " ="
        try:
            result = eval_node(ast, self.decimals, self.angle_mode)
        except CalcError as exc:
            self._set_error(str(exc))
            self.last_ast = ast
            self.last_result = None
            return

        self.tokens = [ValueNode(result, format_decimal(result, self.decimals, self.scientific))]
        self.current_text = None
        self.last_ast = ast
        self.last_result = result
        self._result_token_from_last_ast = True
        self.history.append(HistoryEntry(ast, time.time()))

        if isinstance(ast, BinaryNode):
            self.repeat_op = ast.op
            self.repeat_operand = ast.right
            self._repeat_ready = True
        else:
            self.repeat_op = None
            self.repeat_operand = None
            self._repeat_ready = False

    def clear(self) -> None:
        self._clear_error()
        self.tokens = []
        self.current_text = "0"
        self.expression_override = None
        self.last_ast = None
        self.last_result = None
        self.repeat_op = None
        self.repeat_operand = None
        self._repeat_ready = False
        self._result_token_from_last_ast = False

    def clear_entry(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._repeat_ready = False
        self._result_token_from_last_ast = False

        if self.current_text is not None:
            self.current_text = "0"
            return

        if self.tokens and isinstance(
            self.tokens[-1],
            (ValueNode, ConstantNode, NegNode, UnaryNode, GroupNode, BinaryNode),
        ):
            self.tokens[-1] = ValueNode(Decimal(0), "0")
        else:
            self.current_text = "0"

    def backspace(self) -> None:
        self._clear_error()
        self.expression_override = None
        self._repeat_ready = False
        self._result_token_from_last_ast = False

        if self.current_text is not None:
            raw = self.current_text
            if len(raw) <= 1:
                raw = "0"
            else:
                raw = raw[:-1]
                if raw in ("", "-"):
                    raw = "0"
            self.current_text = raw
            return

        if self.tokens and isinstance(self.tokens[-1], ValueNode):
            node = self.tokens[-1]
            raw = node.label.replace(",", ".")
            if "e" in raw or "E" in raw:
                return
            self.tokens.pop()
            if len(raw) <= 1:
                raw = "0"
            else:
                raw = raw[:-1]
                if raw in ("", "-"):
                    raw = "0"
            self.current_text = raw

    # -- Einstellungen ----------------------------------------------------

    def set_decimals(self, decimals: int) -> None:
        decimals = int(decimals)
        if decimals < MIN_DECIMALS or decimals > MAX_DECIMALS:
            raise CalcError(f"Genauigkeit muss zwischen {MIN_DECIMALS} und {MAX_DECIMALS} liegen.")
        self.decimals = decimals
        self._clear_error()
        self._refresh_computed_result_token()

    def set_angle_mode(self, mode: str) -> None:
        if mode not in ANGLE_MODES:
            return
        self.angle_mode = mode
        self._clear_error()
        self._refresh_computed_result_token()

    def cycle_angle_mode(self) -> None:
        idx = ANGLE_MODES.index(self.angle_mode)
        self.set_angle_mode(ANGLE_MODES[(idx + 1) % len(ANGLE_MODES)])

    def set_scientific(self, scientific: bool) -> None:
        self.scientific = bool(scientific)
        self._clear_error()
        self._refresh_computed_result_token()

    def toggle_scientific(self) -> None:
        self.set_scientific(not self.scientific)

    def toggle_second(self) -> None:
        self.second_mode = not self.second_mode

    def _refresh_computed_result_token(self) -> None:
        """Rechnet das letzte Ergebnis mit der neuen Einstellung neu, wenn es
        noch als einzelner Ergebnistoken in der Eingabe steht."""
        if (
            self._result_token_from_last_ast
            and self.last_ast is not None
            and len(self.tokens) >= 1
            and isinstance(self.tokens[0], ValueNode)
            and self.current_text is None
        ):
            try:
                result = eval_node(self.last_ast, self.decimals, self.angle_mode)
            except CalcError as exc:
                self._set_error(str(exc))
                self.last_result = None
                return
            self.tokens[0] = ValueNode(
                result,
                format_decimal(result, self.decimals, self.scientific),
            )
            self.last_result = result

    # -- Anzeige ----------------------------------------------------------

    def main_display_text(self) -> str:
        if self.error_message is not None:
            return self.error_message

        if self.current_text is not None:
            return display_raw(self.current_text)

        node = self._current_display_node()
        if node is None:
            return "0"
        try:
            value = eval_node(node, self.decimals, self.angle_mode)
            return format_decimal(value, self.decimals, self.scientific)
        except CalcError as exc:
            self._set_error(str(exc))
            return self.error_message or f"Fehler: {exc}"

    def expression_text(self) -> str:
        if self.expression_override is not None:
            return self.expression_override

        if not self.tokens and self.current_text is not None:
            # Beim einfachen Tippen der ersten Zahl bleibt die kleine
            # Ausdruckszeile leer, wie in der Windows-App.
            return ""

        text = ""
        for tok in self.tokens:
            if tok == "(":
                if text and not text.endswith(" ") and not text.endswith("("):
                    text += " "
                text += "("
            elif isinstance(tok, str) and tok in OPERATORS:
                if text and not text.endswith(" "):
                    text += " "
                text += OP_DISPLAY.get(tok, tok)
                text += " "
            else:
                label = tok.label
                if text and not text.endswith(" ") and not text.endswith("("):
                    text += " "
                text += label

        if self.current_text is not None:
            raw = display_raw(self.current_text)
            if text and not text.endswith(" ") and not text.endswith("("):
                text += " "
            text += raw
        return text

    def has_error(self) -> bool:
        return self.error_message is not None

    def copy_display_text(self) -> str:
        return self.main_display_text()

    def history_entries(self) -> list[HistoryEntry]:
        return list(self.history)

    def clear_history(self) -> None:
        self.history.clear()

    def format_history_entry(self, entry: HistoryEntry) -> tuple[str, str]:
        expression = entry.ast.label + " ="
        try:
            result = eval_node(entry.ast, self.decimals, self.angle_mode)
            result_text = format_decimal(result, self.decimals, self.scientific)
        except CalcError as exc:
            result_text = f"Fehler: {exc}"
        return expression, result_text


__all__ = [
    "ANGLE_MODES",
    "CalcError",
    "CalculatorModel",
    "DEFAULT_DECIMALS",
    "HistoryEntry",
    "MAX_DECIMALS",
    "MIN_DECIMALS",
    "Node",
    "format_decimal",
    "parse_tokens_to_ast",
    "eval_node",
    "pi_decimal",
    "e_decimal",
]
