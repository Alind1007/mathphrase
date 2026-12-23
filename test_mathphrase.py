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
        self.assertEqual(
            speak(r"\frac{1}{\frac{a+b}{c}}"),
            "start fraction 1 over start fraction a plus b over c end fraction end fraction",
        )

    def test_roots(self):
        self.assertEqual(
            speak(r"\sqrt[3]{\sqrt{x}}+1"), "cube root of square root of x end root end root plus 1"
        )
        self.assertEqual(speak(r"\sqrt[5]{2}"), "root of order 5 of 2 end root")

    def test_delimiters(self):
        for expr in ("$x$", "$$x$$", r"\(x\)", r"\[ x \]"):
            self.assertEqual(speak(expr), "x")

    def test_symbols(self):
        self.assertEqual(
            speak(r"2.5\times\pi ≤ \Delta"), "2.5 times pi less than or equal to capital Delta"
        )

    def test_grouping(self):
        self.assertEqual(speak("(a+b)^2"), "open parenthesis a plus b close parenthesis squared")

    def test_unsupported_input(self):
        for expr in (
            "",
            r"\sqrt",
            r"\frac{x}",
            "x^",
            "$x",
            "x^12",
            "x^{2",
            "a}",
            r"\unknown{x}",
            r"\sqrt[]{}",
            "([)]",
            "^2",
            "x?y",
            "x_{}",
        ):
            with self.subTest(expr=expr), self.assertRaises(MathError):
                speak(expr)

    def test_limits(self):
        for expr in ("x" * 8193, "{" * 70 + "x" + "}" * 70, r"\sqrt{" * 90):
            with self.assertRaises(MathError):
                speak(expr)

    def test_stdin(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "mathphrase"],
            input="x^3",
            capture_output=True,
            check=True,
            text=True,
        )
        self.assertEqual(result.stdout.strip(), "x cubed")

    def test_error_code(self):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "mathphrase", "x^"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")


class BroaderMathTests(unittest.TestCase):
    def test_grouped_functions(self):
        self.assertEqual(
            speak(r"\sin\left(\theta+\frac{1}{2}\right)"),
            "sine open parenthesis theta plus start fraction 1 over 2 end fraction close parenthesis",
        )
        self.assertNotEqual(speak(r"\sin(x+y)"), speak(r"\sin(x)+y"))
        self.assertEqual(
            speak(r"\left\langle a,b\right\rangle"),
            "open angle bracket a comma b close angle bracket",
        )

    def test_limits_and_accents(self):
        self.assertEqual(
            speak(r"\sum_{i=1}^{n} a_i"),
            "sum lower limit i equals 1 end lower limit upper limit n end upper limit a subscript i end subscript",
        )
        self.assertEqual(
            speak(r"\int_0^1 x^2"),
            "integral lower limit 0 end lower limit upper limit 1 end upper limit x squared",
        )
        self.assertEqual(speak(r"\vec{v}+\hat{x}"), "vector v end vector plus x hat")
        self.assertEqual(speak(r"\overline{a+b}"), "start overline a plus b end overline")
        self.assertNotEqual(speak(r"\sum_{i=1}^{n+1} a_i"), speak(r"\sum_{i=1}^n+1 a_i"))

    def test_matrices(self):
        self.assertEqual(
            speak(r"\begin{pmatrix}a&b\\c&d\end{pmatrix}"),
            "start matrix 2 rows 2 columns row 1 column 1 a end column column 2 b end column end row row 2 column 1 c end column column 2 d end column end row end matrix",
        )
        self.assertNotEqual(
            speak(r"\begin{matrix}a&b\\c&d\end{matrix}"),
            speak(r"\begin{matrix}a&b&c&d\end{matrix}"),
        )
        self.assertIn("start determinant", speak(r"\begin{vmatrix}x&y\\z&w\end{vmatrix}"))

    def test_unicode_and_spacing(self):
        self.assertEqual(
            speak(r"α\, + β \leq Γ"), "alpha plus beta less than or equal to capital Gamma"
        )
        self.assertEqual(
            speak(r"\mathbb{R} \ni x"),
            "blackboard bold R end blackboard bold contains as element x",
        )

    def test_malformed_new_syntax(self):
        for expression in (
            r"\left(x\right]",
            r"\left(x",
            r"\right)",
            r"\left\{x\right)",
            r"\sum_{}",
            "x^2^3",
            "x_i_j",
            "x+^2",
            r"\frac{a}{b}^",
            r"\begin{matrix}a&b\\c\end{matrix}",
            r"\begin{matrix}&a\end{matrix}",
            r"\begin{matrix}a\end{pmatrix}",
            r"\begin{array}a\end{array}",
            r"\hat{}",
            r"\mathbb{",
            r"\begin{matrix}a&&b\end{matrix}",
        ):
            with self.subTest(expression=expression), self.assertRaises(MathError):
                speak(expression)

    def test_error_offsets(self):
        with self.assertRaises(MathError) as error:
            speak(r" $x+\unknown$ ")
        self.assertEqual(error.exception.position, 4)
        self.assertIn("column 5", str(error.exception))

    def test_ssml_and_jsonl(self):
        import json
        import xml.etree.ElementTree as ET

        from mathphrase import speak_ssml

        ssml = ET.fromstring(speak_ssml("x^2"))
        self.assertEqual(ssml.tag, "{http://www.w3.org/2001/10/synthesis}speak")
        self.assertEqual(ssml.text, "x squared")
        result = subprocess.run(
            [sys.executable, "-B", "-m", "mathphrase", "--jsonl"],
            input="x^2\nx^\n\\sqrt{x}\n",
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r["line"] for r in rows], [1, 2, 3])
        self.assertEqual(rows[0]["speech"], "x squared")
        self.assertEqual(rows[1]["error"]["position"], 2)
        self.assertEqual(rows[2]["speech"], "square root of x end root")


class RobustnessTests(unittest.TestCase):
    def test_malformed_postfix(self):
        for expr in ("!", "'", "x+!", "x+'"):
            with self.subTest(expr=expr), self.assertRaises(MathError):
                speak(expr)

    def test_postfix_operators(self):
        self.assertEqual(
            speak("n!!+f''(x)"),
            "n double factorial plus f double prime open parenthesis x close parenthesis",
        )
        self.assertNotEqual(speak("x^2!"), speak("x^{2!}"))

    def test_single_expression_formats(self):
        import json

        cmd = [sys.executable, "-B", "-m", "mathphrase"]
        for args, expected in (
            (["--format", "json", "x^2"], "x squared"),
            (["--version"], "0.2.0"),
        ):
            result = subprocess.run(cmd + args, capture_output=True, text=True, check=True)
            if args[0] == "--format":
                self.assertEqual(json.loads(result.stdout)["speech"], expected)
            else:
                self.assertTrue(result.stdout.strip().endswith(expected))
        result = subprocess.run(cmd + ["--jsonl", "x"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")

    def test_jsonl_line_limits_and_recovery(self):
        import json

        result = subprocess.run(
            [sys.executable, "-B", "-m", "mathphrase", "--jsonl"],
            input="x" * 40000 + "\n\n" + "x" * 8192 + "\ny",
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 2)
        records = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r["ok"] for r in records], [False, False, True, True])
        self.assertEqual([r["line"] for r in records], [1, 2, 3, 4])
        self.assertEqual(records[0]["error"]["position"], 8192)
        self.assertEqual(records[2]["speech"], " ".join("x" * 8192))
        self.assertEqual(records[3]["speech"], "y")

    def test_nested_matrix_and_delimiters(self):
        expr = r"\left[\begin{matrix}\frac{1}{2}&\begin{matrix}x\\y\end{matrix}\end{matrix}\right]"
        out = speak(expr)
        self.assertEqual(out.count("start matrix"), 2)
        self.assertEqual(out.count("end matrix"), 2)
        self.assertTrue(out.startswith("open bracket"))
        self.assertTrue(out.endswith("close bracket"))
        self.assertEqual(
            speak(r"\begin{matrix}x\\\end{matrix}"),
            "start matrix 1 row 1 column row 1 column 1 x end column end row end matrix",
        )

    def test_diagnostic_positions(self):
        cases = [
            ("x^", 2, 1, 3),
            (" x +\n ? ", 6, 2, 2),
            (r"\(α+\oops\)", 4, 1, 5),
            ("x_i_j", 3, 1, 4),
        ]
        for expression, pos, line, col in cases:
            with self.subTest(expression=expression), self.assertRaises(MathError) as err:
                speak(expression)
            self.assertEqual(
                (err.exception.position, err.exception.line, err.exception.column), (pos, line, col)
            )
        with self.assertRaises(TypeError):
            speak(None)

    def test_bounded_random_input(self):
        import random

        rng = random.Random(20261223)
        items = [
            "a",
            "2",
            "+",
            "&",
            "{",
            "}",
            "(",
            ")",
            "^",
            "_",
            "!",
            r"\frac",
            r"\sqrt",
            r"\left",
            r"\right",
            r"\begin{matrix}",
            r"\end{matrix}",
            r"\\",
            r"\unknown",
            "α",
        ]
        for _ in range(1500):
            expr = "".join(rng.choices(items, k=rng.randrange(1, 30)))
            try:
                output = speak(expr)
            except MathError as err:
                self.assertTrue(0 <= err.position <= len(expr))
            else:
                self.assertTrue(output)
                self.assertEqual(output, speak(expr))

    def test_deterministic_generated_well_formed(self):
        import random

        rng = random.Random(20261223)

        def expression(depth):
            if depth == 0:
                return rng.choice(("x", "3", "α"))
            lhs, rhs = expression(depth - 1), expression(depth - 1)
            return rng.choice(
                (
                    r"\frac{" + lhs + "}{" + rhs + "}",
                    r"\sqrt{" + lhs + "}",
                    "(" + lhs + "+" + rhs + ")",
                    "x^{" + lhs + "}",
                    r"\sum_{" + lhs + "}^{" + rhs + "}",
                )
            )

        for _ in range(200):
            expr = expression(rng.randrange(1, 6))
            output = speak(expr)
            self.assertEqual(output, speak(expr))
            self.assertEqual(output.count("start fraction"), output.count("end fraction"))
            self.assertEqual(output.count("square root of"), output.count("end root"))

    def test_deep_and_maximum_length(self):
        for expression in (
            "{" * 49 + "a" + "}" * 49,
            r"\left(" * 60 + "x" + r"\right)" * 60,
            r"\begin{matrix}" * 60 + "x" + r"\end{matrix}" * 60,
        ):
            with self.subTest(expression=expression[:30]), self.assertRaises(MathError):
                speak(expression)
        self.assertEqual(speak("x" * 8192), " ".join("x" * 8192))

    def test_cases_and_text_labels(self):
        self.assertEqual(
            speak(r"\begin{cases}x&\text{if }x>0\\0&\text{otherwise}\end{cases}"),
            "start cases 2 cases case 1 value x end value condition start text if end text x greater than 0 end condition end case case 2 value 0 end value condition start text otherwise end text end condition end case end cases",
        )
        self.assertEqual(
            speak(r"\operatorname{rank}(A)"),
            "operator rank end operator open parenthesis A close parenthesis",
        )
        for expr in (
            r"\text{}",
            r"\text{a{b}}",
            r"\text{\input{file}}",
            r"\operatorname{a+2}",
            r"\begin{cases}x\end{cases}",
            r"\begin{cases}x&a&b\end{cases}",
            "\\text{control\x1b}",
        ):
            with self.subTest(expr=expr), self.assertRaises(MathError):
                speak(expr)

    def test_ssml_escapes_literal_text(self):
        import xml.etree.ElementTree as ET

        from mathphrase import speak_ssml

        expression = r"\text{a < b & c}"
        output = speak_ssml(expression)
        self.assertIn("&lt;", output)
        self.assertIn("&amp;", output)
        self.assertEqual(ET.fromstring(output).text, speak(expression))
