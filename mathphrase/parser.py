"""Bounded recursive-descent parser for the LaTeX math people actually write.

It never runs TeX, reads files or evaluates anything. Input that is not
understood raises :class:`MathError` pointing at the exact character, or, with
``strict=False``, becomes an ``unknown`` node that is read by its name.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from .errors import MathError
from .nodes import Node
from .tables import (
    ACCENTS,
    ALIASES,
    CASES,
    CLOSERS,
    FENCE_ALIASES,
    FENCES,
    FONTS,
    FUNCTIONS,
    GREEK,
    IGNORED_ARGUMENT,
    INFIX,
    LIMITS,
    LINES,
    MATRICES,
    NEGATED,
    OPENERS,
    SPACING,
    SWITCHES,
    SYMBOLS,
    TEXT,
    TRANSPARENT,
    XARROWS,
)

MAX_LENGTH = 8192
MAX_DEPTH = 48
MAX_TOKENS = 20000

TOKEN = re.compile(
    r"\\\\(?:\s*\[-?[0-9.]+\s*[a-z]{2}\])?|\\[a-zA-Z]+|\\[^\n\r]|\\\n"
    r"|[0-9]+(?:(?:\{,\}[0-9]{3})+)?(?:\.[0-9]+)?|\.[0-9]+|\S"
)
LETTER = re.compile(r"[a-zA-Z]")
WRAPPERS = (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]"))
BAR_ENDS = (")", "]", "}", r"\}", r"\right", r"\end", "&", r"\\", "^", "_")
POSTFIX = ("^", "_", "!", "'")
Macros = Mapping[str, "str | tuple[int, str]"]


@dataclass(frozen=True)
class Token:
    value: str
    position: int
    end: int
    raw: str = ""  # literal argument of \text, \begin, \label and similar


class Lexer:
    def __init__(self, expression: str, macros: Macros | None):
        self.expression = expression
        self.macros = {
            "\\" + k.lstrip("\\"): (v if isinstance(v, tuple) else (count_args(v), v))
            for k, v in (macros or {}).items()
        }

    def error(self, message: str, position: int, hint: str = "") -> MathError:
        return MathError(message, position, self.expression, hint)

    def braced(self, source: str, position: int, limit: int, what: str) -> tuple[int, int]:
        """Return the bounds of a balanced ``{...}`` that starts at ``position``."""
        while position < limit and source[position].isspace():
            position += 1
        if position >= limit or source[position] != "{":
            raise self.error(f"expected braced {what}", position)
        depth = 0
        for index in range(position, limit):
            if source[index] in "{}" and source[index - 1] != "\\":
                depth += 1 if source[index] == "{" else -1
                if depth == 0:
                    return position + 1, index
        raise self.error(f"unclosed {what}", limit)

    def text(self, raw: str, start: int, name: str) -> list[Token]:
        """Split text such as ``if $x>0$`` into literal and math tokens."""
        result: list[Token] = []
        parts = raw.split("$")
        if len(parts) % 2 == 0:
            raise self.error("unmatched $ in text label", start)
        for index, part in enumerate(parts):
            if index % 2:
                result.extend(self.scan(self.expression, start, start + len(part), 1))
            else:
                clean = re.sub(r"\\([ _%&#$])", r"\1", part).replace("~", " ")
                for offset, char in enumerate(clean):
                    if char in "{}\\" or (not char.isprintable() and char not in " \t\n\r"):
                        raise self.error(
                            "text labels cannot contain TeX commands, braces or control characters",
                            min(start + offset, len(self.expression)),
                        )
                clean = " ".join(clean.split())
                if clean:
                    result.append(Token(name, start, start + len(part), clean))
            start += len(part) + 1
        if not result:
            raise self.error("empty text label", start - 1)
        return result

    def scan(self, source: str, start: int, end: int, depth: int = 0) -> list[Token]:
        result: list[Token] = []
        position = start
        while match := TOKEN.search(source, position, end):
            value, at, position = match.group(), match.start(), match.end()
            if value[0] == "." and result and result[-1].value in (r"\left", r"\right"):
                value, position = ".", at + 1  # \left.5 is a delimiter, not a decimal
            if value.startswith("\\\\") or value == r"\cr":
                value = "\\\\"
            if value in SPACING:
                continue
            if value == "%" and depth == 0:
                raise self.error("a bare % starts a TeX comment", at, r"write \% for percent")
            value = FENCE_ALIASES.get(value, value)
            if value in TEXT or value in (r"\begin", r"\end", r"\operatorname", r"\tag"):
                if source.startswith("*", position, end):
                    position += 1
                what = "environment name" if value in (r"\begin", r"\end") else "text label"
                left, right = self.braced(source, position, end, what)
                raw = source[left:right]
                if what == "environment name":
                    if not re.fullmatch(r"[a-zA-Z]+\*?", raw):
                        raise self.error("expected environment name", left)
                    result.append(Token(value, at, right + 1, raw.rstrip("*")))
                    position = right + 1
                    if value == r"\begin" and raw.rstrip("*") in ("array", "alignat", "alignedat"):
                        _, right = self.braced(source, position, end, "column specification")
                        position = right + 1
                    continue
                if value == r"\operatorname":
                    label = " ".join(re.sub(r"\\[,;:! ]|~", " ", raw).split())
                    label = re.sub(r"\\math(?:rm|bf|sf|it)|[{}]", "", label).strip()
                    if not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+)*", label):
                        raise self.error(
                            "operator names must contain only letters and spaces", left
                        )
                    known = "\\" + label.replace(" ", "")
                    value = known if known in (r"\argmax", r"\argmin") else value
                    result.append(Token(value, at, right + 1, label))
                elif value == r"\tag":
                    result.append(Token(value, at, right + 1, raw))
                else:
                    result.extend(self.text(raw, left, r"\text"))
                position = right + 1
                continue
            if value in IGNORED_ARGUMENT:
                if source.startswith("*", position, end):
                    position += 1
                position = self.braced(source, position, end, "argument")[1] + 1
                continue
            if value == r"\textcolor":
                position = self.braced(source, position, end, "color")[1] + 1
                continue
            result.append(Token(value, at, position))
            if len(result) > MAX_TOKENS:
                raise self.error("expression is too complex", at)
        return result

    def expand(self, tokens: list[Token]) -> list[Token]:
        """Replace user macros, keeping every token's position at the call site."""
        if not self.macros:
            return tokens
        budget = MAX_TOKENS
        stack = [(token, 0) for token in reversed(tokens)]
        result: list[Token] = []
        while stack:
            token, depth = stack.pop()
            if token.value not in self.macros:
                result.append(token)
                continue
            if depth > 32:
                raise self.error("macro expands without end", token.position)
            count, body = self.macros[token.value]
            arguments: list[list[Token]] = []
            for _ in range(count):
                arguments.append(self.macro_argument(stack, token))
            for piece in reversed(self.macro_body(body, token)):
                if re.fullmatch(r"#[1-9]", piece.value):
                    index = int(piece.value[1]) - 1
                    if index >= count:
                        raise self.error("macro uses a missing argument", token.position)
                    stack.extend((t, depth) for t in reversed(arguments[index]))
                    budget -= len(arguments[index])
                else:
                    stack.append((piece, depth + 1))
                budget -= 1
            if budget < 0:
                raise self.error("macro expansion is too large", token.position)
        return result

    def macro_argument(self, stack: list, call: Token) -> list[Token]:
        if not stack:
            raise self.error("macro is missing an argument", call.position)
        first = stack.pop()[0]
        if first.value != "{":
            return [first]
        inner = [first]
        depth = 1
        while depth:
            if not stack:
                raise self.error("macro argument is not closed", call.position)
            token = stack.pop()[0]
            depth += (token.value == "{") - (token.value == "}")
            inner.append(token)
        return inner[1:-1] if len(inner) != 2 else inner

    def macro_body(self, body: str, call: Token) -> list[Token]:
        inner = Lexer(body, None)
        try:
            pieces = inner.scan(body, 0, len(body), 1)
        except MathError as error:
            raise self.error(f"macro {call.value}: {error.message}", call.position) from None
        merged: list[Token] = []
        for piece in pieces:
            if merged and merged[-1].value == "#" and piece.value.isdigit():
                merged[-1] = Token("#" + piece.value[0], call.position, call.end)
                if piece.value[1:]:
                    merged.append(Token(piece.value[1:], call.position, call.end))
                continue
            merged.append(Token(piece.value, call.position, call.end, piece.raw))
        return merged


def count_args(body: str) -> int:
    return max((int(n) for n in re.findall(r"#([1-9])", body)), default=0)


class Parser:
    def __init__(self, expression: str, tokens: list[Token], end: int, strict: bool):
        self.expression = expression
        self.tokens = tokens
        self.end = end
        self.strict = strict
        self.index = 0

    # -- token helpers ---------------------------------------------------------
    def peek(self, ahead: int = 0) -> str | None:
        index = self.index + ahead
        return self.tokens[index].value if index < len(self.tokens) else None

    def fail(self, message: str, position: int | None = None, hint: str = "") -> MathError:
        if position is None:
            here = self.index < len(self.tokens)
            position = self.tokens[self.index].position if here else self.end
        return MathError(message, position, self.expression, hint)

    def take(self) -> Token:
        if self.index >= len(self.tokens):
            raise self.fail("unexpected end of expression")
        self.index += 1
        return self.tokens[self.index - 1]

    def expect(self, value: str) -> Token:
        if self.peek() != value:
            raise self.fail(f"expected {value!r}")
        return self.take()

    def guard(self, depth: int) -> None:
        if depth > MAX_DEPTH:
            raise self.fail("expression nested too deeply")

    def here(self) -> int:
        """Source offset just after the last consumed token."""
        return self.tokens[self.index - 1].end if self.index else 0

    # -- grammar ---------------------------------------------------------------
    def top(self) -> Node:
        first = self.sequence({None, r"\\"}, 0, blank=True)
        if self.peek() is None:
            if first.kind == "blank":
                raise self.fail("empty expression or group")
            return first
        lines = [first]
        while self.peek() == r"\\":
            self.take()
            lines.append(self.sequence({None, r"\\"}, 0, blank=True))
        return self.lines(lines, first.start)

    def lines(self, lines: list[Node], start: int) -> Node:
        lines = [line for line in lines if line.kind != "blank"]
        if not lines:
            raise self.fail("empty expression or group", start)
        if len(lines) == 1:
            return lines[0]
        return Node("lines", "", lines, start, self.here())

    def sequence(self, stops: set[str | None], depth: int, *, blank: bool = False) -> Node:
        self.guard(depth)
        items: list[Node] = []
        start = self.tokens[self.index].position if self.index < len(self.tokens) else self.end
        while True:
            token = self.peek()
            if token in stops and not (token in ("|", r"\|") and self.nested_bar(items)):
                break
            if token is None:
                raise self.fail("unclosed group or environment")
            if token in INFIX and items:
                self.take()
                top = pack(items)
                bottom = self.sequence(stops, depth + 1)
                return Node(INFIX[token], "", [top, bottom], start, self.here())
            if token in SWITCHES:
                self.take()
                body = self.sequence(stops, depth + 1)
                items.append(Node("font", SWITCHES[token], [body], start, self.here()))
                break
            if token == "{" and self.peek(1) == "}" and self.peek(2) not in POSTFIX:
                self.index += 2  # {} only adjusts spacing
                continue
            items.append(self.scripts(self.atom(depth), depth))
        if not items:
            if blank:
                return Node("blank", "", [], start, start)
            raise self.fail("empty expression or group")
        return pack(items)

    def nested_bar(self, items: list[Node]) -> bool:
        """Whether a bar inside ``|...`` opens another pair instead of closing it."""
        following = self.peek(1)
        if following is None or following in BAR_ENDS:
            return False
        named = ALIASES.get(following, following)
        if SYMBOLS.get(named, ["", ""])[1] in ("bin", "rel", "punct") and following != "-":
            return False
        return opens_bar(items)

    def scripts(self, base: Node, depth: int) -> Node:
        ops: list[str] = []
        kids = [base]
        seen: set[str] = set()
        while self.peek() in POSTFIX:
            op = self.take()
            if base.kind == "sym" and base.value in ("+", "-", "/", "=", "<", ">", ",", ";", ":"):
                kind = "postfix operator" if op.value in "!'" else "script"
                raise self.fail(f"{kind} requires a base", op.position)
            if op.value in "!'":
                count = 1
                while self.peek() == op.value:
                    self.take()
                    count += 1
                ops.append(f"{op.value}{count}")
                continue
            if op.value in seen:
                raise self.fail(
                    "duplicate script on one base; group nested scripts",
                    op.position,
                    "use braces, for example x^{2^3}",
                )
            seen.add(op.value)
            arg = self.argument(depth, script=True)
            count = primes(arg) if op.value == "^" else 0
            if count:
                ops.append(f"'{count}")
                seen.discard("^")
                continue
            ops.append(op.value)
            kids.append(arg)
        if not ops:
            return base
        return Node("script", " ".join(ops), kids, base.start, self.here())

    def argument(self, depth: int, *, script: bool = False) -> Node:
        token = self.peek()
        if token == "{":
            self.take()
            result = self.sequence({"}"}, depth + 1)
            self.expect("}")
            return result
        if token is None or token in ("}", "&", r"\\", r"\end", r"\right", ")", "]", "^", "_"):
            message = "use braces around a compound or missing script"
            raise self.fail(message if script else "expected braced argument")
        if token[0].isdigit() and len(token) > 1:
            if script:
                raise self.fail(
                    "use braces around a compound or missing script",
                    hint=f"did you mean {{{token}}}?",
                )
            # \frac12 means one half: TeX takes a single digit at a time.
            item = self.tokens[self.index]
            rest = Token(token[1:], item.position + 1, item.end)
            self.tokens[self.index : self.index + 1] = [
                Token(token[0], item.position, item.position + 1),
                rest,
            ]
        if script and token in ("'", "!", "(", "[", "|", r"\left", ",", "="):
            raise self.fail("use braces around a compound or missing script")
        self.guard(depth + 1)
        return self.atom(depth + 1)

    def fence(self, opening: Token, depth: int, *, sized: bool) -> Node:
        opened = OPENERS[opening.value]
        if sized:
            body = self.sequence({r"\right"}, depth + 1)
            self.expect(r"\right")
            closing = self.take()
            if closing.value not in CLOSERS:
                raise self.fail("unsupported sized delimiter", closing.position)
        elif opening.value in ("|", r"\|"):
            double = opening.value == "|" and self.peek() == "|"
            if double:
                self.take()
                opened = "||"
            body = self.sequence({opening.value}, depth + 1)
            closing = self.take()
            if double:
                self.expect("|")
            return Node("fence", f"{opened} {opened}", [body], opening.position, self.here())
        else:
            stops = {")", "]"} if opening.value in "([" else {FENCES[opening.value][0]}
            body = self.sequence(stops, depth + 1, blank=True)
            closing = self.take()
        pairs = {"(": ")", "[": "]", "{": "}", "<": ">"}
        natural = pairs.get(opened, opened)
        closed = pairs.get(CLOSERS[closing.value], CLOSERS[closing.value])
        interval = opened in ("(", "[") and closed in (")", "]") and is_interval(body)
        if closed != natural and not interval and "." not in (opened, closed):
            raise self.fail(
                f"expected a delimiter that matches {opening.value!r}", closing.position
            )
        return Node("fence", f"{opened} {closed}", [body], opening.position, self.here())

    def bar_closes(self, bar: str) -> bool:
        """Whether an unsized ``|`` at the cursor has a partner in the same group."""
        if self.peek() in ("_", "^"):  # a restriction such as f|_U
            return False
        depth = 0
        opens = {"(", "[", "{", r"\{", r"\left", r"\begin", r"\langle"}
        closes = {")", "]", "}", r"\}", r"\right", r"\end", r"\rangle"}
        for index in range(self.index, len(self.tokens)):
            value = self.tokens[index].value
            if depth == 0 and value == bar:
                return index > self.index or self.peek(1) not in (None, bar)
            if depth == 0 and value in ("&", r"\\", *closes):
                return False
            depth += (value in opens) - (value in closes)
        return False

    def environment(self, opening: Token, depth: int) -> Node:
        name = opening.raw
        if name in CASES:
            kind = "cases"
        elif name in MATRICES:
            kind = "matrix"
        elif name in LINES:
            kind = "lines"
        else:
            raise self.fail(f"unsupported environment {name!r}", opening.position)
        self.guard(depth + 1)
        rows: list[list[Node]] = [[]]
        while True:
            rows[-1].append(self.sequence({"&", r"\\", r"\end"}, depth + 1, blank=True))
            separator = self.take()
            if separator.value == "&":
                continue
            if separator.value == r"\end":
                break
            if self.peek() == r"\end":  # a conventional trailing row break
                separator = self.take()
                break
            rows.append([])
        if separator.raw != name:
            raise self.fail(f"expected end of {name!r}", separator.position)
        if kind == "lines":
            merged = []
            for row in rows:
                cells = [cell for cell in row if cell.kind != "blank"]
                items = [i for c in cells for i in (c.kids if c.kind == "seq" else [c])]
                if len(items) == 1:
                    merged.append(items[0])
                elif items:
                    merged.append(Node("seq", "", items, items[0].start, items[-1].end))
            return self.lines(merged, opening.position)
        width = len(rows[0])
        if kind == "cases":
            if any(len(row) > 2 for row in rows) or width != 2 and len(rows) == 1:
                raise self.fail(
                    "cases requires a value and condition in each row", opening.position
                )
            for row in rows:
                if len(row) == 1:
                    row.append(Node("blank"))
            width = 2
        if all(cell.kind == "blank" for row in rows for cell in row):
            raise self.fail("empty matrix", opening.position)
        if name in ("array", "smallmatrix") or not self.strict:
            width = max(map(len, rows))
            for row in rows:
                row.extend(Node("blank") for _ in range(width - len(row)))
        if any(len(row) != width for row in rows):
            raise self.fail("matrix rows must have equal numbers of columns", opening.position)
        cells = [cell for row in rows for cell in row]
        return Node(kind, name, cells, opening.position, self.here(), width)

    def atom(self, depth: int) -> Node:
        self.guard(depth)
        item = self.take()
        token, at = item.value, item.position
        token = ALIASES.get(token, token)

        def node(kind: str, value: str = "", *kids: Node) -> Node:
            return Node(kind, value, list(kids), at, self.here())

        if token in FENCES:
            return self.fence(item, depth, sized=False)
        if token in ("|", r"\|"):
            if self.bar_closes(token):
                return self.fence(item, depth, sized=False)
            return node("sym", "|" if token == "|" else "||")
        if token == r"\left":
            delimiter = self.take()
            if delimiter.value not in OPENERS:
                raise self.fail("unsupported sized delimiter", delimiter.position)
            return self.fence(delimiter, depth, sized=True)
        if token == "{":
            if self.peek() == "}":  # an empty base, as in {}^{14}C
                self.take()
                return node("blank")
            inner = self.sequence({"}"}, depth + 1)
            self.expect("}")
            return node("group", "", inner)
        if token in (r"\frac", r"\dfrac", r"\tfrac", r"\cfrac", r"\nicefrac", r"\sfrac"):
            top = self.argument(depth)
            return node("frac", "", top, self.argument(depth))
        if token in (r"\binom", r"\dbinom", r"\tbinom"):
            top = self.argument(depth)
            return node("binom", "", top, self.argument(depth))
        if token == r"\sqrt":
            index = None
            if self.peek() == "[":
                self.take()
                index = self.sequence({"]"}, depth + 1)
                self.expect("]")
            radicand = self.argument(depth)
            return node("root", "", radicand, *([index] if index else []))
        if token == "'" and self.index > 1 and self.tokens[self.index - 2].value in ("{", "'"):
            return node("sym", r"\prime")  # x^{'} is x'
        if token == r"\text":
            return node("text", item.raw)
        if token == r"\tag":
            return node("tag", item.raw)
        if token == r"\operatorname":
            return node("op", item.raw)
        if token == r"\begin":
            return self.environment(item, depth)
        if token in FONTS:
            return node("font", FONTS[token], self.argument(depth))
        if token in ACCENTS:
            return node("accent", ACCENTS[token], self.argument(depth))
        if token in TRANSPARENT:
            return grouped(self.argument(depth))
        if token in (r"\overset", r"\stackrel", r"\underset"):
            label = self.argument(depth)
            base = self.argument(depth)
            return node("under" if token == r"\underset" else "over", "", base, label)
        if token in (r"\underbrace", r"\overbrace"):
            base = self.argument(depth)
            if self.peek() == ("_" if token == r"\underbrace" else "^"):
                self.take()
                label = self.argument(depth, script=True)
                return node("under" if token == r"\underbrace" else "over", "", base, label)
            return grouped(base)
        if token in XARROWS:
            below = None
            if self.peek() == "[":
                self.take()
                below = self.sequence({"]"}, depth + 1)
                self.expect("]")
            above = self.argument(depth)
            arrow = node("over", "", node("sym", XARROWS[token]), above)
            return node("under", "", arrow, below) if below else arrow
        if token in (r"\boxed", r"\fbox"):
            return node("box", "", self.argument(depth))
        if token in (r"\cancel", r"\bcancel", r"\xcancel", r"\sout"):
            return node("cancel", "", self.argument(depth))
        if token == r"\substack":
            self.expect("{")
            rows = [self.sequence({"}", r"\\"}, depth + 1, blank=True)]
            while self.peek() == r"\\":
                self.take()
                rows.append(self.sequence({"}", r"\\"}, depth + 1, blank=True))
            self.expect("}")
            return self.lines(rows, at)
        if token in (r"\pmod", r"\pod"):
            inner = self.argument(depth)
            modulus = [node("sym", r"\bmod")] if token == r"\pmod" else []
            items = modulus + (inner.kids if inner.kind == "seq" else [inner])
            body = items[0] if len(items) == 1 else node("seq", "", *items)
            return node("fence", "( )", body)
        if token == r"\not":
            target = self.atom(depth + 1)
            if target.kind == "sym" and target.value in NEGATED:
                return node("sym", NEGATED[target.value])
            return node("not", "", target)
        if token in LIMITS:
            return node("big", token)
        if token in FUNCTIONS:
            return node("fn", token)
        if token in SYMBOLS or token in GREEK:
            return node("sym", token)
        if LETTER.fullmatch(token):
            return node("id", token)
        if token[0].isdigit() or (token[0] == "." and len(token) > 1):
            return node("num", token.replace("{,}", ","))
        if not self.strict:
            if token.startswith("\\") and token[1:].isalpha() and token not in (r"\right", r"\end"):
                return node("unknown", token[1:])
            if token not in ("}", ")", "]", "&", "^", "_") and not token.startswith("\\"):
                return node("unknown", token)
        hint = ""
        if token.startswith("\\") and token[1:].isalpha():
            hint = suggestion(token)
        raise self.fail(f"unsupported or misplaced token {item.value!r}", at, hint)


def suggestion(token: str) -> str:
    from difflib import get_close_matches

    known = [*SYMBOLS, *GREEK, *FUNCTIONS, *LIMITS, *FONTS, *ACCENTS, r"\frac", r"\sqrt", r"\text"]
    close = get_close_matches(token, known, 1, 0.75)
    return f"did you mean {close[0]}?" if close else ""


def pack(items: list[Node]) -> Node:
    if len(items) == 1:
        return items[0]
    return Node("seq", "", items, items[0].start, items[-1].end)


def grouped(node: Node) -> Node:
    return Node("group", "", [node], node.start, node.end) if node.kind == "seq" else node


def opens_bar(items: list[Node]) -> bool:
    """A bar after an operator (or at the start) opens; after a term it closes."""
    if not items:
        return True
    last = items[-1]
    return last.kind == "sym" and SYMBOLS.get(last.value, ["", ""])[1] in ("bin", "rel", "punct")


def is_interval(body: Node) -> bool:
    marks = (",", ";", r"\ldots", r"\cdots")
    return body.kind == "seq" and any(k.kind == "sym" and k.value in marks for k in body.kids)


def primes(node: Node) -> int:
    """Count primes in ``^{\\prime\\prime}`` or ``^{''}``; 0 when it is anything else."""
    count = 0
    for item in node.kids if node.kind == "seq" else [node]:
        if item.kind == "script" and re.fullmatch(r"'\d+", item.value):
            count += int(item.value[1:])
            item = item.kids[0]
        if item.kind != "sym" or item.value != r"\prime":
            return 0
        count += 1
    return count


def bounds(expression: str) -> tuple[int, int]:
    """Validate size and strip whitespace and one pair of math delimiters."""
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
            return start + len(left), end - len(right)
    return start, end


def parse(expression: str, *, macros: Macros | None = None, strict: bool = True) -> Node:
    """Parse LaTeX into a :class:`Node` tree."""
    start, end = bounds(expression)
    lexer = Lexer(expression, macros)
    tokens = lexer.expand(lexer.scan(expression, start, end))
    return Parser(expression, tokens, end, strict).top()
