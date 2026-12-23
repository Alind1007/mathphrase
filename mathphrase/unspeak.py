"""Rebuild LaTeX from a structured reading: the proof that nothing was lost."""

from __future__ import annotations

import re

from .errors import MathError
from .tables import FUNCTIONS, GREEK, LIMITS, SYMBOLS, language

FONTS = {
    "bold": r"\mathbf", "roman": r"\mathrm", "italic": r"\mathit",
    "blackboard bold": r"\mathbb", "calligraphic": r"\mathcal", "sans serif": r"\mathsf",
    "monospace": r"\mathtt", "fraktur": r"\mathfrak",
}  # fmt: skip
ACCENTS = {
    "hat": r"\hat", "bar": r"\bar", "tilde": r"\tilde", "dot": r"\dot",
    "double dot": r"\ddot", "check": r"\check", "overline": r"\overline",
    "underline": r"\underline",
}  # fmt: skip
FENCES = {
    "parenthesis": ("(", ")"), "bracket": ("[", "]"), "brace": (r"\{", r"\}"),
    "angle bracket": (r"\langle", r"\rangle"), "floor": (r"\lfloor", r"\rfloor"),
    "ceiling": (r"\lceil", r"\rceil"), "vertical bar": ("|", "|"),
    "double vertical bar": (r"\|", r"\|"), "invisible delimiter": (".", "."),
}  # fmt: skip
COUNTS = {"": 1, "double ": 2, "triple ": 3}


def _phrases() -> dict[str, str]:
    words = language("en")["words"]
    table: dict[str, str] = {}
    for command in [*SYMBOLS, *FUNCTIONS, *LIMITS]:
        table.setdefault(words[command], command)
    for command, (_, name, variant) in GREEK.items():
        spoken = {"": name, "capital": f"capital {name.title()}"}.get(variant, f"variant {name}")
        table[spoken] = command
    table["vertical bar"] = "|"
    table["double vertical bar"] = r"\|"
    return table


PHRASES = _phrases()
LONGEST = max(len(p.split()) for p in PHRASES)


class _Words:
    def __init__(self, speech: str):
        self.speech = speech
        matches = list(re.finditer(r"\S+", speech))
        self.words = [m.group() for m in matches]
        self.offsets = [m.start() for m in matches] + [len(speech)]
        self.index = 0
        self.depth = 0

    def fail(self, message: str) -> MathError:
        at = self.offsets[min(self.index, len(self.words))]
        return MathError(message, at, self.speech, "pass text made with style='structured'")

    def at(self, phrase: str) -> bool:
        words = phrase.split()
        return self.words[self.index : self.index + len(words)] == words

    def accept(self, phrase: str) -> bool:
        if self.at(phrase):
            self.index += len(phrase.split())
            return True
        return False

    def expect(self, phrase: str) -> None:
        if not self.accept(phrase):
            raise self.fail(f"expected {phrase!r}")

    def choice(self, table) -> str | None:
        for phrase in sorted(table, key=lambda p: -len(p.split())):
            if self.accept(phrase):
                return phrase
        return None

    def literal(self, closing: str) -> str:
        start = self.index
        while self.index < len(self.words):
            if self.at(closing):
                text = " ".join(self.words[start : self.index])
                self.expect(closing)
                return text
            self.index += 1
        raise self.fail(f"expected {closing!r}")

    def until(self, closing: str) -> str:
        """Read items up to ``closing`` and consume it."""
        body = self.sequence()
        self.expect(closing)
        return body

    def sequence(self) -> str:
        self.depth += 1
        if self.depth > 200:
            raise self.fail("speech nested too deeply")
        parts = []
        while self.index < len(self.words):
            part = self.atom()
            if part is None:
                break
            parts.append(self.scripts(part))
        self.depth -= 1
        if not parts:
            raise self.fail("expected part of an equation")
        return " ".join(parts)

    def scripts(self, base: str) -> str:
        while True:
            if self.accept("squared"):
                base += "^{2}"
            elif self.accept("cubed"):
                base += "^{3}"
            elif self.accept("to the power of"):
                base += "^{" + self.until("end power") + "}"
            elif self.accept("subscript"):
                base += "_{" + self.until("end subscript") + "}"
            elif self.accept("lower limit"):
                base += "_{" + self.until("end lower limit") + "}"
            elif self.accept("upper limit"):
                base += "^{" + self.until("end upper limit") + "}"
            elif (mark := self.postfix()) is not None:
                base += mark
            elif re.fullmatch(r"[a-zA-Z]", base) and (accent := self.choice(ACCENTS)):
                base = ACCENTS[accent] + "{" + base + "}"
            else:
                return base

    def postfix(self) -> str | None:
        for word, mark in (("prime", "'"), ("factorial", "!")):
            for prefix, count in COUNTS.items():
                if self.accept(prefix + word):
                    return mark * count
            if self.index + 1 < len(self.words) and self.words[self.index + 1] == word:
                fold = re.fullmatch(r"([0-9]{1,4})-fold", self.words[self.index])
                if fold:
                    self.index += 2
                    return mark * int(fold.group(1))
        return None

    def atom(self) -> str | None:
        word = self.words[self.index]
        if word == "start":
            return self.construct()
        if self.accept("square root of"):
            return r"\sqrt{" + self.until("end root") + "}"
        if self.accept("cube root of"):
            return r"\sqrt[3]{" + self.until("end root") + "}"
        if self.accept("root of order"):
            order = self.until("of")
            return rf"\sqrt[{order}]" + "{" + self.until("end root") + "}"
        if self.accept("open"):
            return self.fence()
        if self.accept("operator"):
            return r"\operatorname{" + self.literal("end operator") + "}"
        if self.accept("unknown command"):
            return "\\" + self.literal("end command")
        if self.accept("vector"):
            return r"\vec{" + self.until("end vector") + "}"
        font = self.choice(FONTS)
        if font:
            return FONTS[font] + "{" + self.until(f"end {font}") + "}"
        for size in range(LONGEST, 0, -1):
            phrase = " ".join(self.words[self.index : self.index + size])
            if phrase in PHRASES:
                self.index += len(phrase.split())
                return PHRASES[phrase]
        if self.accept("blank"):
            return ""
        if re.fullmatch(r"[a-zA-Z]|[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?|\.[0-9]+", word):
            self.index += 1
            return word.replace(",", "{,}")
        return None

    def fence(self) -> str:
        opening = self.choice(FENCES)
        if not opening:
            raise self.fail("expected a delimiter name")
        body = self.until("close")
        closing = self.choice(FENCES)
        if not closing:
            raise self.fail("expected a delimiter name")
        left, right = FENCES[opening][0], FENCES[closing][1]
        if left in ("|", r"\|", ".") or right in ("|", r"\|", "."):
            return rf"\left{left} {body} \right{right}"
        return f"{left} {body} {right}"

    def construct(self) -> str:
        self.index += 1
        if self.accept("fraction"):
            top = self.until("over")
            return rf"\frac{{{top}}}{{{self.until('end fraction')}}}"
        if self.accept("binomial"):
            top = self.until("choose")
            return rf"\binom{{{top}}}{{{self.until('end binomial')}}}"
        if self.accept("group"):
            return "{" + self.until("end group") + "}"
        if self.accept("text"):
            return r"\text{" + re.sub(r"([%&#$_])", r"\\\1", self.literal("end text")) + "}"
        if self.accept("tag"):
            return r"\tag{" + self.literal("end tag") + "}"
        for name, command in (("above", r"\overset"), ("below", r"\underset")):
            if self.accept(name):
                base = self.until("label")
                return f"{command}{{{self.until(f'end {name}')}}}{{{base}}}"
        for name, command in (("negation", r"\not"), ("box", r"\boxed"), ("cancel", r"\cancel")):
            if self.accept(name):
                return f"{command}{{{self.until(f'end {name}')}}}"
        for label, name in (
            ("determinant-style matrix", "vmatrix"),
            ("double-bar matrix", "Vmatrix"),
            ("matrix", "pmatrix"),
        ):
            if self.accept(label):
                return self.matrix(label, name)
        if self.accept("cases"):
            self.index += 2  # "2 cases"
            rows = []
            while not self.accept("end cases"):
                self.expect(f"case {len(rows) + 1} value")
                value = self.until("end value")
                self.expect("condition")
                condition = self.until("end condition")
                self.expect("end case")
                rows.append(f"{value} & {condition}")
            return r"\begin{cases}" + r" \\ ".join(rows) + r"\end{cases}"
        accent = self.choice(ACCENTS)
        if accent:
            return ACCENTS[accent] + "{" + self.until(f"end {accent}") + "}"
        if self.index + 1 < len(self.words) and self.words[self.index + 1] == "lines":
            self.index += 2
            rows = []
            while not self.accept("end lines"):
                self.expect(f"line {len(rows) + 1}")
                rows.append(self.until("end line"))
            return r"\begin{aligned}" + r" \\ ".join(rows) + r"\end{aligned}"
        raise self.fail("unknown construct")

    def matrix(self, label: str, name: str) -> str:
        self.index += 4  # "2 rows 2 columns"
        rows = []
        while not self.accept(f"end {label}"):
            self.expect(f"row {len(rows) + 1}")
            cells = []
            while not self.accept("end row"):
                self.expect(f"column {len(cells) + 1}")
                cells.append(self.until("end column"))
            rows.append(" & ".join(cells))
        return rf"\begin{{{name}}}" + r" \\ ".join(rows) + rf"\end{{{name}}}"


def to_latex(speech: str) -> str:
    """Turn a structured English reading back into LaTeX.

    Bracket shape around matrices and purely visual details (spacing, font size)
    are not spoken, so they come back in a canonical form.
    """
    if not isinstance(speech, str):
        raise TypeError("speech must be a string")
    words = _Words(speech)
    if not words.words:
        raise MathError("empty speech", 0, speech)
    try:
        result = words.sequence()
    except RecursionError:
        raise words.fail("speech nested too deeply") from None
    if words.index < len(words.words):
        raise words.fail(f"did not understand {words.words[words.index]!r}")
    return result
