"""Convert AsciiMath, the calculator-style notation, to LaTeX."""

from __future__ import annotations

import re

from .errors import MathError
from .tables import FUNCTIONS, GREEK, LIMITS

CONSTANTS = {
    "**": r"\star", "***": r"\star", "*": r"\cdot", "//": "/", "\\\\": r"\backslash",
    "xx": r"\times", "-:": r"\div", "o+": r"\oplus", "ox": r"\otimes", "o.": r"\odot",
    "^^": r"\wedge", "vv": r"\vee", "nn": r"\cap", "uu": r"\cup", "+-": r"\pm", "-+": r"\mp",
    "!=": r"\neq", "<": "<", ">": ">", "<=": r"\leq", ">=": r"\geq", "-=": r"\equiv",
    "~=": r"\cong", "~~": r"\approx", "~": r"\sim", "prop": r"\propto", "in": r"\in",
    "!in": r"\notin", "sub": r"\subset", "sup": r"\supset", "sube": r"\subseteq",
    "supe": r"\supseteq", "->": r"\to", "|->": r"\mapsto", "=>": r"\implies",
    "<=>": r"\iff", "larr": r"\leftarrow", "rarr": r"\rightarrow", "harr": r"\leftrightarrow",
    "and": r"\text{and}", "or": r"\text{or}", "not": r"\neg", "if": r"\text{if}",
    "AA": r"\forall", "EE": r"\exists", "_|_": r"\perp", "TT": r"\top", "|--": r"\vdash",
    "|==": r"\models", "oo": r"\infty", "del": r"\partial", "grad": r"\nabla", "O/": r"\emptyset",
    "aleph": r"\aleph", "...": r"\ldots", "cdots": r"\cdots", "vdots": r"\vdots",
    "ddots": r"\ddots", ":.": r"\therefore", "/_": r"\angle", "CC": r"\mathbb{C}",
    "NN": r"\mathbb{N}", "QQ": r"\mathbb{Q}", "RR": r"\mathbb{R}", "ZZ": r"\mathbb{Z}",
    "mod": r"\bmod", "oint": r"\oint",
}  # fmt: skip
UNARY = {
    "sqrt": r"\sqrt", "hat": r"\hat", "bar": r"\bar", "vec": r"\vec", "dot": r"\dot",
    "ddot": r"\ddot", "tilde": r"\tilde", "ul": r"\underline", "bb": r"\mathbf",
    "bbb": r"\mathbb", "cc": r"\mathcal", "tt": r"\mathtt", "fr": r"\mathfrak", "sf": r"\mathsf",
    "abs": ("|", "|"), "norm": (r"\|", r"\|"), "floor": (r"\lfloor", r"\rfloor"),
    "ceil": (r"\lceil", r"\rceil"), "cancel": r"\cancel",
}  # fmt: skip
BINARY = {"frac", "root", "stackrel", "overset", "underset"}
LEFT = {"(": "(", "[": "[", "{": r"\{", "(:": r"\langle", "{:": "."}
RIGHT = {")": ")", "]": "]", "}": r"\}", ":)": r"\rangle", ":}": "."}
NAMES = {c[1:]: c for c in [*FUNCTIONS, *LIMITS, *GREEK] if c[1:].isalpha()}
NAMES.update({"phi": r"\varphi", "varphi": r"\phi"})
KEYS = sorted({*CONSTANTS, *UNARY, *BINARY, *LEFT, *RIGHT, *NAMES}, key=len, reverse=True)
TOKEN = re.compile(
    r"\"[^\"]*\"|text\([^)]*\)|[0-9]+(?:\.[0-9]+)?|" + "|".join(map(re.escape, KEYS)) + r"|\S"
)


class _Reader:
    def __init__(self, source: str):
        self.source = source
        self.tokens = [(m.group(), m.start()) for m in TOKEN.finditer(source)]
        self.index = 0
        self.depth = 0

    def peek(self) -> str | None:
        return self.tokens[self.index][0] if self.index < len(self.tokens) else None

    def fail(self, message: str) -> MathError:
        at = self.tokens[self.index][1] if self.index < len(self.tokens) else len(self.source)
        return MathError(message, at, self.source)

    def take(self) -> str:
        if self.index >= len(self.tokens):
            raise self.fail("unexpected end of AsciiMath")
        self.index += 1
        return self.tokens[self.index - 1][0]

    def expression(self, stop_bar: bool = False) -> str:
        self.depth += 1
        if self.depth > 48:
            raise self.fail("AsciiMath nested too deeply")
        parts = []
        while (token := self.peek()) is not None and token not in RIGHT:
            if stop_bar and token == "|":
                break
            parts.append(self.fraction())
        self.depth -= 1
        return " ".join(parts)

    def fraction(self) -> str:
        top, bare = self.scripted()
        if self.peek() == "/":
            self.take()
            _, bottom = self.scripted()
            return rf"\frac{{{bare}}}{{{bottom}}}"
        return top

    def scripted(self) -> tuple[str, str]:
        """Return the reading as written, and with outer parentheses dropped."""
        said, bare = self.simple()
        low = high = ""
        if self.peek() == "_":
            self.take()
            low = "_{" + self.simple()[1] + "}"
        if self.peek() == "^":
            self.take()
            high = "^{" + self.simple()[1] + "}"
        if low or high:
            return said + low + high, said + low + high
        return said, bare

    def simple(self) -> tuple[str, str]:
        token = self.take()
        if token in LEFT:
            return self.bracket(token)
        if token == "|":
            body = self.expression(stop_bar=True)
            if self.peek() != "|":
                return "|", "|"
            self.take()
            return (rf"\left| {body} \right|",) * 2
        if token in UNARY:
            command, body = UNARY[token], self.simple()[1]
            if isinstance(command, tuple):
                return (rf"\left{command[0]} {body} \right{command[1]}",) * 2
            return (f"{command}{{{body}}}",) * 2
        if token in BINARY:
            first, second = self.simple()[1], self.simple()[1]
            if token == "root":
                return (rf"\sqrt[{first}]{{{second}}}",) * 2
            name = "overset" if token == "stackrel" else token
            return (rf"\{name}{{{first}}}{{{second}}}",) * 2
        if token.startswith(('"', "text(")):
            text = token[1:-1] if token[0] == '"' else token[5:-1]
            text = re.sub(r"([%&#$_])", r"\\\1", text)
            return (rf"\text{{{text}}}" if text.strip() else "",) * 2
        if token in CONSTANTS:
            return (CONSTANTS[token],) * 2
        if token in NAMES:
            return (NAMES[token],) * 2
        if token in ("_", "^", "/") or token in RIGHT:
            self.index -= 1
            raise self.fail(f"unexpected {token!r}")
        return token, token

    def bracket(self, opening: str) -> tuple[str, str]:
        start = self.index
        matrix = self.matrix(opening)
        if matrix:
            return matrix, matrix
        self.index = start
        body = self.expression()
        closing = self.peek()
        if closing not in RIGHT:
            raise self.fail(f"missing partner for {opening!r}")
        self.take()
        left, right = LEFT[opening], RIGHT[closing]
        if "." in (left, right):
            return (body if left == right else rf"\left{left} {body} \right{right}"), body
        return f"{left} {body} {right}", body

    def matrix(self, opening: str) -> str:
        """``[[a,b],[c,d]]`` is a matrix when every row has the same length."""
        rows: list[list[str]] = []
        while True:
            if self.peek() not in ("[", "("):
                return ""
            closer = {"[": "]", "(": ")"}[self.take()]
            row = [""]
            while self.peek() not in (closer, None):
                if self.peek() in RIGHT:
                    return ""
                if self.peek() == ",":
                    self.take()
                    row.append("")
                else:
                    row[-1] += " " + self.fraction()
            if self.peek() is None:
                return ""
            self.take()
            rows.append(row)
            if self.peek() == ",":
                self.take()
                continue
            break
        if self.peek() not in RIGHT or len(rows) < 2 or len({len(r) for r in rows}) != 1:
            return ""
        closing = self.take()
        body = r" \\ ".join(" & ".join(cell.strip() for cell in row) for row in rows)
        if opening == "{" and closing == ":}" and len(rows[0]) == 2:
            return rf"\begin{{cases}}{body}\end{{cases}}"
        name = {"(": "pmatrix", "[": "bmatrix"}.get(opening, "matrix")
        return rf"\begin{{{name}}}{body}\end{{{name}}}"


def read(source: str) -> str:
    """Convert AsciiMath such as ``(a+b)/sqrt(2)`` to LaTeX."""
    source = source.strip().strip("`")
    if len(source) > 8192:
        raise MathError("expression exceeds 8192 characters", 8192, source)
    reader = _Reader(source)
    result = reader.expression()
    if reader.peek() is not None:
        raise reader.fail(f"unexpected {reader.peek()!r}")
    if not result:
        raise MathError("empty expression", 0, source)
    return result
