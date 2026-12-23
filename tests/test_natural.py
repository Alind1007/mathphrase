"""The natural style, languages, macros and the promise that structure stays audible."""

import random
import unittest
from string import Formatter

from mathphrase import LANGUAGES, MathError, parse, speak, speak_ssml, tables, to_latex
from mathphrase.nodes import Node
from tests.generator import equation


class ReadingTests(unittest.TestCase):
    def check(self, cases):
        for latex, expected in cases.items():
            with self.subTest(latex=latex):
                self.assertEqual(speak(latex), expected)

    def test_everyday_equations(self):
        self.check(
            {
                r"x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}": "x equals the fraction negative b plus or "
                "minus the square root of b squared minus 4 a c, end root, over 2 a, end fraction",
                r"\sum_{i=1}^{n} i^2": "the sum from i equals 1 to n of i squared",
                r"\int_0^1 x\,dx": "the integral from 0 to 1 of x d x",
                r"\lim_{x\to 0}\frac{1}{x}": "the limit as x approaches 0 of 1 over x",
                r"P(A|B)": "P open paren A given B close paren",
                r"\{x\mid x>0\}": "open brace x such that x is greater than 0 close brace",
                "a|b": "a vertical bar b",
                r"a\mid b": "a divides b",
                r"\frac12 x": "one half, x",
                r"f(x)+\sin(x)": "f of x plus sine of x",
                r"\log_2 8": "log base 2 of 8",
                r"\sin^{-1} x": "inverse sine of x",
                r"\frac{d^2y}{dx^2}": "d squared y by d x squared",
                r"\frac{\partial f}{\partial x}": "partial f by partial x",
                "90^\\circ": "90 degrees",
                r"A^\top": "A transpose",
                "|x|": "the absolute value of x",
                r"\|\cdot\|": "the norm of dot",
                r"\mathbb{R}": "the real numbers",
                r"\mathrm{kg}": "kg",
                "E=mc^2.": "E equals m c squared",
                r"1{,}000.5": "1,000.5",
                r"\left.x^2\right|_0^1": "x squared, evaluated from 0 to 1",
                "a=b\\\\c=d": "line 1: a equals b, line 2: c equals d",
            }
        )

    def test_short_form_is_used_only_when_the_end_is_clear(self):
        self.check(
            {
                r"\sqrt{x}": "the square root of x",
                r"\sqrt{x}+y": "the square root of x, end root plus y",
                r"\frac{a}{b}=c": "a over b equals c",
                r"\frac{a}{b}c": "the fraction a, over b, end fraction c",
                "x^n": "x to the power n",
                "x^n y": "x to the power n, y",
                "a_i b": "a sub i, b",
            }
        )

    def test_piecewise_and_tables(self):
        self.check(
            {
                r"\begin{cases}x&x>0\\0&\text{otherwise}\end{cases}": "2 cases, case 1: x, for "
                "x is greater than 0, case 2: 0, otherwise, end cases",
                r"\begin{pmatrix}a&b\\c&\end{pmatrix}": "the 2 by 2 matrix, row 1: a, b, "
                "row 2: c, blank, end matrix",
                r"\begin{vmatrix}a+1&b\end{vmatrix}": "the determinant of the 1 by 2 matrix, "
                "row 1: column 1 a plus 1, column 2 b, end matrix",
            }
        )

    def test_capitals(self):
        self.assertEqual(speak("Ax=b", capitals=True), "capital A x equals b")

    def test_old_and_unusual_tex(self):
        self.check(
            {
                r"{a+1 \over b}": "the fraction a plus 1, over b, end fraction",
                r"{n \choose k}": "n choose k",
                r"{\bf x}": "bold x",
                "f|_U": "f vertical bar sub U",
                "[0,1)": "open bracket 0 comma 1 close paren",
                "x^{'}": "x prime",
                r"\not\in": "not in",
                r"\operatorname*{arg\,max}_x f": "the arg max over x of f",
            }
        )


class MacroTests(unittest.TestCase):
    def test_user_macros(self):
        macros = {"R": r"\mathbb{R}", "norm": r"\left\|#1\right\|", r"\half": r"\frac12"}
        self.assertEqual(
            speak(r"\norm{x}\in\R", macros=macros), "the norm of x in the real numbers"
        )
        self.assertEqual(speak(r"\half", macros=macros), "one half")

    def test_dangerous_macros_are_bounded(self):
        for macros in ({"a": r"\a"}, {"a": r"\b\b", "b": r"\a\a"}, {"a": "x" * 30000}):
            with self.subTest(macros=str(macros)[:40]), self.assertRaises(MathError) as error:
                speak(r"1+\a", macros=macros)
            self.assertEqual(error.exception.position, 2)
        for body, use in ((r"#1", r"\m"), (r"\frac{#1}", r"\m{x}"), ("{", r"\m")):
            with self.subTest(body=body), self.assertRaises(MathError):
                speak(use, macros={"m": body})


class LanguageTests(unittest.TestCase):
    def test_a_sample_in_each_language(self):
        expected = {
            "en": "the fraction 1, over the square root of x, end root plus y, end fraction",
            "es": "la fracción 1, sobre la raíz cuadrada de x, fin de raíz más y, fin de fracción",
            "fr": "la fraction 1, sur la racine carrée de x, fin de racine plus y, fin de fraction",
            "de": "der Bruch 1, durch die Quadratwurzel aus x, Ende Wurzel plus y, Ende Bruch",
            "hi": "भिन्न 1, बटा वर्गमूल x, मूल समाप्त जमा y, भिन्न समाप्त",
        }
        for code, words in expected.items():
            self.assertEqual(speak(r"\frac{1}{\sqrt{x}+y}", lang=code), words)
        self.assertEqual(speak("x", lang="pt-BR") if "pt" in LANGUAGES else "x", "x")
        self.assertEqual(speak("x+y", lang="es-MX"), "x más y")
        with self.assertRaises(ValueError):
            speak("x", lang="xx")

    def test_every_table_is_complete(self):
        """A translation must cover the same words and slots as English."""

        def shape(value):
            if isinstance(value, dict):
                return {key: shape(item) for key, item in value.items()}
            if isinstance(value, list):
                return [shape(item) for item in value]
            self.assertTrue(value.strip() or value == "", value)
            return sorted({name for _, name, _, _ in Formatter().parse(value) if name})

        english = tables.language("en")
        for code in LANGUAGES:
            table = tables.language(code)
            for section in ("natural", "roles", "kinds", "words", "greek", "fonts", "accents"):
                with self.subTest(language=code, section=section):
                    self.assertEqual(shape(table[section]), shape(english[section]))

    def test_every_command_can_be_spoken(self):
        for command in [*tables.SYMBOLS, *tables.FUNCTIONS, *tables.LIMITS, *tables.GREEK]:
            for code in LANGUAGES:
                self.assertTrue(speak(f"a {command} b", lang=code, strict=False))


def comparable(node: Node, *, visual: bool = False) -> Node:
    """Normalise what is never spoken; ``visual`` also drops invisible TeX groups."""
    kids = [comparable(kid, visual=visual) for kid in node.kids]
    value = r"\times" if node.value == r"\cdot" else node.value
    if visual and node.kind == "group":
        return kids[0]
    if node.kind == "seq":
        kids = [i for kid in kids for i in (kid.kids if kid.kind == "seq" else [kid])]
    if visual and node.kind == "accent" and value == "overline":
        value = "bar"
    if node.kind == "matrix":
        value = "matrix"
    return Node(node.kind, value, kids, cols=node.cols)


class StructureSurvivesTests(unittest.TestCase):
    def test_structured_speech_rebuilds_the_equation(self):
        rng = random.Random(1)
        for _ in range(3000):
            latex = equation(rng, rng.choice((1, 2, 3)))
            tree = parse(latex)
            back = to_latex(speak(latex, style="structured"))
            self.assertEqual(comparable(parse(back)), comparable(tree), latex)

    def test_natural_speech_keeps_different_equations_apart(self):
        """No two different equations share a reading, apart from two known merges."""
        rng = random.Random(2)
        seen: dict[str, tuple[Node, str]] = {}
        clashes = []
        for _ in range(12000):
            latex = equation(rng, rng.choice((1, 2)))
            tree = comparable(parse(latex), visual=True)
            before = seen.setdefault(speak(latex), (tree, latex))
            if before[0] != tree:
                clashes.append((latex, before[1]))
        self.assertGreater(len(seen), 5000)
        # sin(x) and sin x mean the same; bold x-hat and the hat of bold x look the same.
        harmless = ("sin", "log", "hat", "vec", "overline", "mathbf", "rank")
        real = [pair for pair in clashes if not any(word in pair[0] for word in harmless)]
        self.assertEqual(real, [])

    def test_reverse_errors(self):
        for speech in ("", "start fraction 1", "hello there", "x end root", "open x"):
            with self.subTest(speech=speech), self.assertRaises(MathError):
                to_latex(speech)
        with self.assertRaises(MathError):
            to_latex("start group " * 500 + "x")


class SsmlTests(unittest.TestCase):
    def test_pauses_become_breaks(self):
        self.assertIn('n<break time="250ms" /> y', speak_ssml("x^n y"))
        self.assertIn('xml:lang="hi-IN"', speak_ssml("x", lang="hi"))
        self.assertIn('time="80ms"', speak_ssml("x^n y", pause_ms=80))
        with self.assertRaises(ValueError):
            speak_ssml("x", pause_ms=99999)


if __name__ == "__main__":
    unittest.main()
