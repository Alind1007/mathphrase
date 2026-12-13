import subprocess
import sys
import unittest

from mathphrase import MathError, speak


class SpeechTests(unittest.TestCase):
    def test_adjacent_powers(self):
        self.assertEqual(speak("x^2+y^2=z^2"), "x squared plus y squared equals z squared")

    def test_compound_exponent(self):
        self.assertEqual(speak("x^{2+y}"), "x to the power of 2 plus y end power")
        self.assertNotEqual(speak("x^{2+y}"), speak("x^2+y"))

    def test_subscript(self):
        self.assertEqual(speak("x_{i+1}^3"), "x subscript i plus 1 end subscript cubed")

    def test_nested_fraction(self):
        self.assertEqual(speak(r"\frac{1}{\frac{a+b}{c}}"),
                         "start fraction 1 over start fraction a plus b over c end fraction end fraction")

    def test_roots(self):
        self.assertEqual(speak(r"\sqrt[3]{\sqrt{x}}+1"),
                         "cube root of square root of x end root end root plus 1")
        self.assertEqual(speak(r"\sqrt[5]{2}"), "root of order 5 of 2 end root")

    def test_delimiters(self):
        for expr in ("$x$", "$$x$$", r"\(x\)", r"\[ x \]"):
            self.assertEqual(speak(expr), "x")

    def test_symbols(self):
        self.assertEqual(speak(r"2.5\times\pi ≤ \Delta"), "2.5 times pi less than or equal to capital Delta")

    def test_grouping(self):
        self.assertEqual(speak("(a+b)^2"), "open parenthesis a plus b close parenthesis squared")

    def test_unsupported_input(self):
        for expr in ("", r"\sqrt", r"\frac{x}", "x^", "$x", "x^12", "x^{2", "a}",
                     r"\unknown{x}", r"\sqrt[]{}", "([)]", "^2", "x?y", "x_{}"):
            with self.subTest(expr=expr), self.assertRaises(MathError):
                speak(expr)

    def test_limits(self):
        for expr in ("x" * 8193, "{" * 70 + "x" + "}" * 70, r"\sqrt{" * 90):
            with self.assertRaises(MathError):
                speak(expr)

    def test_stdin(self):
        result = subprocess.run([sys.executable, "-B", "-m", "mathphrase"], input="x^3",
                                capture_output=True, check=True, text=True)
        self.assertEqual(result.stdout.strip(), "x cubed")

    def test_error_code(self):
        result = subprocess.run([sys.executable, "-B", "-m", "mathphrase", "x^"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
