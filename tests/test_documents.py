"""Whole documents, live text and the document checker."""

import json
import random
import tempfile
import time
import unittest
from pathlib import Path

from mathphrase import MathError, MathStream, find_math, read_text
from mathphrase.documents import collect_macros, notebook_text


class FindMathTests(unittest.TestCase):
    def math(self, text):
        return [segment.text for segment in find_math(text) if segment.kind == "math"]

    def test_delimiters(self):
        text = "$a$ $$b$$ \\(c\\) \\[d\\] $`e`$\n```math\nf\n```\n\\begin{align*}g\\end{align*}"
        self.assertEqual(
            [part.strip() for part in self.math(text)],
            ["a", "b", "c", "d", "e", "f", "\\begin{align*}g\\end{align*}"],
        )

    def test_things_that_are_not_math(self):
        for text in (
            "It costs $5 today and $10 tomorrow.",
            "Between $5-$10.",
            "`$x$`",
            "```\n$x$\n```",
            "~~~python\ncost = '$x$'\n~~~",
            r"\$x\$",
            "<!-- $x$ -->",
            "one $ sign",
            "$ x $",
            "$a\n\nb$",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.math(text), [])

    def test_segments_rebuild_the_text(self):
        rng = random.Random(5)
        pieces = [
            "$x$",
            "$",
            "`",
            "```\n",
            "\n",
            " a ",
            "\\[",
            "\\]",
            "$$",
            "5",
            "\\",
            "<!--",
            "-->",
        ]
        for _ in range(3000):
            text = "".join(rng.choices(pieces, k=rng.randrange(12)))
            self.assertEqual("".join(s.source for s in find_math(text)), text)


class ReadTextTests(unittest.TestCase):
    def test_markdown_page(self):
        page = (
            "# Area of a *circle*\n\n\\newcommand{\\R}{\\mathbb{R}}\n"
            "For $r \\in \\R$ see [the proof](http://x.y): the **$n$th** case.\n\n"
            "$$\nA = \\pi r^2\n$$\n\n- costs $5\n- uses `$HOME`\n"
        )
        self.assertEqual(
            read_text(page),
            "Area of a circle.\n\nFor r in the real numbers see the proof: the n-th case.\n\n"
            "A equals pi r squared.\n\ncosts $5\nuses $HOME\n",
        )

    def test_errors(self):
        text = r"See $\foo{x}$ and $x^$."
        self.assertEqual(read_text(text), "See foo x and $x^$.\n")
        self.assertEqual(read_text(text, on_error="keep"), "See $\\foo{x}$ and $x^$.\n")
        with self.assertRaises(MathError):
            read_text(text, on_error="raise")
        with self.assertRaises(ValueError):
            read_text(text, on_error="ignore")

    def test_macros_in_documents(self):
        macros, rest = collect_macros(
            r"\newcommand{\a}[1]{#1^2}\def\b#1#2{#1+#2}\DeclareMathOperator{\rank}{rank}x"
        )
        self.assertEqual(macros["a"], (1, "#1^2"))
        self.assertEqual(macros["b"], (2, "#1+#2"))
        self.assertEqual(macros["rank"], (0, r"\operatorname{rank}"))
        self.assertEqual(rest, "x")

    def test_notebook(self):
        cells = [
            {"cell_type": "markdown", "source": ["$x$ ", "yes"]},
            {"cell_type": "code", "source": ["no"]},
        ]
        self.assertEqual(notebook_text(json.dumps({"cells": cells})), "$x$ yes")


class HostileInputTests(unittest.TestCase):
    def test_repetitive_text_stays_fast(self):
        pieces = ["$", "$x ", "`", "` ", "\\( ", "\\begin{align}", "*a", "[", "[a](", "|", "<a", " ",
                  "\n", "<!--", "$5 ", "- ", "-", "| -", "# "]  # fmt: skip
        for piece in pieces:
            text = piece * (40_000 // len(piece))
            with self.subTest(piece=piece):
                start = time.perf_counter()
                read_text(text)
                self.assertLess(time.perf_counter() - start, 5)


class StreamTests(unittest.TestCase):
    PIECES = ["$x^2$", "$", "$$", "\\(a\\)", "\\[b\\]", "`code`", "```\nx\n```\n", " ", "\n",
              "```math\ny^2\n```\n", "word", "$5 ", "$n$th", "\\begin{align}a&=b\\end{align}", "\\$",
              "<!-- $z$ -->", "$\\foo$", "é", ".", "$`q`$", "~~~\n", "\\", "a$x$b", "  "]  # fmt: skip

    def test_any_chunking_gives_the_same_words(self):
        rng = random.Random(6)
        for _ in range(4000):
            text = "".join(rng.choices(self.PIECES, k=rng.randrange(1, 12)))
            stream, output, at = MathStream(), "", 0
            while at < len(text):
                size = rng.choice((1, 1, 2, 3, 8))
                output += stream.feed(text[at : at + size])
                at += size
            output += stream.flush()
            self.assertEqual(output, read_text(text, markdown=False), text)

    def test_prose_is_not_held_back(self):
        stream = MathStream()
        self.assertEqual(stream.feed("Hello there. "), "Hello there. ")
        self.assertEqual(stream.feed("Let $x"), "Let ")
        self.assertEqual(stream.feed("^2$ be"), "x squared be")
        self.assertEqual(stream.feed(" $5 per unit"), " $5 per unit")
        self.assertEqual(stream.flush(), "")

    def test_options(self):
        stream = MathStream(lang="es", macros={"R": r"\mathbb{R}"})
        self.assertEqual(stream.feed(r"$x+y\in\R$ y"), "x más y pertenece a los números reales y")


class CheckTests(unittest.TestCase):
    def run_check(self, *args):
        import io
        from contextlib import redirect_stdout

        from mathphrase.cli import main

        out = io.StringIO()
        with redirect_stdout(out):
            code = main(["check", *args])
        return code, out.getvalue()

    def test_locations(self):
        with tempfile.TemporaryDirectory() as folder:
            page = Path(folder) / "a.md"
            page.write_text("ok $x$\n\nbad $y+\\foo$\n", encoding="utf-8")
            code, out = self.run_check(folder)
            self.assertEqual(code, 1)
            self.assertIn("a.md:3:8: unsupported or misplaced token", out)
            self.assertIn("1 of 2 equations can be read aloud (50.0%)", out)
            code, out = self.run_check("--format", "github", folder)
            self.assertIn("::warning file=", out)
            code, out = self.run_check("--format", "json", folder)
            self.assertEqual(json.loads(out)["problems"][0]["line"], 3)
            macros = Path(folder) / "m.sty"
            macros.write_text(r"\newcommand{\foo}{z}", encoding="utf-8")
            self.assertEqual(self.run_check("--macros", str(macros), folder)[0], 0)


if __name__ == "__main__":
    unittest.main()
