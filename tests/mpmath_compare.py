"""Vergleicht die Decimal-Engine mit mpmath auf D Nachkommastellen.

Aufruf (aus dem Projektordner):
    python tests/mpmath_compare.py [D=200]

mpmath wird nur für diesen Vergleich benötigt (nicht für die App).
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path
from typing import Callable, Iterable

import mpmath as mp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import calc_engine as ce

NSTR_DIGITS = 700

KNOWN = {
    "pi": mp.pi,
    "e": mp.e,
}


def V(text: str) -> ce.ValueNode:
    return ce.ValueNode(Decimal(text), text.replace(".", ","))


def raw_text(text: str) -> str:
    return text.replace(".", ",")


def reference_text(value: mp.mpf, decimals: int) -> str:
    # mp.nstr liefert genügend signifikante Stellen; danach wird mit derselben
    # Formatierung wie in der App auf die gewünschten Stellen gerundet.
    digits = NSTR_DIGITS
    min_fixed = -max(600, decimals + 600)
    max_fixed = max(700, decimals + 200)
    s = mp.nstr(value, digits, strip_zeros=False, min_fixed=min_fixed, max_fixed=max_fixed)
    d = Decimal(s)
    return ce.format_decimal(d, decimals)


def angle_to_rad(value: mp.mpf, mode: str) -> mp.mpf:
    if mode == "DEG":
        return value * mp.pi / 180
    if mode == "GRAD":
        return value * mp.pi / 200
    return value


def rad_to_angle(value: mp.mpf, mode: str) -> mp.mpf:
    if mode == "DEG":
        return value * 180 / mp.pi
    if mode == "GRAD":
        return value * 200 / mp.pi
    return value


def mp_unary(func: str, mode: str) -> Callable[[mp.mpf], mp.mpf]:
    if func == "sqrt":
        return mp.sqrt
    if func == "square":
        return lambda x: x * x
    if func == "reciprocal":
        return lambda x: mp.mpf(1) / x
    if func == "abs":
        return mp.fabs
    if func == "factorial":
        return lambda x: mp.factorial(int(x))
    if func == "exp":
        return mp.exp
    if func == "pow10":
        return lambda x: mp.power(10, x)
    if func == "log10":
        return mp.log10
    if func == "ln":
        return mp.log
    if func == "sin":
        return lambda x: mp.sin(angle_to_rad(x, mode))
    if func == "cos":
        return lambda x: mp.cos(angle_to_rad(x, mode))
    if func == "tan":
        return lambda x: mp.tan(angle_to_rad(x, mode))
    if func == "asin":
        return lambda x: rad_to_angle(mp.asin(x), mode)
    if func == "acos":
        return lambda x: rad_to_angle(mp.acos(x), mode)
    if func == "atan":
        return lambda x: rad_to_angle(mp.atan(x), mode)
    if func == "sinh":
        return mp.sinh
    if func == "cosh":
        return mp.cosh
    if func == "tanh":
        return mp.tanh
    if func == "asinh":
        return mp.asinh
    if func == "acosh":
        return mp.acosh
    if func == "atanh":
        return mp.atanh
    if func == "floor":
        return mp.floor
    if func == "ceil":
        return mp.ceil
    if func == "round":
        return lambda x: mp.floor(x + mp.mpf("0.5")) if x >= 0 else mp.ceil(x - mp.mpf("0.5"))
    if func == "trunc":
        return lambda x: mp.floor(x) if x >= 0 else mp.ceil(x)
    if func == "sign":
        return lambda x: mp.mpf(1) if x > 0 else (mp.mpf(-1) if x < 0 else mp.mpf(0))
    raise KeyError(func)


def mp_trunc(value: mp.mpf) -> mp.mpf:
    return mp.floor(value) if value >= 0 else mp.ceil(value)


def mp_binary(op: str) -> Callable[[mp.mpf, mp.mpf], mp.mpf]:
    if op == "+":
        return lambda a, b: a + b
    if op == "-":
        return lambda a, b: a - b
    if op == "*":
        return lambda a, b: a * b
    if op == "/":
        return lambda a, b: a / b
    if op == "mod":
        # Decimal '%' (und C++/Windows-fmod) liefert den Rest mit dem Vorzeichen
        # des Dividenden; mpmaths fmod/Python-Modulo liefert das Divisor-Vorzeichen.
        return lambda a, b: a - mp_trunc(a / b) * b
    if op == "^":
        return mp.power
    raise KeyError(op)


def compare_unary(
    results: list[tuple[str, str, str]],
    decimals: int,
    name: str,
    mode: str,
    func: str,
    input_text: str,
    ref_func: Callable[[mp.mpf], mp.mpf] | None = None,
) -> None:
    x = Decimal(input_text)
    node = ce.UnaryNode(func, V(input_text))
    try:
        got_val = ce.eval_node(node, decimals, mode)
        got = ce.format_decimal(got_val, decimals)
    except ce.CalcError as exc:
        got = f"FEHLER: {exc}"
    mx = mp.mpf(input_text)
    rf = ref_func or mp_unary(func, mode)
    ref_val = rf(mx)
    ref = reference_text(ref_val, decimals)
    if got != ref:
        results.append((f"{name} [{mode}]", got, ref))


def compare_binary(
    results: list[tuple[str, str, str]],
    decimals: int,
    name: str,
    mode: str,
    op: str,
    left_text: str,
    right_text: str,
) -> None:
    node = ce.BinaryNode(op, V(left_text), V(right_text))
    try:
        got_val = ce.eval_node(node, decimals, mode)
        got = ce.format_decimal(got_val, decimals)
    except ce.CalcError as exc:
        got = f"FEHLER: {exc}"
    ref_val = mp_binary(op)(mp.mpf(left_text), mp.mpf(right_text))
    ref = reference_text(ref_val, decimals)
    if got != ref:
        results.append((f"{name} [{mode}]", got, ref))


def compare_constant(results: list[tuple[str, str, str]], decimals: int, name: str, mode: str, cname: str) -> None:
    node = ce.ConstantNode(cname)
    got = ce.format_decimal(ce.eval_node(node, decimals, mode), decimals)
    ref = reference_text(KNOWN[cname], decimals)
    if got != ref:
        results.append((f"{name} [{mode}]", got, ref))


def compare_expression(results: list[tuple[str, str, str]], decimals: int, name: str, mode: str, node: ce.Node, ref_value: mp.mpf) -> None:
    got = ce.format_decimal(ce.eval_node(node, decimals, mode), decimals)
    ref = reference_text(ref_value, decimals)
    if got != ref:
        results.append((f"{name} [{mode}]", got, ref))


def shorten(text: str, limit: int = 56) -> str:
    if len(text) <= limit:
        return text
    return text[:limit - 16] + "…" + text[-14:]


def run(decimals: int = 200) -> int:
    global NSTR_DIGITS
    NSTR_DIGITS = max(700, decimals + 500)
    mp.mp.dps = max(900, decimals + 700)
    results: list[tuple[str, str, str]] = []

    # Konstanten und Grundrechnungen
    for mode in ("DEG", "RAD", "GRAD"):
        compare_constant(results, decimals, "π", mode, "pi")
        compare_constant(results, decimals, "e", mode, "e")
    for a, b in [
        ("1", "3"), ("2", "3"), ("1", "7"), ("2", "7"), ("123456789", "987654321"),
        ("123456789.123456789", "987654321.987654321"),
        ("0.000000000123456789", "123456789.987654321"),
        ("999999999999999999999999999999", "7"),
    ]:
        for op in ("+", "-", "*", "/", "mod"):
            compare_binary(results, decimals, f"{a} {op} {b}", "DEG", op, a, b)

    # Kombinierte nichttriviale Ausdrücke
    expr1 = ce.BinaryNode(
        "*",
        ce.BinaryNode("+", ce.BinaryNode("/", V("1"), V("7")), ce.BinaryNode("/", V("2"), V("3"))),
        ce.UnaryNode("sqrt", V("2")),
    )
    ref1 = (mp.mpf(1) / 7 + mp.mpf(2) / 3) * mp.sqrt(2)
    compare_expression(results, decimals, "(1/7 + 2/3) * √2", "DEG", expr1, ref1)

    expr2 = ce.UnaryNode(
        "exp",
        ce.BinaryNode(
            "+",
            ce.BinaryNode("*", V("3.123456789"), ce.UnaryNode("ln", V("2.718281828459045"))),
            ce.UnaryNode("sin", V("123.456")),
        ),
    )
    ref2 = mp.exp(mp.mpf("3.123456789") * mp.log(mp.mpf("2.718281828459045")) + mp.sin(angle_to_rad(mp.mpf("123.456"), "DEG")))
    compare_expression(results, decimals, "exp(3.123…·ln(e) + sin(123.456°))", "DEG", expr2, ref2)

    # Unäre Funktionen mit unterschiedlichen Eingaben/Winkelmodi
    unary_cases = [
        ("sqrt", "2", "DEG"), ("sqrt", "123456789.987654321", "DEG"),
        ("sqrt", "0.000000000000000000000000000000000000000001", "DEG"),
        ("square", "123456789.987654321", "DEG"),
        ("square", "-0.000000000123456789", "DEG"),
        ("reciprocal", "7.123456789", "DEG"),
        ("reciprocal", "0.000000000000000000000123456789", "DEG"),
        ("abs", "-123456789.987654321", "DEG"),
        ("factorial", "50", "DEG"), ("factorial", "200", "DEG"),
        ("exp", "0.123456789", "DEG"), ("exp", "1", "DEG"), ("exp", "100", "DEG"),
        ("exp", "-0.123456789", "DEG"), ("exp", "-100", "DEG"), ("exp", "-1000", "DEG"),
        ("exp", "1000", "DEG"),
        ("pow10", "0.123456789", "DEG"), ("pow10", "123.456789", "DEG"),
        ("pow10", "-123.456789", "DEG"), ("pow10", "200", "DEG"),
        ("log10", "2", "DEG"), ("log10", "123456789.987654321", "DEG"),
        ("log10", "0.000000000123456789", "DEG"), ("log10", "10", "DEG"),
        ("ln", "2", "DEG"), ("ln", "123456789.987654321", "DEG"),
        ("ln", "1.000000000123456789", "DEG"), ("ln", "0.000000000123456789", "DEG"),
        ("sinh", "1.23456789", "DEG"), ("sinh", "-3.123456789", "DEG"),
        ("cosh", "0.123456789", "DEG"), ("cosh", "10.123456789", "DEG"),
        ("tanh", "1.23456789", "DEG"), ("tanh", "-3.123456789", "DEG"),
        ("asinh", "1.23456789", "DEG"), ("asinh", "1000000.123456789", "DEG"),
        ("asinh", "-1.23456789", "DEG"), ("asinh", "-1000000.123456789", "DEG"),
        ("acosh", "1.23456789", "DEG"), ("acosh", "123456789.987654321", "DEG"),
        ("atanh", "0.123456789", "DEG"), ("atanh", "0.999999999", "DEG"),
        ("asin", "0.123456789", "DEG"), ("asin", "0.999999999999", "DEG"),
        ("acos", "0.123456789", "DEG"), ("acos", "0.999999999", "DEG"),
        ("atan", "0.123456789", "DEG"), ("atan", "123456789.987654321", "DEG"),
        ("atan", "-1.23456789", "DEG"),
        ("sin", "0.123456789", "DEG"), ("sin", "30", "DEG"), ("sin", "123.456789", "DEG"),
        ("sin", "1000000.123456789", "DEG"), ("sin", "180", "DEG"), ("sin", "-47.123456789", "DEG"),
        ("cos", "0.123456789", "DEG"), ("cos", "60", "DEG"), ("cos", "123.456789", "DEG"),
        ("cos", "1000000.123456789", "DEG"), ("cos", "180", "DEG"), ("cos", "-47.123456789", "DEG"),
        ("tan", "0.123456789", "DEG"), ("tan", "45", "DEG"), ("tan", "89.123456789", "DEG"),
        ("tan", "89.999999", "DEG"), ("tan", "89.999999999999", "DEG"),
        ("tan", "123.456789", "DEG"), ("tan", "-47.123456789", "DEG"),
        ("sin", "0.123456789", "RAD"), ("cos", "0.123456789", "RAD"),
        ("tan", "0.123456789", "RAD"), ("sin", "123.456789", "RAD"),
        ("cos", "123.456789", "RAD"), ("tan", "123.456789", "RAD"),
        ("sin", "1000000.123456789", "RAD"), ("cos", "1000000.123456789", "RAD"),
        ("sin", "0.123456789", "GRAD"), ("cos", "123.456789", "GRAD"),
        ("tan", "123.456789", "GRAD"),
    ]
    for func, inp, mode in unary_cases:
        compare_unary(results, decimals, f"{func}({inp})", mode, func, inp)

    # Potenzen (inkl. negativer Exponenten)
    pow_cases = [
        ("2", "0.5"), ("2", "0.123456789"), ("2", "123.456789"), ("2", "1000"),
        ("123.456789", "7.89"), ("123.456789", "-7.89"),
        ("0.000123456789", "123.456789"), ("10", "123.456789"),
        ("-2", "3"), ("-2", "5"), ("-2", "-3"),
    ]
    for a, b in pow_cases:
        compare_binary(results, decimals, f"{a} ^ {b}", "DEG", "^", a, b)

    # Mod mit negativen Vorzeichen und Kommazahlen
    for a, b in [("-123456789.987", "7.123"), ("123456789.987", "-7.123"), ("-123.456", "-7.123"), ("1.23456789", "0.000123")]:
        compare_binary(results, decimals, f"{a} mod {b}", "DEG", "mod", a, b)

    # Ganzzahl-Funktionen
    for func, inp in [("floor", "123.456789"), ("ceil", "123.456789"), ("trunc", "-123.456789"),
                      ("floor", "-123.456789"), ("ceil", "-123.456789"), ("round", "123.456789"),
                      ("round", "-123.456789"), ("sign", "-123.456789")]:
        compare_unary(results, decimals, f"{func}({inp})", "DEG", func, inp)

    print(f"Vergleich mit mpmath, {decimals} Stellen nach dem Komma")
    print(f"Fehlmatches: {len(results)}")
    if results:
        print("Fehlmatches (gekürzt):")
        for label, got, ref in results:
            print(f"  {label}")
            print(f"    ENGINE: {shorten(got)}")
            print(f"    MP     : {shorten(ref)}")
    else:
        print("Alle Vergleiche stimmen überein.")
    return len(results)


if __name__ == "__main__":
    d = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    raise SystemExit(1 if run(d) else 0)
