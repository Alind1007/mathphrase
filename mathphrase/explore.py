"""Walk through an equation piece by piece, as a screen reader user would."""

from __future__ import annotations

from .nodes import Node
from .speech import PAUSE, Speaker, atomic, fill, is_minus, speaker, symbol_class, to_text


def parts(node: Node) -> list[tuple[str, tuple[int, ...], Node]]:
    """Name the direct parts of a node: ``(role, numbers for the role, part)``."""
    kids = node.kids
    if node.kind == "group":
        return parts(kids[0])
    if node.kind == "seq":
        return [("term", (i, len(kids)), kid) for i, kid in enumerate(kids, 1)]
    if node.kind == "frac":
        return [("num", (), kids[0]), ("den", (), kids[1])]
    if node.kind == "binom":
        return [("top", (), kids[0]), ("bottom", (), kids[1])]
    if node.kind == "root":
        return [("rad", (), kids[0]), *([("index", (), kids[1])] if len(kids) == 2 else [])]
    if node.kind == "script":
        limit = kids[0].kind == "big"
        names = {"_": "lower" if limit else "sub", "^": "upper" if limit else "sup"}
        ops = [op for op in node.value.split() if op in "^_"]
        return [("base", (), kids[0])] + [
            (names[op], (), kid) for op, kid in zip(ops, kids[1:], strict=True)
        ]
    if node.kind in ("fence", "font", "accent", "box", "cancel", "not"):
        inner = kids[0]
        return parts(inner) if inner.kind == "seq" else [("body", (), inner)]
    if node.kind in ("over", "under"):
        return [("base", (), kids[0]), ("over", (), kids[1])]
    if node.kind == "matrix":
        return [("cell", (i // node.cols + 1, i % node.cols + 1), k) for i, k in enumerate(kids)]
    if node.kind == "cases":
        return [("cond" if i % 2 else "value", (i // 2 + 1,), kid) for i, kid in enumerate(kids)]
    if node.kind == "lines":
        return [("line", (i,), kid) for i, kid in enumerate(kids, 1)]
    return []


class Explorer:
    """Move through an equation with ``into``, ``out``, ``next`` and ``previous``.

    Each move returns what to say. A move that is not possible returns ``None``
    and leaves the position unchanged.

    >>> from mathphrase import explore
    >>> walk = explore(r"\\\\frac{a+b}{2}")
    >>> walk.into(), walk.next(), walk.into()
    ('numerator: a plus b', 'denominator: 2', None)
    """

    def __init__(self, tree: Node, *, lang: str = "en", style: str = "natural"):
        self.tree = tree
        self.voice: Speaker = speaker(style, lang)
        self.roles = self.voice.table["roles"]
        self.trail: list[tuple[list, int]] = []

    @property
    def node(self) -> Node:
        """The part of the tree at the current position."""
        if not self.trail:
            return self.tree
        siblings, index = self.trail[-1]
        return siblings[index][2]

    @property
    def depth(self) -> int:
        return len(self.trail)

    def here(self) -> str:
        """Describe the current position."""
        said = to_text(self.voice.say(self.node))
        if not self.trail:
            return said
        siblings, index = self.trail[-1]
        role, numbers, _ = siblings[index]
        return f"{fill(self.roles[role], *numbers)}: {said}"

    def into(self) -> str | None:
        found = parts(self.node)
        if not found:
            return None
        self.trail.append((found, 0))
        return self.here()

    def out(self) -> str | None:
        if not self.trail:
            return None
        self.trail.pop()
        return self.here()

    def _step(self, by: int) -> str | None:
        if not self.trail:
            return None
        siblings, index = self.trail[-1]
        if not 0 <= index + by < len(siblings):
            return None
        self.trail[-1] = (siblings, index + by)
        return self.here()

    def next(self) -> str | None:
        return self._step(1)

    def previous(self) -> str | None:
        return self._step(-1)


def overview(tree: Node, lang: str = "en") -> str:
    """Give the shape of a long equation, with its large parts only named."""
    voice = speaker("natural", lang)
    kinds = voice.table["kinds"]

    def brief(node: Node, before: Node | None, after: Node | None) -> str:
        if node.kind == "group":
            return brief(node.kids[0], before, after)
        if atomic(node) or node.kind in ("sym", "text", "font", "fn", "op", "big", "blank"):
            return voice.item(node, before, None, "")
        if node.kind == "script" and all(atomic(kid) for kid in node.kids):
            return voice.item(node, before, None, "")
        if node.kind == "matrix":
            return fill(kinds["matrix"], len(node.kids) // node.cols, node.cols)
        if node.kind == "cases":
            return fill(kinds["cases"], len(node.kids) // 2)
        if node.kind == "lines":
            return fill(kinds["lines"], len(node.kids))
        if node.kind == "script" and node.kids[0].kind == "big":
            return voice.item(node.kids[0], before, None, "")
        return kinds.get(node.kind, kinds["expr"])

    if tree.kind != "seq":
        return to_text(brief(tree, None, None))
    words: list[str] = []
    for index, kid in enumerate(tree.kids):
        before = tree.kids[index - 1] if index else None
        said = brief(kid, before, None)
        # Neighbouring terms without an operator are one product; pause between them.
        joined = before is not None and symbol_class(kid) == symbol_class(before) == "ord"
        big = kid.kind not in ("num", "id") or before is not None and not atomic(before)
        words.append((PAUSE if joined and big and not is_minus(kid) else "") + said)
    return to_text(" ".join(words))
