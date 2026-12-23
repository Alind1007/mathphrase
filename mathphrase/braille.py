"""Nemeth Braille Code output (Unicode cells) for common mathematics.

The cells and rules are checked against Speech Rule Engine on a shared corpus;
see ``docs/COMPARISON.md``. Constructs that are not covered raise ``MathError``
instead of producing doubtful Braille.
"""

from __future__ import annotations

from .errors import MathError
from .nodes import Node
from .speech import split_scripts, symbol_class
from .tables import GREEK, LIMITS, SYMBOLS

SPACE = "⠀"
NUMBER = "⠼"
CAPITAL = "⠠"
LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz", "⠁⠃⠉⠙⠑⠋⠛⠓⠊⠚⠅⠇⠍⠝⠕⠏⠟⠗⠎⠞⠥⠧⠺⠭⠽⠵", strict=True))
DIGITS = dict(zip("0123456789", "⠴⠂⠆⠒⠲⠢⠖⠶⠦⠔", strict=True)) | {".": "⠨", ",": "⠠"}
GREEK_LETTERS = {
    "alpha": "a", "beta": "b", "gamma": "g", "delta": "d", "epsilon": "e", "zeta": "z",
    "iota": "i", "kappa": "k", "lambda": "l", "mu": "m", "nu": "n", "xi": "x",
    "omicron": "o", "pi": "p", "rho": "r", "sigma": "s", "tau": "t", "upsilon": "u",
    "phi": "f", "omega": "w",
}  # fmt: skip
GREEK_CELLS = {name: LETTERS[letter] for name, letter in GREEK_LETTERS.items()} | {
    "eta": "⠱", "theta": "⠹", "chi": "⠯", "psi": "⠽",
}  # fmt: skip
FENCES = {
    "(": "⠷", ")": "⠾", "[": "⠈⠷", "]": "⠈⠾", "{": "⠨⠷", "}": "⠨⠾", "<": "⠨⠨⠷",
    ">": "⠨⠨⠾", "|": "⠳", "||": "⠳⠳", ".": "",
}  # fmt: skip
SIDES = {"floor": ("⠈⠰⠷", "⠈⠰⠾"), "ceil": ("⠈⠘⠷", "⠈⠘⠾")}
FONTS = {"bold": "⠸", "blackboard bold": "⠈", "calligraphic": "⠈", "fraktur": "⠸",
         "sans serif": "⠠⠨", "roman": "", "italic": "", "monospace": ""}  # fmt: skip
ACCENTS = {"vector": "⠫⠕", "hat": "⠸⠣", "dot": "⠡", "double dot": "⠡⠡", "tilde": "⠈⠱"}
INTEGRALS = {r"\int": "⠮", r"\iint": "⠮⠮", r"\iiint": "⠮⠮⠮", r"\oint": "⠮⠈⠫⠉⠻"}
BIG = {r"\sum": "⠨⠠⠎", r"\prod": "⠨⠠⠏", r"\bigcup": "⠨⠬", r"\bigcap": "⠨⠩"}
MATRIX = {"pmatrix": ("⠠⠷", "⠠⠾"), "bmatrix": ("⠠⠈⠷", "⠠⠈⠾"), "vmatrix": ("⠠⠳", "⠠⠳")}


class Nemeth:
    """Append cells while tracking script level and the numeric indicator."""

    def __init__(self) -> None:
        self.out: list[str] = []
        self.level = ""  # level the next item belongs to
        self.written = ""  # level a reader is currently on
        self.enclosed = 0
        self.whole = False  # writing a whole equation, not a part of one
        self.fresh = False  # the next number needs an indicator whatever precedes it

    def last(self) -> str:
        return self.out[-1] if self.out else SPACE

    def put(self, cells: str) -> None:
        """Write cells at the current level, adding a level indicator if it changed."""
        if not cells:
            return
        if self.written != self.level and cells[0] != SPACE:
            self.out.extend(self.level or "⠐")
            self.written = self.level
        for cell in cells:
            if cell == SPACE:
                if self.out and self.last() != SPACE:
                    self.out.append(SPACE)
                self.written = ""
            else:
                if self.written != self.level:
                    self.out.extend(self.level or "⠐")
                    self.written = self.level
                self.out.append(cell)

    def unsupported(self, node: Node, what: str) -> MathError:
        return MathError(f"{what} is not supported in Braille yet", node.start)

    def node(self, node: Node, before: Node | None = None, after: Node | None = None) -> None:
        method = getattr(self, "on_" + node.kind, None)
        if method is None:
            raise self.unsupported(node, f"{node.kind} structure")
        method(node, before, after)

    def isolated(self, node: Node) -> str:
        """Cells for a part that starts on its own baseline."""
        inner = Nemeth()
        inner.out.append("")
        inner.node(node)
        ending = "⠐" if inner.written else ""
        return "".join(inner.out).strip(SPACE) + ending

    # -- leaves ----------------------------------------------------------------
    def on_num(self, node, before, after) -> None:
        text = "".join(self.out)
        start = (
            not text
            and not self.level
            or text.endswith(SPACE)
            and not (self.enclosed and text.endswith("⠠⠀"))
        )
        if text.endswith("⠤") and (len(text) == 1 or text[-2] == SPACE):
            start = True
        cells = "".join(DIGITS[c] for c in node.value)
        self.put((NUMBER if self.fresh or start and self.out != [""] else "") + cells)
        self.fresh = False

    def letter(self, value: str) -> str:
        return (CAPITAL if value.isupper() else "") + LETTERS[value.lower()]

    def on_id(self, node, before, after) -> None:
        self.put(self.letter(node.value))

    def on_text(self, node, before, after) -> None:
        cells = ""
        for char in node.value:
            if char == " ":
                cells += SPACE
            elif char.isascii() and char.isalpha():
                cells += self.letter(char)
            else:
                raise self.unsupported(node, f"text character {char!r}")
        self.put((SPACE if before is not None else "") + cells + SPACE)

    def on_blank(self, node, before, after) -> None:
        self.put(SPACE)

    def on_sym(self, node, before, after) -> None:
        if node.value in GREEK:
            self.put(self.greek(node.value))
            return
        if node.value in ("|", "||"):
            self.put(FENCES[node.value])
            return
        if node.value == ",":  # punctuation does not need a level indicator before it
            self.out.extend("⠠⠀")
            self.written = self.level
            return
        cells = SYMBOLS[node.value][2]
        if not cells:
            raise self.unsupported(node, node.value)
        if node.value in (r"\ldots", r"\cdots") and symbol_class(before) in ("bin", "edge"):
            cells = cells.lstrip(SPACE)
        self.put(cells)

    def greek(self, value: str) -> str:
        _, name, variant = GREEK[value]
        if variant == "variant" and name != "epsilon":
            return "⠨⠈" + GREEK_CELLS[name]
        return "⠨" + (CAPITAL if variant == "capital" else "") + GREEK_CELLS[name]

    def word(self, text: str) -> str:
        return "".join(SPACE if c == " " else self.letter(c) for c in text)

    def on_fn(self, node, before, after) -> None:
        name = node.value[1:]
        self.put(self.word(name))
        if after is not None:
            self.put(SPACE)

    def on_op(self, node, before, after) -> None:
        if not node.value.replace(" ", "").isascii():
            raise self.unsupported(node, "operator name")
        self.put(self.word(node.value))

    def big(self, node: Node) -> str:
        cells = INTEGRALS.get(node.value) or BIG.get(node.value)
        if cells:
            return cells
        if LIMITS[node.value].replace(" ", "").isascii():
            return self.word(LIMITS[node.value])
        raise self.unsupported(node, node.value)

    def on_big(self, node, before, after) -> None:
        self.put(self.big(node))
        if LIMITS[node.value].isascii() and after is not None:
            self.put(SPACE)

    # -- structure -------------------------------------------------------------
    def on_seq(self, node, before, after) -> None:
        kids = node.kids
        for index, kid in enumerate(kids):
            previous = kids[index - 1] if index else before
            following = kids[index + 1] if index + 1 < len(kids) else after
            self.node(kid, previous, following)

    def on_group(self, node, before, after) -> None:
        self.node(node.kids[0], before, after)

    def on_frac(self, node, before, after) -> None:
        prefix = CAPITAL * (fraction_depth(node) - 1)
        whole = before is not None and before.kind == "num"
        mixed = "⠸" if whole and all(kid.kind == "num" for kid in node.kids) else ""
        self.put(mixed + prefix + "⠹")
        self.inside(node.kids[0])
        self.put(prefix + "⠌")
        self.inside(node.kids[1])
        self.put(mixed + prefix + NUMBER)

    def inside(self, node: Node) -> None:
        self.node(node)

    def on_binom(self, node, before, after) -> None:
        self.put("⠷")
        self.fresh = node.kids[0].kind == "num"
        self.inside(node.kids[0])
        self.put("⠩")
        self.fresh = node.kids[1].kind == "num"
        self.inside(node.kids[1])
        self.put("⠾")

    def on_root(self, node, before, after) -> None:
        depth = getattr(self, "roots", 0)
        prefix = "⠨" * depth
        if len(node.kids) == 2:
            self.put(prefix + "⠣")
            self.inside(node.kids[1])
        self.put(prefix + "⠜")
        self.roots = depth + 1
        self.inside(node.kids[0])
        self.roots = depth
        self.put(prefix + "⠻")

    def on_fence(self, node, before, after) -> None:
        opening, closing = node.value.split(" ")
        left = SIDES[opening][0] if opening in SIDES else FENCES[opening]
        right = SIDES[closing][1] if closing in SIDES else FENCES[closing]
        self.put(left)
        self.enclosed += 1
        self.inside(node.kids[0])
        self.enclosed -= 1
        self.put(right)

    def on_font(self, node, before, after) -> None:
        body = node.kids[0]
        mark = FONTS[node.value]
        if not mark:
            self.node(body, before, after)
        elif body.kind == "id":
            self.put(mark + "⠰" + self.letter(body.value))
        elif body.kind == "num":
            self.put(mark + NUMBER + "".join(DIGITS[c] for c in body.value))
        elif body.kind == "sym" and body.value in GREEK:
            self.put(mark + self.greek(body.value))
        else:
            raise self.unsupported(node, f"{node.value} on a longer expression")

    def modified(self, base: Node, cells: str, *, below: bool = False) -> None:
        self.put("⠐")
        self.fresh = base.kind == "num"
        self.inside(base)
        self.put(("⠩" if below else "⠣") + cells + "⠻")

    def on_accent(self, node, before, after) -> None:
        body, label = node.kids[0], node.value
        while body.kind == "group":
            body = body.kids[0]
        letter = body.kids[0] if body.kind == "font" else body
        if label in ("bar", "overline", "underline"):
            below = label == "underline"
            if letter.kind == "id" or letter.value in GREEK:
                self.node(body, before)
                self.put("⠩⠱" if below else "⠱")
            else:
                self.modified(body, "⠤⠤⠤⠤", below=below)
            return
        if label not in ACCENTS:
            raise self.unsupported(node, f"{label} accent")
        self.modified(body, ACCENTS[label])

    def on_over(self, node, before, after) -> None:
        self.labelled(node, below=False)

    def on_under(self, node, before, after) -> None:
        self.labelled(node, below=True)

    def labelled(self, node: Node, *, below: bool) -> None:
        base, label = node.kids
        relation = symbol_class(base) == "rel"
        if relation:
            self.put(SPACE)
        number = NUMBER if base.kind == "num" else ""
        self.put("⠐" + number + self.isolated(base))
        self.put(("⠩" if below else "⠣") + self.isolated(label) + "⠻")
        if relation:
            self.put(SPACE)

    def on_script(self, node, before, after) -> None:
        base = node.kids[0]
        scripts = split_scripts(node)
        low, high = scripts.get("_"), scripts.get("^")
        marks = node.value.split()
        if base.kind == "big" and base.value not in INTEGRALS:
            self.put("⠐" + self.big(base))
            for part, mark in ((low, "⠩"), (high, "⠣")):
                if part is not None:
                    self.put(mark + self.limit(part))
            self.put("⠻")
            if LIMITS[base.value].isascii() and after is not None:
                self.put(SPACE)
            return
        if base.kind in ("fn", "op"):
            self.put(self.word(base.value[1:] if base.kind == "fn" else base.value))
        else:
            self.node(base, before)
        for mark in marks:
            if mark[0] == "'":
                self.put("⠄" * int(mark[1:]))
        outer = self.level
        if low is not None:
            numeric = low.kind == "num" and base.kind in ("id", "fn", "sym", "accent")
            if numeric and "." not in low.value:
                self.put("".join(DIGITS[c] for c in low.value))
            else:
                self.level = outer + "⠰"
                self.node(low)
        if high is not None:
            self.level = outer + "⠘"
            self.node(high)
        self.level = outer
        for mark in marks:
            if mark[0] == "!":
                self.put("⠯" * int(mark[1:]))
        if base.kind == "fn" and after is not None:
            self.put(SPACE)

    def limit(self, node: Node) -> str:
        return self.isolated(node)

    def on_matrix(self, node, before, after) -> None:
        if node.value not in MATRIX:
            raise self.unsupported(node, f"{node.value} environment")
        left, right = MATRIX[node.value]
        rows = [node.kids[i : i + node.cols] for i in range(0, len(node.kids), node.cols)]
        for index, row in enumerate(rows):
            if index:
                self.put(SPACE)
            self.put(left)
            for column, cell in enumerate(row):
                if column:
                    self.put(SPACE)
                inner = Nemeth()
                inner.node(cell)
                self.put("".join(inner.out).strip(SPACE))
            self.put(right)

    def on_lines(self, node, before, after) -> None:
        if not self.whole:
            raise self.unsupported(node, "a stack of lines inside an equation")
        for index, line in enumerate(node.kids):
            inner = Nemeth()
            inner.node(line)
            self.out.append(("\n" if index else "") + "".join(inner.out).strip(SPACE))


def fraction_depth(node: Node) -> int:
    """How many fractions are nested at the same script level (1 for a simple one)."""

    def deepest(item: Node) -> int:
        if item.kind == "frac":
            return 1 + max(deepest(kid) for kid in item.kids)
        kids = item.kids[:1] if item.kind == "script" else item.kids
        return max((deepest(kid) for kid in kids), default=0)

    return deepest(node)


def write(tree: Node) -> str:
    writer = Nemeth()
    writer.whole = tree.kind == "lines"
    writer.node(tree)
    return "".join(writer.out).strip(SPACE)


__all__ = ["Nemeth", "write"]
