"""MathML, AsciiMath, Braille, exploring, and agreement with the JavaScript engine."""

import random
import unittest
from pathlib import Path
from xml.etree import ElementTree

from mathphrase import (
    MathError,
    explore,
    from_asciimath,
    from_mathml,
    overview,
    parse,
    speak,
    to_braille,
    to_mathml,
)
from tests.generator import equation

M = "{http://www.w3.org/1998/Math/MathML}"


class MathmlTests(unittest.TestCase):
    def test_output(self):
        root = ElementTree.fromstring(to_mathml(r"\frac{1}{x}", display=True))
        self.assertEqual(root.get("alttext"), "1 over x")
        self.assertEqual(root.get("display"), "block")
        self.assertEqual(
            [kid.tag for kid in root.iter()], [M + t for t in "math mfrac mn mi".split()]
        )
        escaped = to_mathml(r'\text{a "quote" <b>}')
        self.assertEqual(ElementTree.fromstring(escaped).get("alttext"), 'a "quote" <b>')

    def test_generated_output_is_well_formed_and_readable(self):
        rng = random.Random(3)
        same = total = 0
        for _ in range(1500):
            latex = equation(rng, rng.choice((1, 2)))
            markup = to_mathml(latex)
            ElementTree.fromstring(markup)
            total += 1
            same += speak(markup) == speak(latex)
        # Fonts on whole expressions and invisible groups have no MathML form of their own.
        self.assertGreater(same / total, 0.9)

    def test_input(self):
        def math(body):
            return f'<math xmlns="http://www.w3.org/1998/Math/MathML">{body}</math>'

        cases = {
            math("<msup><mi>x</mi><mn>2</mn></msup>"): "x^{2}",
            math("<mfrac><mi>a</mi><mrow><mi>b</mi><mo>+</mo><mn>1</mn></mrow></mfrac>"): (
                r"\frac{a}{b + 1}"
            ),
            math("<mi>sin</mi><mo>&#x2061;</mo><mi>&#x03B8;</mi>"): r"\sin \theta",
            math("<mfenced><mi>a</mi><mi>b</mi></mfenced>"): r"\left( a , b \right)",
            math("<mi>&alpha;</mi><mo>&le;</mo><mn>1</mn>"): r"\alpha \leq 1",
            math("<mn>1,234.5</mn>"): "1{,}234.5",
        }
        for markup, latex in cases.items():
            with self.subTest(latex=latex):
                self.assertEqual(from_mathml(markup), latex)
                self.assertEqual(speak(markup), speak(latex))

    def test_hostile_input(self):
        bomb = '<!DOCTYPE x [<!ENTITY a "aaaa">]><math><mi>&a;</mi></math>'
        deep = "<math>" + "<mrow>" * 300 + "<mi>x</mi>" + "</mrow>" * 300 + "</math>"
        for markup in (bomb, deep, "<math><mi>x</math>", "<math><script/></math>",
                       "<math><mfrac><mi>x</mi></mfrac></math>", "<math>&nope;</math>",
                       "<math>" + " " * 300_000 + "</math>"):  # fmt: skip
            with self.subTest(markup=markup[:40]), self.assertRaises(MathError):
                from_mathml(markup)


class AsciiMathTests(unittest.TestCase):
    def test_conversion(self):
        cases = {
            "x^2": "x^{2}",
            "(a+b)/2": r"\frac{a + b}{2}",
            "sum_(i=1)^n i": r"\sum_{i = 1}^{n} i",
            "sqrt(x)": r"\sqrt{x}",
            "root(3)(x)": r"\sqrt[3]{x}",
            "[[a,b],[c,d]]": r"\begin{bmatrix}a & b \\ c & d\end{bmatrix}",
            "alpha != oo": r"\alpha \neq \infty",
            '"speed" = 5': r"\text{speed} = 5",
        }
        for source, latex in cases.items():
            with self.subTest(source=source):
                self.assertEqual(from_asciimath(source), latex)
                self.assertEqual(speak(source, source="asciimath"), speak(latex))

    def test_errors(self):
        for source in ("", "(x", "x)", "/2", "x_", "(" * 100 + "x"):
            with self.subTest(source=source), self.assertRaises(MathError):
                from_asciimath(source)


class BrailleTests(unittest.TestCase):
    def test_nemeth(self):
        # Each expected value matches Speech Rule Engine 4.1.
        cases = {
            "x^2+y": "⠭⠘⠆⠐⠬⠽",
            r"\frac{1}{\sqrt{x}+y}": "⠹⠂⠌⠜⠭⠻⠬⠽⠼",
            r"\sum_{i=1}^{n} a_i": "⠐⠨⠠⠎⠩⠊⠀⠨⠅⠀⠼⠂⠣⠝⠻⠁⠰⠊",
            r"\frac{-b\pm\sqrt{b^2-4ac}}{2a}": "⠹⠤⠃⠬⠤⠜⠃⠘⠆⠐⠤⠲⠁⠉⠻⠌⠆⠁⠼",
            r"\frac{\frac{a}{b}}{c}": "⠠⠹⠹⠁⠌⠃⠼⠠⠌⠉⠠⠼",
            r"\alpha\leq 2.5": "⠨⠁⠀⠐⠅⠱⠀⠼⠆⠨⠢",
            r"\sin(x)": "⠎⠊⠝⠀⠷⠭⠾",
        }
        for latex, cells in cases.items():
            with self.subTest(latex=latex):
                self.assertEqual(to_braille(latex), cells)

    def test_doubtful_braille_is_refused(self):
        for latex in (r"\begin{cases}x&y\end{cases}", r"\hbar", r"\text{é}", r"\boxed{x}"):
            with self.subTest(latex=latex), self.assertRaises(MathError):
                to_braille(latex)


class ExploreTests(unittest.TestCase):
    def test_walk(self):
        walk = explore(r"y=\frac{a+1}{b_2}")
        steps = ["into", "next", "next", "into", "next", "into", "next", "next", "out", "out"]
        said = [getattr(walk, step)() for step in steps]
        self.assertEqual(
            said,
            [
                "part 1 of 3: y",
                "part 2 of 3: equals",
                "part 3 of 3: the fraction a plus 1, over b sub 2, end fraction",
                "numerator: a plus 1",
                "denominator: b sub 2",
                "base: b",
                "subscript: 2",
                None,
                "denominator: b sub 2",
                "part 3 of 3: the fraction a plus 1, over b sub 2, end fraction",
            ],
        )
        self.assertIsNone(explore("x").into())
        self.assertIsNone(explore("x").out())

    def test_every_part_can_be_reached(self):
        rng = random.Random(4)
        for _ in range(300):
            walk = explore(equation(rng, 2), lang=rng.choice(("en", "es", "fr", "de", "hi")))
            for _ in range(40):
                getattr(walk, rng.choice(("into", "out", "next", "previous")))()
                self.assertTrue(walk.here())

    def test_overview(self):
        self.assertEqual(overview(r"x=\frac{-b+\sqrt{c}}{2a}"), "x equals a fraction")
        self.assertEqual(overview(r"A=\begin{pmatrix}1&2\\3&4\end{pmatrix}"),
                         "A equals a 2 by 2 matrix")  # fmt: skip

    def test_tree_positions_point_at_the_source(self):
        latex = r"a+\frac{b}{c}"
        fraction = parse(latex).kids[2]
        self.assertEqual(latex[fraction.start : fraction.end], r"\frac{b}{c}")


class GoldenTests(unittest.TestCase):
    maxDiff = 2000

    def test_readings_have_not_changed(self):
        """js/test/golden.test.js checks the same file, so both engines agree."""
        from tools.make_golden import render

        path = Path(__file__).with_name("golden.jsonl")
        frozen = path.read_text(encoding="utf-8").splitlines()
        for before, now in zip(frozen, render().splitlines(), strict=True):
            self.assertEqual(before, now, "run tools/make_golden.py if this was intended")

    def test_browser_tables_are_current(self):
        from tools.build_js import render

        path = Path(__file__).parent.parent / "js" / "src" / "tables.js"
        self.assertEqual(path.read_text(encoding="utf-8"), render(), "run tools/build_js.py")


if __name__ == "__main__":
    unittest.main()
