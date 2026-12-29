import math
import unittest
from decimal import Decimal, localcontext, ROUND_HALF_UP

import calc_engine as ce


KNOWN_PI_60 = "3.141592653589793238462643383279502884197169399375105820974944"
KNOWN_SQRT2_50 = "1.41421356237309504880168872420969807856967187537695"
KNOWN_LN2_50 = "0.69314718055994530941723212145817656807550013436026"
KNOWN_EXP1_50 = "2.71828182845904523536028747135266249775724709369996"


def raw(value: Decimal, decimals: int) -> str:
    """Anzeige ohne Komma und ohne Trim, für Vergleiche mit Nachkommastellen."""
    with localcontext() as ctx:
        ctx.prec = decimals + 80
        ctx.rounding = ROUND_HALF_UP
        q = value.quantize(Decimal(f"1e-{decimals}"), rounding=ROUND_HALF_UP)
        return format(q, "f")


def digits_after_comma(text: str) -> int:
    return len(text.split(",", 1)[1]) if "," in text else 0


def press(model: ce.CalculatorModel, *keys: str) -> None:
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
        else:
            raise ValueError(f"unbekannte Taste {key!r}")


class PrecisionTests(unittest.TestCase):
    def test_pi_e_known_digits(self) -> None:
        # 39 Stellen: die 40. Stelle ist 1, also keine Rundung nötig.
        self.assertEqual(ce.format_decimal(ce.pi_decimal(80), 39), KNOWN_PI_60[:2 + 39].replace(".", ","))
        self.assertTrue(
            ce.format_decimal(ce.e_decimal(80), 50).startswith(KNOWN_EXP1_50.replace(".", ",")[:50])
        )

    def test_200_decimal_places(self) -> None:
        one_third = ce.eval_node(ce.BinaryNode("/", ce.ValueNode(Decimal(1), "1"), ce.ValueNode(Decimal(3), "3")), 200)
        text = ce.format_decimal(one_third, 200)
        self.assertEqual(digits_after_comma(text), 200)
        self.assertTrue(text.startswith("0,3333333333333333333333333333333333333333333333333333"))
        self.assertTrue(text.endswith("33333"))

        two_thirds = ce.eval_node(ce.BinaryNode("/", ce.ValueNode(Decimal(2), "2"), ce.ValueNode(Decimal(3), "3")), 200)
        text2 = ce.format_decimal(two_thirds, 200)
        self.assertEqual(digits_after_comma(text2), 200)
        self.assertTrue(text2.endswith("66667"), text2[-10:])

    def test_sqrt_ln_exp_known_digits(self) -> None:
        sqrt2 = ce.eval_node(ce.UnaryNode("sqrt", ce.ValueNode(Decimal(2), "2")), 200)
        self.assertEqual(raw(sqrt2, 50), KNOWN_SQRT2_50)
        ln2 = ce.eval_node(ce.UnaryNode("ln", ce.ValueNode(Decimal(2), "2")), 200)
        self.assertEqual(raw(ln2, 50), KNOWN_LN2_50)
        exp1 = ce.eval_node(ce.UnaryNode("exp", ce.ValueNode(Decimal(1), "1")), 200)
        self.assertEqual(raw(exp1, 50), KNOWN_EXP1_50)

    def test_fixed_trim_and_rounding(self) -> None:
        self.assertEqual(ce.format_decimal(Decimal("2.5000"), 3), "2,5")
        self.assertEqual(ce.format_decimal(Decimal("4"), 200), "4")
        self.assertEqual(ce.format_decimal(Decimal("0.25"), 200), "0,25")
        self.assertEqual(ce.format_decimal(Decimal("123.456"), 0), "123")

    def test_scientific_notation(self) -> None:
        self.assertEqual(ce.format_decimal(Decimal("123"), 3, True), "1,23e+2")
        self.assertEqual(ce.format_decimal(Decimal("0.333"), 4, True), "3,33e-1")
        self.assertEqual(ce.format_decimal(Decimal("0.0000001"), 2, True), "1e-7")

    def test_display_200_places_with_very_small_number(self) -> None:
        value = Decimal("1e-200")
        text = ce.format_decimal(value, 200)
        self.assertEqual(digits_after_comma(text), 200)
        self.assertTrue(text.endswith("1"))


class ArithmeticTests(unittest.TestCase):
    def test_factorial_200(self) -> None:
        node = ce.UnaryNode("factorial", ce.ValueNode(Decimal(200), "200"))
        self.assertEqual(ce.eval_node(node, 200), Decimal(math.factorial(200)))

    def test_mod_pow(self) -> None:
        mod = ce.eval_node(
            ce.BinaryNode("mod", ce.ValueNode(Decimal(10), "10"), ce.ValueNode(Decimal(3), "3")),
            200,
        )
        self.assertEqual(mod, Decimal(1))
        pow_node = ce.BinaryNode("^", ce.ValueNode(Decimal(2), "2"), ce.ValueNode(Decimal(10), "10"))
        self.assertEqual(ce.eval_node(pow_node, 200), Decimal(1024))
        big_pow = ce.BinaryNode("^", ce.ValueNode(Decimal(2), "2"), ce.ValueNode(Decimal(1000), "1000"))
        self.assertEqual(ce.eval_node(big_pow, 200), Decimal(2 ** 1000))

    def test_trigonometry_degrees(self) -> None:
        sin30 = ce.eval_node(ce.UnaryNode("sin", ce.ValueNode(Decimal(30), "30")), 200, "DEG")
        cos60 = ce.eval_node(ce.UnaryNode("cos", ce.ValueNode(Decimal(60), "60")), 200, "DEG")
        tan45 = ce.eval_node(ce.UnaryNode("tan", ce.ValueNode(Decimal(45), "45")), 200, "DEG")
        self.assertEqual(ce.format_decimal(sin30, 200), "0,5")
        self.assertEqual(ce.format_decimal(cos60, 200), "0,5")
        self.assertEqual(ce.format_decimal(tan45, 200), "1")

    def test_trigonometry_quadrants_and_radians(self) -> None:
        sin180 = ce.eval_node(ce.UnaryNode("sin", ce.ValueNode(Decimal(180), "180")), 200, "DEG")
        cos180 = ce.eval_node(ce.UnaryNode("cos", ce.ValueNode(Decimal(180), "180")), 200, "DEG")
        self.assertEqual(ce.format_decimal(sin180, 200), "0")
        self.assertEqual(ce.format_decimal(cos180, 200), "-1")
        pi = ce.pi_decimal(400)
        cos_pi = ce.eval_node(ce.UnaryNode("cos", ce.ValueNode(pi, "π")), 200, "RAD")
        self.assertEqual(ce.format_decimal(cos_pi, 200), "-1")
        with self.assertRaises(ce.CalcError):
            ce.eval_node(ce.UnaryNode("tan", ce.ValueNode(Decimal(90), "90")), 200, "DEG")

    def test_inverse_trigonometry(self) -> None:
        asin_half = ce.eval_node(ce.UnaryNode("asin", ce.ValueNode(Decimal("0.5"), "0,5")), 200, "DEG")
        atan_one = ce.eval_node(ce.UnaryNode("atan", ce.ValueNode(Decimal(1), "1")), 200, "DEG")
        acos_minus_one = ce.eval_node(ce.UnaryNode("acos", ce.ValueNode(Decimal(-1), "-1")), 200, "DEG")
        self.assertEqual(ce.format_decimal(asin_half, 200), "30")
        self.assertEqual(ce.format_decimal(atan_one, 200), "45")
        self.assertEqual(ce.format_decimal(acos_minus_one, 200), "180")

    def test_hyperbolic(self) -> None:
        sinh1 = ce.eval_node(ce.UnaryNode("sinh", ce.ValueNode(Decimal(1), "1")), 200)
        self.assertEqual(raw(sinh1, 40), "1.1752011936438014568823818505956008151557")
        asinh1 = ce.eval_node(ce.UnaryNode("asinh", ce.ValueNode(Decimal(1), "1")), 200)
        self.assertEqual(raw(asinh1, 20), "0.88137358701954302523")
        asinh_neg = ce.eval_node(ce.UnaryNode("asinh", ce.ValueNode(Decimal(-1), "-1")), 200)
        self.assertEqual(raw(asinh_neg, 20), "-0.88137358701954302523")
        self.assertEqual(len(asinh_neg.as_tuple().digits), len(asinh1.as_tuple().digits))
        acosh2 = ce.eval_node(ce.UnaryNode("acosh", ce.ValueNode(Decimal(2), "2")), 200)
        self.assertEqual(raw(acosh2, 20), "1.31695789692481670863")

    def test_errors(self) -> None:
        with self.assertRaises(ce.CalcError):
            ce.eval_node(ce.BinaryNode("/", ce.ValueNode(Decimal(1), "1"), ce.ValueNode(Decimal(0), "0")), 200)
        with self.assertRaises(ce.CalcError):
            ce.eval_node(ce.UnaryNode("sqrt", ce.ValueNode(Decimal(-1), "-1")), 200)
        with self.assertRaises(ce.CalcError):
            ce.eval_node(ce.UnaryNode("ln", ce.ValueNode(Decimal(0), "0")), 200)
        with self.assertRaises(ce.CalcError):
            ce.eval_node(ce.UnaryNode("factorial", ce.ValueNode(Decimal("-1"), "-1")), 200)


class ModelTests(unittest.TestCase):
    def test_precedence_and_parentheses(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "2", "+", "3", "*", "4", "=")
        self.assertEqual(model.main_display_text(), "14")

        model.clear()
        press(model, "(", "2", "+", "3", ")", "*", "4", "=")
        self.assertEqual(model.main_display_text(), "20")

        model.clear()
        press(model, "2", "^", "3", "^", "2", "=")
        self.assertEqual(model.main_display_text(), "512")

    def test_unary_expression_and_result(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "3", "=")
        model.apply_unary("square")
        self.assertEqual(model.main_display_text(), "9")
        press(model, "+", "4")
        model.apply_unary("sqrt")
        self.assertEqual(model.main_display_text(), "2")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "11")

    def test_precision_change_recomputes_result(self) -> None:
        model = ce.CalculatorModel(decimals=2)
        press(model, "1", "/", "3", "=")
        self.assertEqual(model.main_display_text(), "0,33")
        model.set_decimals(200)
        text = model.main_display_text()
        self.assertEqual(digits_after_comma(text), 200)
        self.assertTrue(text.endswith("33333"))
        model.set_decimals(10)
        self.assertEqual(model.main_display_text(), "0,3333333333")

    def test_repeat_equals(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "2", "+", "3", "=")
        self.assertEqual(model.main_display_text(), "5")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "8")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "11")

    def test_negative_and_square(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "3")
        model.toggle_sign()
        self.assertEqual(model.main_display_text(), "-3")
        model.apply_unary("square")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "9")

    def test_parentheses_close(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "(", "2", "+", "3", ")")
        self.assertEqual(model.main_display_text(), "5")
        self.assertEqual(model.expression_text(), "(2 + 3)")
        press(model, "*", "4", "=")
        self.assertEqual(model.main_display_text(), "20")

    def test_memory(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "5")
        model.memory_store()
        self.assertTrue(model.has_memory())
        model.clear()
        model.memory_recall()
        self.assertEqual(model.main_display_text(), "5")
        model.clear()
        press(model, "3")
        model.memory_add()
        model.clear()
        model.memory_recall()
        self.assertEqual(model.main_display_text(), "8")
        model.memory_clear()
        self.assertFalse(model.has_memory())

    def test_angle_mode_and_constants(self) -> None:
        model = ce.CalculatorModel(decimals=200, angle_mode="DEG")
        press(model, "3", "0")
        model.apply_unary("sin")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "0,5")

        model.clear()
        model.set_angle_mode("RAD")
        model.insert_constant("pi")
        model.apply_unary("cos")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "-1")

    def test_scientific_toggle_recomputes_label(self) -> None:
        model = ce.CalculatorModel(decimals=3)
        press(model, "1", "/", "3", "=")
        self.assertEqual(model.main_display_text(), "0,333")
        model.set_scientific(True)
        self.assertEqual(model.main_display_text(), "3,333e-1")

    def test_error_state_and_recovery(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "1", "/", "0", "=")
        self.assertTrue(model.has_error())
        self.assertIn("Division durch null", model.main_display_text())
        press(model, "C")
        self.assertFalse(model.has_error())
        self.assertEqual(model.main_display_text(), "0")

    def test_functions_floor_round_sign(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "2", ",", "7")
        model.apply_unary("floor")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "2")

        model.clear()
        press(model, "2", ",", "7")
        model.apply_unary("ceil")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "3")

        model.clear()
        press(model, "2", ",", "7")
        model.apply_unary("round")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "3")

        model.clear()
        press(model, "-", "4", "=")
        model.apply_unary("sign")
        press(model, "=")
        self.assertEqual(model.main_display_text(), "-1")

    def test_backspace_and_clear_entry(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "1", "2", "3")
        model.backspace()
        self.assertEqual(model.main_display_text(), "12")
        model.clear_entry()
        self.assertEqual(model.main_display_text(), "0")
        press(model, "5", "+", "7")
        model.clear_entry()
        self.assertEqual(model.expression_text(), "5 + 0")
        self.assertEqual(model.main_display_text(), "0")

    def test_history_entry_formatting(self) -> None:
        model = ce.CalculatorModel(decimals=200)
        press(model, "2", "+", "3", "=")
        entries = model.history_entries()
        self.assertEqual(len(entries), 1)
        expr, result = model.format_history_entry(entries[0])
        self.assertEqual(expr, "2 + 3 =")
        self.assertEqual(result, "5")


if __name__ == "__main__":
    unittest.main()
