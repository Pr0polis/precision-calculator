"""Erzeugt Testvektoren (mpmath-Referenz) für die Android-JavaScript-Engine.

Ausgabe: android/assets/test_vectors.js
Aufruf: python tests/generate_android_vectors.py
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import mpmath as mp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import calc_engine as ce  # noqa: E402

DECIMALS = 200
mp.mp.dps = 1200
OUT = ROOT / "android" / "assets" / "test_vectors.js"


def reference(value: mp.mpf) -> str:
    s = mp.nstr(value, 800, strip_zeros=False, min_fixed=-1200, max_fixed=800)
    return ce.format_decimal(Decimal(s), DECIMALS)


def angle(value: mp.mpf, mode: str) -> mp.mpf:
    if mode == "DEG":
        return value * mp.pi / 180
    if mode == "GRAD":
        return value * mp.pi / 200
    return value


def from_rad(value: mp.mpf, mode: str) -> mp.mpf:
    if mode == "DEG":
        return value * 180 / mp.pi
    if mode == "GRAD":
        return value * 200 / mp.pi
    return value


def unary_ref(func: str, mode: str) -> callable:
    table = {
        "sqrt": mp.sqrt,
        "square": lambda x: x * x,
        "reciprocal": lambda x: mp.mpf(1) / x,
        "abs": mp.fabs,
        "factorial": lambda x: mp.factorial(int(x)),
        "exp": mp.exp,
        "pow10": lambda x: mp.power(10, x),
        "log10": mp.log10,
        "ln": mp.log,
        "sin": lambda x: mp.sin(angle(x, mode)),
        "cos": lambda x: mp.cos(angle(x, mode)),
        "tan": lambda x: mp.tan(angle(x, mode)),
        "asin": lambda x: from_rad(mp.asin(x), mode),
        "acos": lambda x: from_rad(mp.acos(x), mode),
        "atan": lambda x: from_rad(mp.atan(x), mode),
        "sinh": mp.sinh,
        "cosh": mp.cosh,
        "tanh": mp.tanh,
        "asinh": mp.asinh,
        "acosh": mp.acosh,
        "atanh": mp.atanh,
        "floor": mp.floor,
        "ceil": mp.ceil,
        "round": lambda x: mp.floor(x + mp.mpf("0.5")) if x >= 0 else mp.ceil(x - mp.mpf("0.5")),
        "trunc": mp_trunc,
        "sign": lambda x: mp.mpf(1) if x > 0 else (mp.mpf(-1) if x < 0 else mp.mpf(0)),
    }
    return table[func]


def mp_trunc(value: mp.mpf) -> mp.mpf:
    return mp.floor(value) if value >= 0 else mp.ceil(value)


def binary_ref(op: str) -> callable:
    table = {
        "+": lambda a, b: a + b,
        "-": lambda a, b: a - b,
        "*": lambda a, b: a * b,
        "/": lambda a, b: a / b,
        "^": mp.power,
        "mod": lambda a, b: a - mp_trunc(a / b) * b,
    }
    return table[op]


def build_model_case(keys: list[str], expected: str, mode: str = "DEG") -> dict:
    return {
        "kind": "model",
        "keys": keys,
        "mode": mode,
        "decimals": DECIMALS,
        "scientific": False,
        "expected": expected,
    }


def python_model_expected(keys: list[str], mode: str = "DEG", scientific: bool = False) -> str:
    model = ce.CalculatorModel(DECIMALS, mode, scientific)
    for key in keys:
        if key in "0123456789":
            model.input_digit(key)
        elif key == ",":
            model.input_decimal()
        elif key in ("+", "-", "*", "/", "^", "mod"):
            model.input_operator(key)
        elif key == "(":
            model.open_paren()
        elif key == ")":
            model.close_paren()
        elif key == "=":
            model.equals()
        elif key == "C":
            model.clear()
        elif key == "pi":
            model.insert_constant("pi")
        elif key == "e":
            model.insert_constant("e")
        elif key.startswith("u:"):
            model.apply_unary(key[2:])
        else:
            raise ValueError(key)
    return model.main_display_text()


def main() -> None:
    cases: list[dict] = []

    for name in ("pi", "e"):
        for mode in ("DEG", "RAD", "GRAD"):
            cases.append({
                "kind": "constant", "name": name, "mode": mode,
                "decimals": DECIMALS,
                "expected": reference(mp.pi if name == "pi" else mp.e),
            })

    for a, b in [
        ("1", "3"), ("2", "3"), ("1", "7"), ("2", "7"),
        ("123456789", "987654321"), ("123456789.123456789", "987654321.987654321"),
        ("0.000000000123456789", "123456789.987654321"),
        ("999999999999999999999999999999", "7"),
    ]:
        for op in ("+", "-", "*", "/", "mod"):
            cases.append({
                "kind": "binary", "op": op, "left": a, "right": b,
                "decimals": DECIMALS,
                "expected": reference(binary_ref(op)(mp.mpf(a), mp.mpf(b))),
            })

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
        ("asinh", "1.23456789", "DEG"), ("asinh", "-1.23456789", "DEG"),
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
        cases.append({
            "kind": "unary", "func": func, "input": inp, "mode": mode,
            "decimals": DECIMALS,
            "expected": reference(unary_ref(func, mode)(mp.mpf(inp))),
        })

    pow_cases = [
        ("2", "0.5"), ("2", "0.123456789"), ("2", "123.456789"), ("2", "1000"),
        ("123.456789", "7.89"), ("123.456789", "-7.89"),
        ("0.000123456789", "123.456789"), ("10", "123.456789"),
        ("-2", "3"), ("-2", "5"), ("-2", "-3"),
    ]
    for a, b in pow_cases:
        cases.append({
            "kind": "binary", "op": "^", "left": a, "right": b,
            "decimals": DECIMALS,
            "expected": reference(mp.power(mp.mpf(a), mp.mpf(b))),
        })

    for a, b in [("-123456789.987", "7.123"), ("123456789.987", "-7.123"),
                 ("-123.456", "-7.123"), ("1.23456789", "0.000123")]:
        cases.append({
            "kind": "binary", "op": "mod", "left": a, "right": b,
            "decimals": DECIMALS,
            "expected": reference(binary_ref("mod")(mp.mpf(a), mp.mpf(b))),
        })

    for func, inp in [("floor", "123.456789"), ("ceil", "123.456789"),
                      ("trunc", "-123.456789"), ("floor", "-123.456789"),
                      ("ceil", "-123.456789"), ("round", "123.456789"),
                      ("round", "-123.456789"), ("sign", "-123.456789")]:
        cases.append({
            "kind": "unary", "func": func, "input": inp, "mode": "DEG",
            "decimals": DECIMALS,
            "expected": reference(unary_ref(func, "DEG")(mp.mpf(inp))),
        })

    # Model/UI-style cases
    model_keys = [
        (["2", "+", "3", "*", "4", "="], "DEG"),
        (["(", "2", "+", "3", ")", "*", "4", "="], "DEG"),
        (["2", "^", "3", "^", "2", "="], "DEG"),
        (["2", "+", "3", "=", "=", "="], "DEG"),
        (["1", "/", "3", "="], "DEG"),
        (["1", "/", "0", "="], "DEG"),
        (["3", "u:square", "+", "4", "u:sqrt", "="], "DEG"),
        (["5", "u:factorial", "="], "DEG"),
        (["pi", "u:cos", "="], "RAD"),
        (["3", "0", "u:sin", "="], "DEG"),
        (["2", ",", "5", "u:floor", "="], "DEG"),
    ]
    for keys, mode in model_keys:
        expected = python_model_expected(keys, mode=mode)
        cases.append(build_model_case(keys, expected, mode))

    payload = json.dumps(cases, ensure_ascii=False, indent=2)
    js = (
        "/* Automatisch erzeugt von tests/generate_android_vectors.py – nicht von Hand ändern. */\n"
        "(function (root, cases) {\n"
        "  if (typeof module === 'object' && module.exports) module.exports = cases;\n"
        "  else root.ANDROID_TEST_VECTORS = cases;\n"
        "})(typeof window !== 'undefined' ? window : globalThis, "
        + payload
        + ");\n"
    )
    OUT.write_text(js, encoding="utf-8")
    print(f"{len(cases)} Testvektoren -> {OUT} ({len(js)} Bytes)")


if __name__ == "__main__":
    main()
