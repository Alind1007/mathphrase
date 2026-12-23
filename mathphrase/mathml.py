"""MathML in both directions, using only the standard library."""

from __future__ import annotations

import re
from xml.etree import ElementTree
from xml.etree.ElementTree import Element, SubElement, tostring

from .errors import MathError
from .nodes import Node
from .speech import split_scripts, symbol_class
from .tables import ALIASES, FUNCTIONS, GREEK, LIMITS, SYMBOLS

NAMESPACE = "http://www.w3.org/1998/Math/MathML"
VARIANTS = {
    "bold": (0x1D400, 0x1D41A, 0x1D7CE),
    "sans serif": (0x1D5A0, 0x1D5BA, 0x1D7E2),
    "monospace": (0x1D670, 0x1D68A, 0x1D7F6),
    "blackboard bold": (0x1D538, 0x1D552, 0x1D7D8),
    "calligraphic": (0x1D49C, 0x1D4B6, None),
    "fraktur": (0x1D504, 0x1D51E, None),
}
HOLES = {
    "blackboard bold": dict(zip("CHNPQRZ", "ℂℍℕℙℚℝℤ", strict=True)),
    "calligraphic": dict(zip("BEFHILMRego", "ℬℰℱℋℐℒℳℛℯℊℴ", strict=True)),
    "fraktur": dict(zip("CHIRZ", "ℭℌℑℜℨ", strict=True)),
}
ACCENT_CHARS = {
    "vector": "→", "overline": "‾", "underline": "_", "hat": "^", "bar": "‾",
    "tilde": "~", "dot": "˙", "double dot": "¨", "check": "ˇ",
}  # fmt: skip
FENCE_CHARS = {"<": "⟨", ">": "⟩", "||": "‖", ".": "", "|": "|"}
SIDES = {"floor": ("⌊", "⌋"), "ceil": ("⌈", "⌉")}
MATRIX_FENCES = {
    "pmatrix": "()", "bmatrix": "[]", "Bmatrix": "{}", "vmatrix": "||", "Vmatrix": "‖‖",
}  # fmt: skip


def styled(char: str, font: str) -> str:
    """Return the Unicode mathematical letter for a font, or the plain character."""
    if char in HOLES.get(font, {}):
        return HOLES[font][char]
    if font not in VARIANTS or not char.isascii():
        return char
    upper, lower, digit = VARIANTS[font]
    if char.isupper():
        return chr(upper + ord(char) - 65)
    if char.islower():
        return chr(lower + ord(char) - 97)
    return chr(digit + int(char)) if char.isdigit() and digit else char


class _Writer:
    def __init__(self) -> None:
        self.ids: dict[int, Element] = {}

    def add(self, parent: Element, tag: str, text: str = "", **attributes: str) -> Element:
        element = SubElement(parent, tag, attributes)
        if text:
            element.text = text
        return element

    def node(self, parent: Element, node: Node, font: str = "") -> Element:
        count = len(parent)
        getattr(self, "on_" + node.kind)(parent, node, font)
        if len(parent) != count + 1:  # pragma: no cover - every handler adds one element
            raise AssertionError(node.kind)
        self.ids[id(node)] = parent[-1]
        return parent[-1]

    def row(self, parent: Element, items: list[Node], font: str) -> Element:
        row = self.add(parent, "mrow")
        for index, item in enumerate(items):
            made = self.node(row, item, font)
            if item.kind == "sym" and item.value == "-":
                previous = items[index - 1] if index else None
                if symbol_class(previous) in ("edge", "bin", "rel", "punct"):
                    made.set("form", "prefix")
        return row

    def on_seq(self, parent, node, font):
        self.row(parent, node.kids, font)

    def on_group(self, parent, node, font):
        inner = node.kids[0]
        self.row(parent, inner.kids if inner.kind == "seq" else [inner], font)

    def on_num(self, parent, node, font):
        self.add(parent, "mn", "".join(styled(c, font) for c in node.value))

    def on_id(self, parent, node, font):
        extra = {"mathvariant": "normal"} if font == "roman" else {}
        self.add(parent, "mi", styled(node.value, font), **extra)

    def on_text(self, parent, node, font):
        self.add(parent, "mtext", node.value)

    def on_tag(self, parent, node, font):
        self.add(parent, "mtext", f"({node.value})")

    def on_unknown(self, parent, node, font):
        self.add(parent, "merror").append(self.leaf("mtext", node.value))

    def leaf(self, tag: str, text: str) -> Element:
        element = Element(tag)
        element.text = text
        return element

    def on_blank(self, parent, node, font):
        self.add(parent, "mrow")

    def on_sym(self, parent, node, font):
        if node.value in GREEK:
            extra = {"mathvariant": "normal"} if GREEK[node.value][2] == "capital" else {}
            self.add(parent, "mi", GREEK[node.value][0], **extra)
        elif node.value in ("|", "||"):
            self.add(parent, "mo", FENCE_CHARS[node.value], stretchy="false")
        else:
            char, kind, _ = SYMBOLS[node.value]
            self.add(parent, "mi" if kind == "ord" and char.isalpha() else "mo", char)

    def on_fn(self, parent, node, font):
        self.add(parent, "mi", FUNCTIONS[node.value])

    def on_op(self, parent, node, font):
        self.add(parent, "mi", node.value, mathvariant="normal")

    def on_big(self, parent, node, font):
        char = LIMITS[node.value]
        if char.isascii():
            self.add(parent, "mi", char)
        else:
            self.add(parent, "mo", char, largeop="true")

    def on_frac(self, parent, node, font):
        element = self.add(parent, "mfrac")
        for kid in node.kids:
            self.node(element, kid, font)

    def on_binom(self, parent, node, font):
        row = self.add(parent, "mrow")
        self.add(row, "mo", "(")
        element = self.add(row, "mfrac", linethickness="0")
        for kid in node.kids:
            self.node(element, kid, font)
        self.add(row, "mo", ")")

    def on_root(self, parent, node, font):
        element = self.add(parent, "mroot" if len(node.kids) == 2 else "msqrt")
        for kid in node.kids:
            self.node(element, kid, font)

    def on_fence(self, parent, node, font):
        opening, closing = node.value.split(" ")
        row = self.add(parent, "mrow")
        left = SIDES.get(opening, (FENCE_CHARS.get(opening, opening),))[0]
        right = SIDES.get(closing, (FENCE_CHARS.get(closing, closing),))[-1]
        if left:
            self.add(row, "mo", left, fence="true", form="prefix")
        self.node(row, node.kids[0], font)
        if right:
            self.add(row, "mo", right, fence="true", form="postfix")

    def on_font(self, parent, node, font):
        body = node.kids[0]
        if node.value == "roman" and body.kind == "seq" and all(k.kind == "id" for k in body.kids):
            self.add(parent, "mi", "".join(k.value for k in body.kids), mathvariant="normal")
        else:
            self.node(parent, body, node.value)

    def on_accent(self, parent, node, font):
        below = node.value == "underline"
        element = self.add(parent, "munder" if below else "mover")
        element.set("accentunder" if below else "accent", "true")
        self.node(element, node.kids[0], font)
        wide = "true" if node.value in ("overline", "underline", "vector") else "false"
        self.add(element, "mo", ACCENT_CHARS[node.value], stretchy=wide)

    def on_over(self, parent, node, font):
        element = self.add(parent, "mover")
        for kid in node.kids:
            self.node(element, kid, font)

    def on_under(self, parent, node, font):
        element = self.add(parent, "munder")
        for kid in node.kids:
            self.node(element, kid, font)

    def on_not(self, parent, node, font):
        element = self.node(self.add(parent, "mrow"), node.kids[0], font)
        element.text = (element.text or "") + "\u0338"

    def on_box(self, parent, node, font):
        self.node(self.add(parent, "menclose", notation="box"), node.kids[0], font)

    def on_cancel(self, parent, node, font):
        box = self.add(parent, "menclose", notation="updiagonalstrike")
        self.node(box, node.kids[0], font)

    def on_script(self, parent, node, font):
        scripts = split_scripts(node)
        base = node.kids[0]
        marks = "".join(
            ("′" if op[0] == "'" else "!") * min(int(op[1:]), 9)
            for op in node.value.split()
            if op[0] in "'!"
        )
        low, high = scripts.get("_"), scripts.get("^")
        limits = base.kind == "big" and base.value not in (r"\int", r"\iint", r"\iiint", r"\oint")
        names = ("munder", "mover", "munderover") if limits else ("msub", "msup", "msubsup")
        primes = marks.replace("!", "")
        row = self.add(parent, "mrow") if "!" in marks else parent
        if low is None and high is None and not primes:
            self.node(row, base, font)
        else:
            raised = high is not None or primes
            kind = names[2] if low is not None and raised else names[1] if raised else names[0]
            element = self.add(row, kind)
            self.node(element, base, font)
            if low is not None:
                self.node(element, low, font)
            if raised:
                if primes and high is not None:
                    group = self.add(element, "mrow")
                    self.add(group, "mo", primes)
                    self.node(group, high, font)
                elif high is not None:
                    self.node(element, high, font)
                else:
                    self.add(element, "mo", primes)
        if "!" in marks:
            self.add(row, "mo", "!" * marks.count("!"))

    def table(self, parent, node, font, align=""):
        element = self.add(parent, "mtable", **({"columnalign": align} if align else {}))
        cols = node.cols or 1
        for start in range(0, len(node.kids), cols):
            row = self.add(element, "mtr")
            for cell in node.kids[start : start + cols]:
                self.node(self.add(row, "mtd"), cell, font)

    def on_matrix(self, parent, node, font):
        fences = MATRIX_FENCES.get(node.value)
        row = self.add(parent, "mrow")
        if fences:
            self.add(row, "mo", fences[0], fence="true", form="prefix")
        self.table(row, node, font)
        if fences:
            self.add(row, "mo", fences[1], fence="true", form="postfix")

    def on_cases(self, parent, node, font):
        row = self.add(parent, "mrow")
        self.add(row, "mo", "{", fence="true", form="prefix")
        self.table(row, node, font, "left")

    def on_lines(self, parent, node, font):
        self.table(parent, node, font, "left")


def write(tree: Node, *, display: bool = False, alttext: str = "", latex: str = "") -> str:
    """Serialize a tree as MathML with optional alt text and TeX annotation."""
    attributes = {"xmlns": NAMESPACE, "display": "block" if display else "inline"}
    if alttext:
        attributes["alttext"] = alttext
    root = Element("math", attributes)
    holder = SubElement(root, "semantics") if latex else root
    writer = _Writer()
    writer.node(holder, tree)
    if latex:
        writer.add(holder, "annotation", latex, encoding="application/x-tex")
    return tostring(root, encoding="unicode")


# -- reading MathML ------------------------------------------------------------

CHARS = {
    **{char: command for command, (char, *_) in SYMBOLS.items()},
    **{value[0]: command for command, value in GREEK.items()},
    **{char: command for command, char in LIMITS.items() if len(char) == 1},
    **{k: v for k, v in ALIASES.items() if not k.startswith("\\")},
    "−": "-", "→": r"\to", "‖": r"\|", "⟨": r"\langle", "⟩": r"\rangle", "{": r"\{", "}": r"\}",
    "⌊": r"\lfloor", "⌋": r"\rfloor", "⌈": r"\lceil", "⌉": r"\rceil", "′": r"\prime",
    "″": r"\prime\prime", "‴": r"\prime\prime\prime", "ⅆ": "d", "ⅇ": "e", "ⅈ": "i",
    "\u2061": "", "\u2062": "", "\u2063": "", "\u2064": "", "\u200b": "",
}  # fmt: skip
PLAIN = {
    styled(c, f): (c, f)
    for f in VARIANTS
    for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789"
    if styled(c, f) != c
}
FONT_COMMANDS = {
    "bold": r"\mathbf", "sans serif": r"\mathsf", "monospace": r"\mathtt",
    "blackboard bold": r"\mathbb", "calligraphic": r"\mathcal", "fraktur": r"\mathfrak",
}  # fmt: skip
MATHVARIANT = {
    "bold": "bold", "bold-italic": "bold", "double-struck": "blackboard bold",
    "script": "calligraphic", "fraktur": "fraktur", "sans-serif": "sans serif",
    "monospace": "monospace",
}  # fmt: skip
OVER = {
    "→": r"\vec", "⃗": r"\vec", "‾": r"\overline", "¯": r"\overline", "―": r"\overline",
    "^": r"\hat", "ˆ": r"\hat", "~": r"\tilde", "˜": r"\tilde", "˙": r"\dot", "¨": r"\ddot",
    "ˇ": r"\check", "_": r"\overline",
}  # fmt: skip
WORDS = {name.replace(" ", ""): command for command, name in FUNCTIONS.items()} | {
    name.replace(" ", ""): command for command, name in LIMITS.items() if name[0].isascii()
}
STACK = "\x02"  # a bar-less fraction: a binomial once its parentheses are seen
PAIRS = {"(": ")", "[": "]", r"\{": r"\}", r"\langle": r"\rangle"}


class _Reader:
    def __init__(self) -> None:
        self.depth = 0

    def kids(self, element: Element) -> list[Element]:
        return [kid for kid in element if isinstance(kid.tag, str)]

    def brace(self, element: Element) -> str:
        return "{" + self.read(element) + "}"

    def char(self, text: str) -> str:
        out = []
        for char in text:
            if char in PLAIN:
                letter, font = PLAIN[char]
                out.append(f"{FONT_COMMANDS[font]}{{{letter}}}")
            elif char in CHARS:
                out.append(CHARS[char])
            elif char.isascii() and (char.isalnum() or char in "+-=/<>(),[]|:;.!?*'"):
                out.append(char)
            elif char.isspace():
                continue
            elif char in "%#&$_":
                out.append("\\" + char)
            else:
                raise MathError(f"unsupported MathML character {char!r}")
        return " ".join(out)

    def read(self, element: Element) -> str:
        self.depth += 1
        if self.depth > 100:
            raise MathError("MathML nested too deeply")
        tag = element.tag.rsplit("}", 1)[-1]
        method = getattr(self, "on_" + tag, None)
        if method is None:
            raise MathError(f"unsupported MathML element <{tag}>")
        result = method(element)
        self.depth -= 1
        return result

    def on_mrow(self, element: Element) -> str:
        return self.balance([self.read(kid) for kid in self.kids(element)])

    on_math = on_mstyle = on_mpadded = on_mrow
    on_mtd = on_mrow

    def balance(self, parts: list[str]) -> str:
        """Pair a lone opening delimiter, as in piecewise tables, with ``\\right.``"""
        if len(parts) >= 2 and parts[0] in PAIRS and PAIRS[parts[0]] not in parts:
            if parts[0] == r"\{" and r"\begin{matrix}" in parts[1] and len(parts) == 2:
                return r"\begin{cases}" + matrix_body(parts[1]) + r"\end{cases}"
        if len(parts) == 3 and parts[1].startswith((STACK, r"\begin{matrix}")):
            name = {"( )": "p", "[ ]": "b", r"\{ \}": "B", "| |": "v", r"\| \|": "V"}.get(
                f"{parts[0]} {parts[2]}", ""
            )
            if parts[1].startswith(STACK) and name == "p":
                return parts[1].replace(STACK, r"\binom")
            if name and parts[1].endswith(r"\end{matrix}"):
                return rf"\begin{{{name}matrix}}{matrix_body(parts[1])}\end{{{name}matrix}}"
        if len(parts) > 1 and parts[-1] == "|" and "|" not in parts[:-1]:
            return r"\left. " + " ".join(parts[:-1]) + r" \right|"
        return " ".join(part for part in parts if part)

    def on_semantics(self, element: Element) -> str:
        kids = self.kids(element)
        return self.read(kids[0]) if kids else ""

    def on_mi(self, element: Element) -> str:
        text = "".join((element.text or "").split())
        font = MATHVARIANT.get(element.get("mathvariant", ""))
        if text in WORDS:
            return WORDS[text]
        if len(text) > 1 and text.isascii() and text.isalpha():
            return rf"\operatorname{{{text}}}"
        said = self.char(text)
        return f"{FONT_COMMANDS[font]}{{{said}}}" if font and said else said

    def on_mn(self, element: Element) -> str:
        text = "".join((element.text or "").split())
        if re.fullmatch(r"[0-9]+(,[0-9]{3})+(\.[0-9]+)?", text):
            return text.replace(",", "{,}")
        if re.fullmatch(r"[0-9]*\.?[0-9]+", text):
            return text
        return self.char(text)

    def on_mo(self, element: Element) -> str:
        text = "".join((element.text or "").split())
        if text in WORDS:
            return WORDS[text]
        if text.endswith("\u0338"):
            return r"\not " + self.char(text[:-1])
        if len(text) > 1 and text.isascii() and text.isalpha():
            return rf"\operatorname{{{text}}}"
        return self.char(text)

    def on_mtext(self, element: Element) -> str:
        text = " ".join((element.text or "").replace("\u00a0", " ").split())
        return r"\text{" + re.sub(r"([%&#$_])", r"\\\1", text) + "}" if text else ""

    def on_ms(self, element: Element) -> str:
        return self.on_mtext(element)

    def on_mspace(self, element: Element) -> str:
        return ""

    on_mphantom = on_none = on_mspace

    def exact(self, element: Element, count: int) -> list[Element]:
        kids = self.kids(element)
        if len(kids) != count:
            tag = element.tag.rsplit("}", 1)[-1]
            raise MathError(f"<{tag}> needs {count} children")
        return kids

    def on_mfrac(self, element: Element) -> str:
        top, bottom = map(self.brace, self.exact(element, 2))
        if element.get("linethickness", "1").rstrip("pxemt%") in ("0", "0.0"):
            return STACK + top + bottom
        return rf"\frac{top}{bottom}"

    def on_msqrt(self, element: Element) -> str:
        return r"\sqrt{" + self.on_mrow(element) + "}"

    def on_mroot(self, element: Element) -> str:
        body, index = self.exact(element, 2)
        return rf"\sqrt[{self.read(index)}]{self.brace(body)}"

    def base(self, element: Element) -> str:
        tag = element.tag.rsplit("}", 1)[-1]
        said = self.read(element)
        single = tag in ("mi", "mn", "mo", "msqrt", "mfrac", "mover", "munder")
        whole = said.startswith((r"\left", "( ", "[ ", "| ")) or not self.kids(element)
        return said if single or whole else "{" + said + "}"

    def on_msup(self, element: Element) -> str:
        base, high = self.exact(element, 2)
        return f"{self.base(base)}^{self.brace(high)}"

    def on_msub(self, element: Element) -> str:
        base, low = self.exact(element, 2)
        return f"{self.base(base)}_{self.brace(low)}"

    def on_msubsup(self, element: Element) -> str:
        base, low, high = self.exact(element, 3)
        return f"{self.base(base)}_{self.brace(low)}^{self.brace(high)}"

    def on_munderover(self, element: Element) -> str:
        return self.on_msubsup(element)

    def on_mover(self, element: Element) -> str:
        base, high = self.exact(element, 2)
        mark = "".join((high.text or "").split())
        if mark in OVER and not self.kids(high):
            return OVER[mark] + self.brace(base)
        if self.read(base) in LIMITS:
            return f"{self.read(base)}^{self.brace(high)}"
        return rf"\overset{self.brace(high)}{self.brace(base)}"

    def on_munder(self, element: Element) -> str:
        base, low = self.exact(element, 2)
        if (low.text or "").strip() in ("_", "‾", "̲", "¯"):
            return r"\underline" + self.brace(base)
        if self.read(base) in LIMITS:
            return f"{self.read(base)}_{self.brace(low)}"
        return rf"\underset{self.brace(low)}{self.brace(base)}"

    def on_mfenced(self, element: Element) -> str:
        opening = self.char(element.get("open", "(")) or "."
        closing = self.char(element.get("close", ")")) or "."
        separators = "".join(element.get("separators", ",").split())
        parts = [self.read(kid) for kid in self.kids(element)]
        body = ""
        for index, part in enumerate(parts):
            if index and separators:
                body += f" {separators[min(index - 1, len(separators) - 1)]} "
            body += part
        return rf"\left{opening} {body} \right{closing}"

    def on_menclose(self, element: Element) -> str:
        notation = element.get("notation", "longdiv")
        body = self.on_mrow(element)
        if "box" in notation:
            return rf"\boxed{{{body}}}"
        if "strike" in notation:
            return rf"\cancel{{{body}}}"
        if notation == "radical":
            return rf"\sqrt{{{body}}}"
        raise MathError(f"unsupported menclose notation {notation!r}")

    def on_mtable(self, element: Element) -> str:
        rows = [" & ".join(self.on_mrow(cell) for cell in self.kids(r)) for r in self.kids(element)]
        return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"


def read(source: str) -> str:
    """Convert a presentation MathML string to LaTeX."""
    if len(source) > 200_000:
        raise MathError("MathML input is too large")
    if "<!DOCTYPE" in source.upper() or "<!ENTITY" in source.upper():
        raise MathError("MathML with a DOCTYPE or entities is not accepted")
    source = re.sub(
        r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)([a-zA-Z]+);", _entity, source
    )
    try:
        root = ElementTree.fromstring(source.strip())
    except ElementTree.ParseError as error:
        raise MathError(f"invalid MathML: {error}") from None
    return _Reader().read(root).replace(STACK, r"\binom")


def matrix_body(table: str) -> str:
    return table[len(r"\begin{matrix}") : -len(r"\end{matrix}")]


def _entity(match: re.Match[str]) -> str:
    from html import unescape

    text = unescape(match.group())
    if text == match.group():
        raise MathError(f"unknown entity {match.group()}")
    return "".join(f"&#{ord(char)};" for char in text)
