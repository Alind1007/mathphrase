"""Random well-formed equations for property tests."""

from __future__ import annotations

import random

LEAVES = ["x", "y", "2", "31", "n", r"\alpha ", r"\Gamma ", "B", r"\infty "]
JOINTS = ["+", "-", "=", r"\leq ", " ", ",", r"\in ", r"\to ", r"\times "]
SHAPES = [
    "{0}~{1}",
    r"\frac{{{0}}}{{{1}}}",
    r"\sqrt{{{0}}}",
    r"\sqrt[{0}]{{{1}}}",
    "x^{{{0}}}",
    "a_{{{0}}}^{{{1}}}",
    "({0})",
    "[{0}]",
    r"\left|{0}\right|",
    r"\lfloor {0}\rfloor ",
    r"\sum_{{{0}}}^{{{1}}} {2}",
    r"\int_{{{0}}} {1}",
    r"\lim_{{x\to {0}}} {1}",
    r"\sin({0})",
    r"\sin {0}",
    "f({0})",
    "f'({0})",
    r"\log_{{{0}}} {1}",
    r"\mathbf{{{0}}}",
    r"\hat{{{0}}}",
    r"\overline{{{0}}}",
    r"\vec{{{0}}}",
    r"\binom{{{0}}}{{{1}}}",
    r"\begin{{pmatrix}}{0}&{1}\\{2}&{0}\end{{pmatrix}}",
    r"\begin{{cases}}{0}&{1}\\{2}&\text{{otherwise}}\end{{cases}}",
    r"\begin{{aligned}}{0}&={1}\\{2}\end{{aligned}}",
    r"\overset{{{0}}}{{{1}}}",
    r"\boxed{{{0}}}",
    "{{{0}}}",
    "({0})!",
    r"\operatorname{{rank}}({0})",
    r"\text{{if }} {0}",
    r"\left.{0}\right|_{{{1}}}",
]


def equation(rng: random.Random, depth: int) -> str:
    if depth <= 0:
        return rng.choice(LEAVES)
    parts = [equation(rng, depth - 1 - (rng.random() < 0.4)) for _ in range(3)]
    return rng.choice(SHAPES).format(*parts).replace("~", rng.choice(JOINTS))
