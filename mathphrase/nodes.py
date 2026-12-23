"""The equation tree shared by every output format."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field


@dataclass(eq=False)
class Node:
    """One piece of an equation.

    ``kind`` names the construct, ``value`` carries its label and ``kids`` its
    parts. ``start``/``end`` point back into the source text.

    ======== ============================ =======================================
    kind     value                        kids
    ======== ============================ =======================================
    num, id  the digits or letter
    sym      canonical command
    fn, big  canonical command
    op, text the label
    unknown  the command name
    seq      ``""``                       items in written order
    group    ``""``                       one explicit ``{...}`` group
    frac     ``""``                       numerator, denominator
    binom    ``""``                       top, bottom
    root     ``""``                       radicand, optional index
    script   ops such as ``^ _ '2 !1``    base, then one per ``^`` or ``_``
    fence    open and close, e.g. ``( ]`` body
    font     font name                    body
    accent   accent name                  body
    over     ``""``                       base, label above
    under    ``""``                       base, label below
    not      ``""``                       negated item
    box      ``""``                       body
    cancel   ``""``                       body
    matrix   environment name             cells, row by row (see ``cols``)
    cases    environment name             value, condition, value, condition...
    lines    ``""``                       one per line
    blank    ``""``
    ======== ============================ =======================================
    """

    kind: str
    value: str = ""
    kids: list[Node] = field(default_factory=list)
    start: int = 0
    end: int = 0
    cols: int = 0

    def walk(self) -> Iterator[Node]:
        yield self
        for kid in self.kids:
            yield from kid.walk()

    def shape(self) -> tuple:
        """Hashable structure without source positions, for comparing equations."""
        return (self.kind, self.value, self.cols, *(kid.shape() for kid in self.kids))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Node) and self.shape() == other.shape()

    def __hash__(self) -> int:
        return hash(self.shape())
