"""Render a bounded, documented subset of LaTeX as English speech text."""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TextIO
from xml.etree.ElementTree import Element, tostring

__version__ = "0.2.0"
MAX_LENGTH = 8192
MAX_DEPTH = 48

SYMBOLS = {
    "+": "plus",
    "-": "minus",
    "−": "minus",
    "=": "equals",
    "/": "divided by",
    "*": "times",
    "×": "times",
    "÷": "divided by",
    "<": "less than",
    ">": "greater than",
    "≤": "less than or equal to",
    "≥": "greater than or equal to",
    "≠": "not equal to",
    "π": "pi",
    "∞": "infinity",
    "±": "plus or minus",
    ",": "comma",
    ":": "colon",
    r"\times": "times",
    r"\cdot": "times",
    r"\div": "divided by",
    r"\pm": "plus or minus",
    r"\mp": "minus or plus",
    r"\infty": "infinity",
    r"\neq": "not equal to",
    r"\ne": "not equal to",
    r"\leq": "less than or equal to",
    r"\le": "less than or equal to",
    r"\geq": "greater than or equal to",
    r"\ge": "greater than or equal to",
    r"\approx": "approximately equals",
    "≈": "approximately equals",
    r"\equiv": "equivalent to",
    "≡": "equivalent to",
    r"\to": "tends to",
    r"\rightarrow": "right arrow",
    "→": "right arrow",
    r"\leftarrow": "left arrow",
    r"\mapsto": "maps to",
    r"\in": "is an element of",
    "∈": "is an element of",
    r"\notin": "is not an element of",
    "∉": "is not an element of",
    r"\ni": "contains as element",
    r"\subset": "is a proper subset of",
    r"\subseteq": "is a subset of or equal to",
    r"\cup": "union",
    r"\cap": "intersection",
    r"\setminus": "set minus",
    r"\land": "and",
    r"\lor": "or",
    r"\implies": "implies",
    r"\iff": "if and only if",
    r"\forall": "for all",
    r"\exists": "there exists",
    r"\neg": "not",
    r"\partial": "partial",
    "∂": "partial",
    r"\nabla": "nabla",
    "∇": "nabla",
    r"\emptyset": "empty set",
    r"\varnothing": "empty set",
    "∅": "empty set",
    r"\ldots": "ellipsis",
    r"\cdots": "ellipsis",
    "…": "ellipsis",
}
GREEK_NAMES = (
    "alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu "
    "nu xi omicron pi rho sigma tau upsilon phi chi psi omega"
).split()
GREEK = {}
for name, lower, upper in zip(
    GREEK_NAMES, "αβγδεζηθικλμνξοπρστυφχψω", "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ", strict=True
):
    GREEK.update(
        {
            "\\" + name: name,
            "\\" + name.title(): "capital " + name.title(),
            lower: name,
            upper: "capital " + name.title(),
        }
    )
for variant, name, symbol in (
    ("varepsilon", "epsilon", "ϵ"),
    ("vartheta", "theta", "ϑ"),
    ("varpi", "pi", "ϖ"),
    ("varrho", "rho", "ϱ"),
    ("varsigma", "sigma", "ς"),
    ("varphi", "phi", "ϕ"),
):
    GREEK["\\" + variant] = GREEK[symbol] = "variant " + name
SYMBOLS.update(GREEK)
FUNCTIONS = {
    r"\sin": "sine",
    r"\cos": "cosine",
    r"\tan": "tangent",
    r"\arcsin": "arc sine",
    r"\arccos": "arc cosine",
    r"\arctan": "arc tangent",
    r"\sinh": "hyperbolic sine",
    r"\cosh": "hyperbolic cosine",
    r"\tanh": "hyperbolic tangent",
    r"\log": "log",
    r"\ln": "natural log",
    r"\exp": "exponential",
    r"\det": "determinant",
    r"\gcd": "greatest common divisor",
}
LIMITS = {
    r"\sum": "sum",
    "∑": "sum",
    r"\prod": "product",
    "∏": "product",
    r"\int": "integral",
    "∫": "integral",
    r"\iint": "double integral",
    r"\iiint": "triple integral",
    r"\oint": "contour integral",
    r"\lim": "limit",
    r"\limsup": "limit superior",
    r"\liminf": "limit inferior",
    r"\min": "minimum",
    r"\max": "maximum",
}
# Ignore only documented, non-semantic spacing commands. Everything else is
# either explicitly parsed or rejected; arbitrary TeX is never executed.
SPACING = {
    r"\,",
    r"\:",
    r"\;",
    r"\!",
    r"\ ",
    r"\quad",
    r"\qquad",
    r"\enspace",
    r"\thinspace",
    r"\displaystyle",
    r"\textstyle",
}
GROUPS = {
    "(": (")", "parenthesis"),
    "[": ("]", "bracket"),
    r"\{": (r"\}", "brace"),
    r"\langle": (r"\rangle", "angle bracket"),
    r"\lvert": (r"\rvert", "vertical bar"),
    r"\lVert": (r"\rVert", "double vertical bar"),
    r"\lfloor": (r"\rfloor", "floor"),
    r"\lceil": (r"\rceil", "ceiling"),
}
SIZED_GROUPS = {**GROUPS, "|": ("|", "vertical bar"), r"\|": (r"\|", "double vertical bar")}
FONTS = {
    r"\mathbf": "bold",
    r"\mathrm": "roman",
    r"\mathit": "italic",
    r"\mathbb": "blackboard bold",
    r"\mathcal": "calligraphic",
    r"\mathsf": "sans serif",
    r"\mathtt": "monospace",
}
ACCENTS = {
    r"\vec": "vector",
    r"\overline": "overline",
    r"\underline": "underline",
    r"\hat": "hat",
    r"\bar": "bar",
    r"\tilde": "tilde",
    r"\dot": "dot",
    r"\ddot": "double dot",
}
MATRICES = {
    "matrix": "matrix",
    "pmatrix": "matrix",
    "bmatrix": "matrix",
    "Bmatrix": "matrix",
    "vmatrix": "determinant-style matrix",
    "Vmatrix": "double-bar matrix",
    "cases": "cases",
}
TOKEN = re.compile(r"\\(?:[a-zA-Z]+|[^\n\r])|[0-9]+(?:\.[0-9]+)?|\S")
NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?")
LETTER = re.compile(r"[a-zA-Z]")
WRAPPERS = (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]"))


class MathError(ValueError):
    """Unsupported or malformed input, with a zero-based source character offset."""

    def __init__(self, message: str, position: int = 0, expression: str = ""):
        self.message = message
        self.position = position
        self.line = expression.count("\n", 0, position) + 1
        self.column = position - expression.rfind("\n", 0, position)
        super().__init__(f"{message} (line {self.line}, column {self.column})")

    def as_dict(self) -> dict[str, object]:
        """Return a serializable diagnostic (position is a Unicode code-point offset)."""
        return {
            "message": self.message,
            "position": self.position,
            "line": self.line,
            "column": self.column,
        }


@dataclass(frozen=True)
class _Token:
    value: str
    position: int


@dataclass(frozen=True)
class _Atom:
    text: str
    scriptable: bool = True
    limits: bool = False


class _Reader:
    def __init__(self, expression: str, start: int, end: int):
        self.expression = expression
        self.end = end
        self.tokens = [
            _Token(m.group(), m.start())
            for m in TOKEN.finditer(expression, start, end)
            if m.group() not in SPACING
        ]
        self.index = 0

    def peek(self) -> str | None:
        return self.tokens[self.index].value if self.index < len(self.tokens) else None

    def fail(self, message: str, position: int | None = None) -> MathError:
        if position is None:
            position = (
                self.tokens[self.index].position if self.index < len(self.tokens) else self.end
            )
        return MathError(message, position, self.expression)

    def take(self) -> _Token:
        if self.peek() is None:
            raise self.fail("unexpected end of expression")
        token = self.tokens[self.index]
        self.index += 1
        return token

    def expect(self, value: str) -> None:
        if self.peek() != value:
            raise self.fail(f"expected {value!r}")
        self.take()

    def guard(self, depth: int) -> None:
        if depth > MAX_DEPTH:
            raise self.fail("expression nested too deeply")

    def sequence(self, stops: set[str | None], depth: int) -> str:
        self.guard(depth)
        words: list[str] = []
        while self.peek() not in stops:
            if self.peek() is None:
                raise self.fail("unclosed group or environment")
            atom = self.atom(depth)
            words.append(self.scripts(atom, depth))
        if not words:
            raise self.fail("empty expression or group")
        return " ".join(words)

    def scripts(self, atom: _Atom, depth: int) -> str:
        parts = [atom.text]
        seen: set[str] = set()
        while self.peek() in ("^", "_", "!", "'"):
            if self.peek() in ("!", "'"):
                op = self.take()
                if not atom.scriptable:
                    raise self.fail("postfix operator requires a base", op.position)
                count = 1
                while self.peek() == op.value:
                    self.take()
                    count += 1
                label = "factorial" if op.value == "!" else "prime"
                prefixes = {1: "", 2: "double ", 3: "triple "}
                parts.append(prefixes.get(count, f"{count}-fold ") + label)
                continue
            op = self.take()
            if not atom.scriptable:
                raise self.fail("script requires a base", op.position)
            if op.value in seen:
                raise self.fail("duplicate script on one base; group nested scripts", op.position)
            seen.add(op.value)
            arg = self.argument(depth)
            if atom.limits:
                name = "lower limit" if op.value == "_" else "upper limit"
                parts.append(f"{name} {arg} end {name}")
            elif op.value == "^" and arg in ("2", "3"):
                parts.append("squared" if arg == "2" else "cubed")
            elif op.value == "^":
                parts.append(f"to the power of {arg} end power")
            else:
                parts.append(f"subscript {arg} end subscript")
        return " ".join(parts)

    def argument(self, depth: int, *, braced: bool = False) -> str:
        if self.peek() == "{":
            self.take()
            result = self.sequence({"}"}, depth + 1)
            self.expect("}")
            return result
        if braced:
            raise self.fail("expected braced argument")
        token = self.peek()
        if token and (
            re.fullmatch(r"[a-zA-Z0-9]", token) or token in GREEK or token in (r"\infty", "∞")
        ):
            return self.atom(depth + 1).text
        raise self.fail("use braces around a compound or missing script")

    def group(self, token: str, depth: int, *, sized: bool = False) -> _Atom:
        table = SIZED_GROUPS if sized else GROUPS
        end, name = table[token]
        if sized:
            inner = self.sequence({r"\right"}, depth + 1)
            self.expect(r"\right")
            self.expect(end)
        else:
            inner = self.sequence({end}, depth + 1)
            self.expect(end)
        return _Atom(f"open {name} {inner} close {name}")

    def environment_name(self) -> str:
        if self.peek() != "{":
            raise self.fail("expected braced environment name")
        opening = self.take()
        start = opening.position + 1
        end = self.expression.find("}", start, self.end)
        if end < 0:
            raise self.fail("unclosed environment name")
        name = self.expression[start:end]
        if not name:
            raise self.fail("empty environment name", start)
        for offset, char in enumerate(name, start):
            if not LETTER.fullmatch(char):
                raise self.fail("expected environment name", offset)
        while self.index < len(self.tokens) and self.tokens[self.index].position < end:
            self.take()
        self.expect("}")
        return name

    def matrix(self, depth: int, position: int) -> _Atom:
        name = self.environment_name()
        if name not in MATRICES:
            raise self.fail(f"unsupported environment {name!r}", position)
        self.guard(depth + 1)
        rows: list[list[str]] = []
        row: list[str] = []
        while True:
            row.append(self.sequence({"&", r"\\", r"\end"}, depth + 1))
            separator = self.take()
            if separator.value == "&":
                continue
            rows.append(row)
            if separator.value == r"\end":
                end_position = separator.position
                break
            if self.peek() == r"\end":  # a conventional trailing row break
                end_position = self.take().position
                break
            row = []
        end_name = self.environment_name()
        if end_name != name:
            raise self.fail(f"expected end of {name!r}", end_position)
        width = len(rows[0])
        if any(len(row) != width for row in rows):
            raise self.fail("matrix rows must have equal numbers of columns", position)
        if name == "cases":
            if width != 2:
                raise self.fail("cases requires a value and condition in each row", position)
            words = [f"start cases {len(rows)} {'case' if len(rows) == 1 else 'cases'}"]
            for index, (value, condition) in enumerate(rows, 1):
                words.append(
                    f"case {index} value {value} end value condition {condition} end condition end case"
                )
            words.append("end cases")
            return _Atom(" ".join(words))
        label = MATRICES[name]
        words = [
            f"start {label} {len(rows)} {'row' if len(rows) == 1 else 'rows'} "
            f"{width} {'column' if width == 1 else 'columns'}"
        ]
        for index, row in enumerate(rows, 1):
            words.append(f"row {index}")
            for column, cell in enumerate(row, 1):
                words.append(f"column {column} {cell} end column")
            words.append("end row")
        words.append(f"end {label}")
        return _Atom(" ".join(words))

    def text_label(self, *, operator: bool = False) -> _Atom:
        if self.peek() != "{":
            raise self.fail("expected braced text")
        opening = self.take()
        start = opening.position + 1
        end = self.expression.find("}", start, self.end)
        if end < 0:
            raise self.fail("unclosed text label")
        raw = self.expression[start:end]
        for offset, char in enumerate(raw, start):
            if char in "{}\\" or (not char.isprintable() and char not in " \t\n\r"):
                raise self.fail(
                    "text labels cannot contain TeX commands, braces or control characters", offset
                )
        label = " ".join(raw.split())
        if not label:
            raise self.fail("empty text label", start)
        if operator and not re.fullmatch(r"[a-zA-Z]+(?: [a-zA-Z]+)*", label):
            raise self.fail("operator names must contain only letters and spaces", start)
        while self.index < len(self.tokens) and self.tokens[self.index].position < end:
            self.take()
        self.expect("}")
        return _Atom(
            f"operator {label} end operator" if operator else f"start text {label} end text"
        )

    def atom(self, depth: int) -> _Atom:
        self.guard(depth)
        item = self.take()
        token = item.value
        if token in GROUPS:
            return self.group(token, depth)
        if token == r"\left":
            delimiter = self.take()
            if delimiter.value not in SIZED_GROUPS:
                raise self.fail("unsupported sized delimiter", delimiter.position)
            return self.group(delimiter.value, depth, sized=True)
        if token == "{":
            inner = self.sequence({"}"}, depth + 1)
            self.expect("}")
            return _Atom(f"start group {inner} end group")
        if token in (r"\frac", r"\dfrac", r"\tfrac", r"\binom"):
            top = self.argument(depth, braced=True)
            bottom = self.argument(depth, braced=True)
            if token == r"\binom":
                return _Atom(f"start binomial {top} choose {bottom} end binomial")
            return _Atom(f"start fraction {top} over {bottom} end fraction")
        if token == r"\sqrt":
            label = "square root"
            if self.peek() == "[":
                self.take()
                order = self.sequence({"]"}, depth + 1)
                self.expect("]")
                label = "cube root" if order == "3" else f"root of order {order}"
            return _Atom(f"{label} of {self.argument(depth, braced=True)} end root")
        if token in (r"\text", r"\operatorname"):
            return self.text_label(operator=token == r"\operatorname")
        if token == r"\begin":
            return self.matrix(depth, item.position)
        if token in FONTS:
            label = FONTS[token]
            return _Atom(f"{label} {self.argument(depth, braced=True)} end {label}")
        if token in ACCENTS:
            label = ACCENTS[token]
            arg = self.argument(depth, braced=True)
            if label in ("hat", "bar", "tilde", "dot", "double dot") and LETTER.fullmatch(arg):
                return _Atom(f"{arg} {label}")
            prefix = "" if label == "vector" else "start "
            return _Atom(f"{prefix}{label} {arg} end {label}")
        if token in LIMITS:
            return _Atom(LIMITS[token], limits=True)
        if token in FUNCTIONS:
            return _Atom(FUNCTIONS[token])
        if token in SYMBOLS:
            return _Atom(
                SYMBOLS[token],
                token in GREEK
                or token
                in (
                    r"\infty",
                    "∞",
                    r"\partial",
                    "∂",
                    r"\nabla",
                    "∇",
                    r"\emptyset",
                    r"\varnothing",
                    "∅",
                ),
            )
        if LETTER.fullmatch(token) or NUMBER.fullmatch(token):
            return _Atom(token)
        raise self.fail(f"unsupported or misplaced token {token!r}", item.position)


def speak(expression: str) -> str:
    """Return English speech text; raise :class:`MathError` on unsupported input.

    The reader preserves written order, not mathematical meaning inferred from
    algebra. It is deterministic, offline, and bounded in input and nesting.
    """
    if not isinstance(expression, str):
        raise TypeError("expression must be a string")
    if len(expression) > MAX_LENGTH:
        raise MathError(f"expression exceeds {MAX_LENGTH} characters", MAX_LENGTH, expression)
    start = len(expression) - len(expression.lstrip())
    end = len(expression.rstrip())
    if start == len(expression):
        raise MathError("empty expression", start, expression)
    text = expression[start:end]
    for left, right in WRAPPERS:
        if text.startswith(left):
            if not text.endswith(right) or len(text) < len(left) + len(right):
                raise MathError("unmatched math delimiter", start, expression)
            start += len(left)
            end -= len(right)
            break
    return _Reader(expression, start, end).sequence({None}, 0)


def speak_ssml(expression: str) -> str:
    """Return an escaped, engine-neutral SSML 1.0 document."""
    root = Element(
        "speak",
        {"xmlns": "http://www.w3.org/2001/10/synthesis", "version": "1.0", "xml:lang": "en-US"},
    )
    root.text = speak(expression)
    return tostring(root, encoding="unicode")


def _bounded_lines(stream: TextIO) -> Iterator[tuple[int, str, bool]]:
    # Consume oversized lines in bounded chunks, preserving subsequent records.
    line_number = 0
    while True:
        raw = stream.readline(MAX_LENGTH + 2)
        if not raw:
            return
        line_number += 1
        terminated = raw.endswith("\n")
        value = raw[:-1] if terminated else raw
        if len(value) > MAX_LENGTH:
            while not terminated:
                part = stream.readline(MAX_LENGTH + 2)
                if not part or part.endswith("\n"):
                    break
            yield line_number, value[: MAX_LENGTH + 1], True
        else:
            yield line_number, value, False


def _run_jsonl(stream: TextIO) -> int:
    failed = False
    for line, expression, oversized in _bounded_lines(stream):
        record: dict[str, object] = {"line": line}
        try:
            if oversized:
                raise MathError(
                    f"expression exceeds {MAX_LENGTH} characters", MAX_LENGTH, expression
                )
            record.update(ok=True, speech=speak(expression))
        except MathError as error:
            failed = True
            record.update(ok=False, error=error.as_dict())
        print(json.dumps(record, ensure_ascii=True))
    return 2 if failed else 0


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point; returns an exit status."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expression", nargs="?", help="one expression, or use stdin")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument(
        "--format",
        choices=("text", "json", "ssml"),
        default="text",
        help="single-expression output format (default: text)",
    )
    formats.add_argument(
        "--jsonl",
        action="store_true",
        help="read one expression per input line; emit JSON results and continue on errors",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)
    if args.jsonl:
        if args.expression is not None:
            parser.error("--jsonl reads expressions from stdin; omit the expression argument")
        return _run_jsonl(sys.stdin)
    try:
        expression = (
            args.expression if args.expression is not None else sys.stdin.read(MAX_LENGTH + 1)
        )
        if args.format == "ssml":
            print(speak_ssml(expression))
        else:
            result = speak(expression)
            print(
                json.dumps({"speech": result}, ensure_ascii=True)
                if args.format == "json"
                else result
            )
    except MathError as exc:
        parser.error(str(exc))
    return 0


def cli() -> int:
    """Executable entry point with a predictable UTF-8 pipe/file encoding."""
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")
    try:
        return main()
    except UnicodeDecodeError:
        print("mathphrase: stdin must be valid UTF-8", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(cli())
