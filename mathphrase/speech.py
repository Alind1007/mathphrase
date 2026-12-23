"""Turn an equation tree into words.

Two styles share one tree:

* ``natural`` is short and sounds like a teacher reading aloud. Anything whose
  scope could be misheard gets a pause or an explicit end marker.
* ``structured`` (English) marks every boundary, so the original equation can be
  rebuilt from the words alone. See :func:`mathphrase.to_latex`.

``PAUSE`` is a private marker that becomes a comma in text and a break in SSML.
"""

from __future__ import annotations

import re
from typing import Any

from .nodes import Node
from .tables import GREEK, MATRICES, SYMBOLS, language

PAUSE = "\ue000"
STYLES = ("natural", "structured")
APPLIED = {"f", "g", "h", "F", "G", "H", "P", r"\Gamma"}
MARKS = {r"\times": r"\star", r"\star": r"\star", r"\dagger": r"\dagger", "+": "+", "-": "-",
         r"\perp": r"\perp", r"\parallel": r"\parallel", r"\ddagger": r"\ddagger"}  # fmt: skip
INVERTIBLE = {
    rf"\{name}" for name in "sin cos tan cot sec csc sinh cosh tanh coth".split()
}  # sin^{-1} is the inverse; other functions keep the written power
TEMPLATE = re.compile(r"\{(\d)\}")


def fill(template: str, *values: object) -> str:
    """Fill ``{0}`` style slots; commas written in the template are pauses."""
    text = template.replace(",", PAUSE)
    return TEMPLATE.sub(lambda m: str(values[int(m.group(1))]), text)


def symbol_class(node: Node | None) -> str:
    if node is None:
        return "edge"
    if node.kind == "sym":
        return SYMBOLS[node.value][1] if node.value in SYMBOLS else "ord"
    if node.kind == "script" and node.kids[0].kind == "sym":
        kind = symbol_class(node.kids[0])
        return kind if kind in ("bin", "rel") else "ord"
    if node.kind in ("over", "under"):
        return "rel" if symbol_class(node.kids[0]) == "rel" else "ord"
    return "ord"


def juxtaposed(node: Node | None) -> bool:
    """Whether a neighbour is multiplied in just by standing next to a term."""
    return symbol_class(node) == "ord"


def is_minus(node: Node) -> bool:
    return node.kind == "sym" and node.value == "-"


def simple(node: Node) -> bool:
    """A single letter, number or symbol, or a negative one."""
    if node.kind == "seq":
        return len(node.kids) == 2 and is_minus(node.kids[0]) and atomic(node.kids[1])
    return atomic(node)


def atomic(node: Node) -> bool:
    if node.kind in ("num", "id"):
        return True
    if node.kind == "sym":
        return symbol_class(node) == "ord"
    return node.kind in ("font", "accent") and node.kids[0].kind in ("num", "id")


def numbered(forms: list[str], count: int) -> str:
    return forms[count - 1] if count <= 3 else fill(forms[3], count)


class Speaker:
    """Natural reading in any language table."""

    def __init__(self, lang: str = "en", *, capitals: bool = False, explicit: bool = False):
        self.table: dict[str, Any] = language(lang)
        self.t: dict[str, Any] = self.table["natural"]
        self.capitals = capitals
        self.explicit = explicit

    # -- small helpers ---------------------------------------------------------
    def word(self, command: str) -> str:
        return self.table["short"].get(command) or self.table["words"][command]

    def say(self, node: Node) -> str:
        """Read one node on its own."""
        return self.item(node, None, None, "")

    def short(self, node: Node) -> bool:
        return not self.explicit and simple(node)

    def scoped(self, key: str, node: Node, after: Node | None) -> str:
        """Use the short form only where the end of the scope cannot be misheard."""
        placeholder = node.kind == "sym" and node.value == r"\cdot" and not self.explicit
        if (self.short(node) or placeholder) and symbol_class(after) in ("edge", "rel", "punct"):
            return fill(self.t[key + ".simple"], self.say(node))
        return fill(self.t[key], self.say(node))

    # -- dispatch --------------------------------------------------------------
    def item(self, node: Node, before: Node | None, after: Node | None, context: str) -> str:
        method = getattr(self, "on_" + node.kind)
        return method(node, before, after, context)

    def on_seq(self, node: Node, before, after, context: str) -> str:
        items = node.kids
        words: list[str] = []
        index = 0
        while index < len(items):
            kid = items[index]
            previous = items[index - 1] if index else before
            following = items[index + 1] if index + 1 < len(items) else after
            applied = self.application(items, index, after)
            if applied:
                words.append(applied)
                index += 2
                continue
            words.append(self.item(kid, previous, following, context))
            index += 1
        return " ".join(words)

    def application(self, items: list[Node], index: int, after: Node | None) -> str:
        """Read ``f(x)`` and ``\\sin(x)`` as "f of x" when nothing is ambiguous."""
        if index + 1 >= len(items) or items[index + 1].kind != "fence":
            return ""
        argument = items[index + 1]
        beyond = items[index + 2] if index + 2 < len(items) else after
        head = items[index]
        core = head.kids[0] if head.kind == "script" else head
        named = core.kind in ("id", "sym") and core.value in APPLIED
        if argument.value != "( )" or not (core.kind in ("fn", "op") or named):
            return ""
        name = self.function(head) if core.kind in ("fn", "op") else self.say(head)
        if self.short(argument.kids[0]) and not juxtaposed(beyond):
            return fill(self.t["of"], name.rstrip(PAUSE + " "), self.say(argument.kids[0]))
        if core.kind == "fn":
            return fill(self.t["apply"], name) + " " + self.item(argument, head, beyond, "")
        return ""

    # -- leaves ----------------------------------------------------------------
    def on_num(self, node, before, after, context) -> str:
        return node.value

    def on_id(self, node, before, after, context) -> str:
        if self.capitals and node.value.isupper():
            return fill(self.table["capital"], node.value)
        return node.value

    def on_text(self, node, before, after, context) -> str:
        return node.value

    def on_unknown(self, node, before, after, context) -> str:
        return node.value

    def on_blank(self, node, before, after, context) -> str:
        return self.t["blank"]

    def on_tag(self, node, before, after, context) -> str:
        return PAUSE + " " + fill(self.t["tag"], node.value)

    def on_sym(self, node, before, after, context) -> str:
        value = node.value
        if value in GREEK:
            _, name, variant = GREEK[value]
            name = self.table["greek"][name]
            return fill(self.table[variant], name) if variant else name
        if value in ("|", r"\mid"):
            key = {"(": "given", "{": "suchthat"}.get(context)
            if value == r"\mid" and not key:
                key = "divides"
            return self.t[key or "bar"]
        if value == "||":
            return self.t["dbar"]
        if value == "-" and symbol_class(before) in ("edge", "bin", "rel", "punct"):
            return self.t["neg"]
        if value == r"\cdot" and before is None and after is None:
            return self.t["dot"]  # a placeholder, as in the norm written with a dot
        if value == "." and after is None and before is not None:
            return PAUSE
        if value in (r"\to", r"\rightarrow") and context == "lim":
            return self.t["approaches"]
        return self.word(value)

    def on_fn(self, node, before, after, context) -> str:
        name = self.word(node.value)
        return fill(self.t["apply"], name) if juxtaposed(after) else name

    def on_op(self, node, before, after, context) -> str:
        name = node.value
        return fill(self.t["apply"], name) if juxtaposed(after) else name

    def on_big(self, node, before, after, context) -> str:
        return self.limits(node, None, None, after)

    # -- structure -------------------------------------------------------------
    def on_group(self, node, before, after, context) -> str:
        return self.item(node.kids[0], before, after, context)

    def on_frac(self, node, before, after, context) -> str:
        top, bottom = node.kids
        if top.kind == bottom.kind == "num":
            known = self.table["halves"].get(f"{top.value}/{bottom.value}")
            if known and not self.explicit:
                return known + (" " + PAUSE if juxtaposed(after) else "")
        derivative = self.derivative(top, bottom)
        if derivative:
            return derivative + (" " + PAUSE if juxtaposed(after) else "")
        core = before.kids[0] if before and before.kind == "script" else before
        led = core is not None and core.kind == "big"  # "the limit ... of 1 over x"
        clear = (led or not juxtaposed(before)) and not juxtaposed(after)
        if self.short(top) and self.short(bottom) and clear:
            text = fill(self.t["frac.simple"], self.say(top), self.say(bottom))
            return text + (PAUSE if symbol_class(after) == "bin" else "")
        return fill(self.t["frac"], self.say(top), self.say(bottom))

    def derivative(self, top: Node, bottom: Node) -> str:
        """``dy/dx`` and ``d^2y/dx^2`` read as "d y by d x"."""

        def is_d(node: Node) -> bool:
            node = node.kids[0] if node.kind == "script" and node.value == "^" else node
            if node.kind == "font" and node.value == "roman":
                node = node.kids[0]
            return node.kind == "id" and node.value == "d" or node.value == r"\partial"

        def plain(node: Node) -> bool:
            return atomic(node.kids[0] if node.kind == "script" else node)

        if self.explicit or bottom.kind != "seq" or len(bottom.kids) != 2:
            return ""
        parts = top.kids if top.kind == "seq" else [top]
        if not is_d(parts[0]) or not is_d(bottom.kids[0]) or bottom.kids[0].kind == "script":
            return ""
        if len(parts) > 2 or not all(map(plain, parts[1:])) or not plain(bottom.kids[1]):
            return ""
        return fill(self.t["deriv"], self.say(top), self.say(bottom)).strip(PAUSE + " ")

    def on_binom(self, node, before, after, context) -> str:
        top, bottom = node.kids
        clear = not juxtaposed(before) and symbol_class(after) in ("edge", "rel", "punct")
        key = "binom.simple" if self.short(top) and self.short(bottom) and clear else "binom"
        return fill(self.t[key], self.say(top), self.say(bottom))

    def on_root(self, node, before, after, context) -> str:
        if len(node.kids) == 2:
            index = node.kids[1]
            if index.kind == "num" and index.value == "3":
                return self.scoped("cbrt", node.kids[0], after)
            return fill(self.t["nroot"], self.say(index), self.say(node.kids[0]))
        return self.scoped("sqrt", node.kids[0], after)

    def on_fence(self, node, before, after, context) -> str:
        opening, closing = node.value.split(" ")
        body = node.kids[0]
        if node.value == "| |":
            return self.scoped("abs", body, after)
        if node.value == "|| ||":
            return self.scoped("norm", body, after)
        if opening in ("floor", "ceil"):
            return fill(self.t[opening], self.say(body))
        inner = self.item(body, None, None, opening)
        if closing == "|" and opening == ".":
            return fill(self.t["evaluated"], inner)
        names = {**self.table["fences"], ".": "", "|": self.t["bar"], "||": self.t["dbar"]}
        return f"{names[opening]} {inner} {names[closing]}".strip()

    def on_font(self, node, before, after, context) -> str:
        body = node.kids[0]
        if node.value == "roman":
            items = body.kids if body.kind == "seq" else [body]
            if len(items) > 1 and all(i.kind == "id" for i in items):
                return "".join(i.value for i in items)
            return self.item(body, before, after, context)
        if node.value == "italic":
            return self.item(body, before, after, context)
        if node.value == "blackboard bold" and body.kind == "id" and context != "base":
            if body.value in self.table["sets"] and not self.explicit:
                return self.table["sets"][body.value]
        name = self.table["fonts"][node.value]
        key = "font" if self.short(body) else "font.long"
        return fill(self.t[key], name, self.say(body))

    def on_accent(self, node, before, after, context) -> str:
        body = node.kids[0]
        label = node.value
        if atomic(body) and not self.explicit:
            if label == "vector":
                return fill(self.t["vector"], self.say(body))
            if label == "overline":
                label = "bar"
            return fill(self.t["accent"], self.table["accents"][label], self.say(body))
        return fill(self.t["accent.long"], self.table["accents"][label], self.say(body))

    def on_over(self, node, before, after, context) -> str:
        return fill(self.t["above"], self.say(node.kids[0]), self.say(node.kids[1]))

    def on_under(self, node, before, after, context) -> str:
        return fill(self.t["below"], self.say(node.kids[0]), self.say(node.kids[1]))

    def on_not(self, node, before, after, context) -> str:
        return fill(self.t["not"], self.say(node.kids[0]))

    def on_box(self, node, before, after, context) -> str:
        return fill(self.t["boxed"], self.say(node.kids[0]))

    def on_cancel(self, node, before, after, context) -> str:
        return fill(self.t["cancel"], self.say(node.kids[0]))

    # -- scripts ---------------------------------------------------------------
    def on_script(self, node, before, after, context) -> str:
        base = node.kids[0]
        if base.kind in ("fn", "op"):
            name = self.function(node)
            return fill(self.t["apply"], name) if juxtaposed(after) else name
        scripts = split_scripts(node)
        plain = set(node.value.split()) <= {"^", "_"}
        if base.kind == "big" and plain:
            return self.limits(base, scripts.get("_"), scripts.get("^"), after)
        if base.kind == "fence" and base.value == ". |" and plain:
            body = self.say(base.kids[0])
            if symbol_class(before) not in ("edge", "rel"):
                body = " ".join((self.table["fences"]["["], body, self.table["fences"]["]"]))
            low, high = scripts.get("_"), scripts.get("^")
            if low and high:
                return fill(self.t["evalft"], body, self.say(low), self.say(high)) + PAUSE
            if low:
                return fill(self.t["evalat"], body, self.say(low)) + PAUSE
        first = self.item(base, before, node.kids[1] if len(node.kids) > 1 else None, "base")
        return self.attach(first, node, after)

    def attach(self, base: str, node: Node, after: Node | None) -> str:
        words = [base]
        kids = iter(node.kids[1:])
        ops = node.value.split()
        for position, op in enumerate(ops):
            last = position == len(ops) - 1
            if op[0] in "'!":
                words.append(numbered(self.t["prime" if op[0] == "'" else "fact"], int(op[1:])))
                continue
            arg = next(kids)
            tight = last and symbol_class(after) in ("edge", "rel", "punct")
            if op == "_":
                if self.short(arg):
                    words.append(fill(self.t["sub.simple"], self.say(arg)))
                    words.append("" if tight or not last else PAUSE)
                else:
                    words.append(fill(self.t["sub"], self.say(arg)))
                continue
            words.append(self.power(arg, tight))
        return " ".join(filter(None, words))

    def power(self, arg: Node, tight: bool) -> str:
        if arg.kind == "num" and arg.value in ("2", "3"):
            return self.t["pow" + arg.value]
        if arg.kind == "sym":
            if arg.value in (r"\circ", r"\degree"):
                return self.t["degrees"]
            if arg.value == r"\top":
                return self.t["transpose"]
            if arg.value in MARKS:
                return fill(self.t["mark"], self.word(MARKS[arg.value])) + ("" if tight else PAUSE)
        if self.short(arg):
            return fill(self.t["pow.simple"], self.say(arg)) + ("" if tight else PAUSE)
        return fill(self.t["pow"], self.say(arg))

    def function(self, node: Node) -> str:
        """Name a function with its scripts, without the word "of"."""
        base = node.kids[0] if node.kind == "script" else node
        name = base.value if base.kind == "op" else self.word(base.value)
        if node.kind != "script":
            return name
        scripts = split_scripts(node)
        power = scripts.get("^")
        if node.value == "^" and base.value in INVERTIBLE and is_minus_one(power):
            return fill(self.t["inverse"], name)
        if node.value == "_" and base.value == r"\log" and self.short(scripts["_"]):
            return fill(self.t["logbase"], name, self.say(scripts["_"]))
        return self.attach(name, node, node)

    def limits(self, node: Node, low: Node | None, high: Node | None, after: Node | None) -> str:
        name = self.word(node.value)
        if low and high:
            text = fill(self.t["from_to"], name, self.say(low), self.say(high))
        elif low and node.value.startswith(r"\lim"):
            text = fill(self.t["as"], name, self.item(low, None, None, "lim"))
        elif low:
            text = fill(self.t["over"], name, self.say(low))
        elif high:
            text = fill(self.t["upto"], name, self.say(high))
        else:
            text = fill(self.t["bigop"], name)
        followed = juxtaposed(after) or after is not None and is_minus(after) and bool(low or high)
        if followed:
            return f"{text} {fill(self.t['conn'])}"
        return text + (PAUSE if symbol_class(after) == "bin" and (low or high) else "")

    # -- layouts ---------------------------------------------------------------
    def on_matrix(self, node, before, after, context) -> str:
        cols = node.cols
        rows = [node.kids[i : i + cols] for i in range(0, len(node.kids), cols)]
        key = "det" if MATRICES[node.value].startswith("determinant") else "matrix"
        words = [fill(self.t[key], len(rows), cols), PAUSE]
        label = any(not simple(cell) and cell.kind != "blank" for cell in node.kids) and cols > 1
        for index, row in enumerate(rows, 1):
            cells = []
            for column, cell in enumerate(row, 1):
                text = self.say(cell)
                cells.append(fill(self.t["column"], column, text) if label else text)
            words.append(fill(self.t["row"], index, f"{PAUSE} ".join(cells)) + PAUSE)
        words.append(self.t["matrix.end"])
        return " ".join(words) + ("" if after is None else PAUSE)

    def on_cases(self, node, before, after, context) -> str:
        pairs = list(zip(node.kids[::2], node.kids[1::2], strict=True))
        words = [fill(self.t["cases"], len(pairs)), PAUSE]
        for index, (value, condition) in enumerate(pairs, 1):
            first = condition.kids[0] if condition.kind == "seq" else condition
            key = "case.text" if first.kind in ("text", "blank") else "case"
            said = "" if condition.kind == "blank" else self.say(condition)
            words.append(fill(self.t[key], index, self.say(value), said) + PAUSE)
        words.append(self.t["cases.end"])
        return " ".join(words)

    def on_lines(self, node, before, after, context) -> str:
        words = [fill(self.t["line"], i, self.say(kid)) for i, kid in enumerate(node.kids, 1)]
        return f"{PAUSE} ".join(words)


class StructuredSpeaker(Speaker):
    """English reading with an audible marker for every boundary."""

    def __init__(self) -> None:
        super().__init__("en")

    def word(self, command: str) -> str:
        return self.table["words"][command]

    def on_seq(self, node, before, after, context) -> str:
        return " ".join(self.say(kid) for kid in node.kids)

    def on_text(self, node, before, after, context) -> str:
        return f"start text {node.value} end text"

    def on_tag(self, node, before, after, context) -> str:
        return f"start tag {node.value} end tag"

    def on_blank(self, node, before, after, context) -> str:
        return "blank"

    def on_unknown(self, node, before, after, context) -> str:
        return f"unknown command {node.value} end command"

    def on_sym(self, node, before, after, context) -> str:
        if node.value in GREEK:
            _, name, variant = GREEK[node.value]
            return {"": name, "capital": "capital " + name.title()}.get(variant, f"variant {name}")
        if node.value in ("|", "||"):
            return "vertical bar" if node.value == "|" else "double vertical bar"
        return self.word(node.value)

    def on_fn(self, node, before, after, context) -> str:
        return self.word(node.value)

    on_big = on_fn

    def on_op(self, node, before, after, context) -> str:
        return f"operator {node.value} end operator"

    def on_group(self, node, before, after, context) -> str:
        return f"start group {self.say(node.kids[0])} end group"

    def on_frac(self, node, before, after, context) -> str:
        return f"start fraction {self.say(node.kids[0])} over {self.say(node.kids[1])} end fraction"

    def on_binom(self, node, before, after, context) -> str:
        top, bottom = map(self.say, node.kids)
        return f"start binomial {top} choose {bottom} end binomial"

    def on_root(self, node, before, after, context) -> str:
        label = "square root"
        if len(node.kids) == 2:
            order = self.say(node.kids[1])
            label = "cube root" if order == "3" else f"root of order {order}"
        return f"{label} of {self.say(node.kids[0])} end root"

    def on_fence(self, node, before, after, context) -> str:
        names = {"(": "parenthesis", "[": "bracket", "{": "brace", "<": "angle bracket",
                 "|": "vertical bar", "||": "double vertical bar", "floor": "floor",
                 "ceil": "ceiling", ".": "invisible delimiter"}  # fmt: skip
        names |= {")": names["("], "]": names["["], "}": names["{"], ">": names["<"]}
        opening, closing = (names[part] for part in node.value.split(" "))
        return f"open {opening} {self.say(node.kids[0])} close {closing}"

    def on_font(self, node, before, after, context) -> str:
        return f"{node.value} {self.say(node.kids[0])} end {node.value}"

    def on_accent(self, node, before, after, context) -> str:
        label, body = node.value, self.say(node.kids[0])
        if label not in ("vector", "overline", "underline") and node.kids[0].kind == "id":
            return f"{body} {label}"
        return f"{'' if label == 'vector' else 'start '}{label} {body} end {label}"

    def on_over(self, node, before, after, context) -> str:
        return f"start above {self.say(node.kids[0])} label {self.say(node.kids[1])} end above"

    def on_under(self, node, before, after, context) -> str:
        return f"start below {self.say(node.kids[0])} label {self.say(node.kids[1])} end below"

    def on_not(self, node, before, after, context) -> str:
        return f"start negation {self.say(node.kids[0])} end negation"

    def on_box(self, node, before, after, context) -> str:
        return f"start box {self.say(node.kids[0])} end box"

    def on_cancel(self, node, before, after, context) -> str:
        return f"start cancel {self.say(node.kids[0])} end cancel"

    def on_script(self, node, before, after, context) -> str:
        words = [self.say(node.kids[0])]
        kids = iter(node.kids[1:])
        big = node.kids[0].kind == "big"
        for op in node.value.split():
            if op[0] in "'!":
                words.append(numbered(self.t["prime" if op[0] == "'" else "fact"], int(op[1:])))
                continue
            arg = next(kids)
            said = self.say(arg)
            if big:
                name = "lower limit" if op == "_" else "upper limit"
                words.append(f"{name} {said} end {name}")
            elif op == "_":
                words.append(f"subscript {said} end subscript")
            elif arg.kind == "num" and said in ("2", "3"):
                words.append("squared" if said == "2" else "cubed")
            else:
                words.append(f"to the power of {said} end power")
        return " ".join(words)

    def on_matrix(self, node, before, after, context) -> str:
        label = MATRICES[node.value]
        cols, count = node.cols, len(node.kids) // node.cols
        words = [
            f"start {label} {count} {'row' if count == 1 else 'rows'} "
            f"{cols} {'column' if cols == 1 else 'columns'}"
        ]
        for index, cell in enumerate(node.kids):
            if index % cols == 0:
                words.append(f"row {index // cols + 1}")
            words.append(f"column {index % cols + 1} {self.say(cell)} end column")
            if index % cols == cols - 1:
                words.append("end row")
        return " ".join([*words, f"end {label}"])

    def on_cases(self, node, before, after, context) -> str:
        count = len(node.kids) // 2
        words = [f"start cases {count} {'case' if count == 1 else 'cases'}"]
        for index in range(count):
            value, condition = map(self.say, node.kids[2 * index : 2 * index + 2])
            words.append(
                f"case {index + 1} value {value} end value "
                f"condition {condition} end condition end case"
            )
        return " ".join([*words, "end cases"])

    def on_lines(self, node, before, after, context) -> str:
        words = [f"line {i} {self.say(kid)} end line" for i, kid in enumerate(node.kids, 1)]
        return " ".join([f"start {len(words)} lines", *words, "end lines"])


def split_scripts(node: Node) -> dict[str, Node]:
    kids = iter(node.kids[1:])
    return {op: next(kids) for op in node.value.split() if op in "^_"}


def is_minus_one(node: Node | None) -> bool:
    return (
        node is not None
        and node.kind == "seq"
        and len(node.kids) == 2
        and is_minus(node.kids[0])
        and node.kids[1].value == "1"
    )


def speaker(style: str, lang: str, capitals: bool = False) -> Speaker:
    if style not in STYLES:
        raise ValueError(f"unknown style {style!r}; choose from {', '.join(STYLES)}")
    if style == "structured" and language(lang)["name"] == "English":
        return StructuredSpeaker()
    return Speaker(lang, capitals=capitals, explicit=style == "structured")


def tidy(text: str) -> str:
    """Collapse repeated pauses and spaces, keeping one marker per pause."""
    text = re.sub(rf"\s*{PAUSE}(?:\s*{PAUSE})*", PAUSE + " ", text)
    text = re.sub(rf"([:.;,]){PAUSE}", r"\1", text)
    return re.sub(r"\s+", " ", text).strip(PAUSE + " ")


def to_text(marked: str) -> str:
    return tidy(marked).replace(PAUSE, ",")


__all__ = ["PAUSE", "STYLES", "Speaker", "StructuredSpeaker", "speaker", "tidy", "to_text"]
