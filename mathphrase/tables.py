"""Symbol and language tables, loaded once from the JSON files in ``data/``.

Everything a translator needs is in ``data/<language>.json``; everything about
LaTeX commands is in ``data/core.json``. The JavaScript build embeds the same files.
"""

from __future__ import annotations

import json
from functools import cache
from importlib.resources import files
from typing import Any


@cache
def _load(name: str) -> dict[str, Any]:
    path = files("mathphrase") / "data" / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


CORE = _load("core")
SYMBOLS: dict[str, list[str]] = CORE["symbols"]
FUNCTIONS: dict[str, str] = CORE["functions"]
LIMITS: dict[str, str] = CORE["limits"]
GREEK: dict[str, list[str]] = CORE["greek"]
ALIASES: dict[str, str] = CORE["aliases"]
LANGUAGES = ("en", "es", "fr", "de", "hi")

# Commands that only change appearance. Everything else is parsed or rejected.
SPACING = set(
    r"\, \: \; \! \> \/ \quad \qquad \enspace \enskip \thinspace \medspace \thickspace "
    r"\negthinspace \negmedspace \negthickspace \displaystyle \textstyle \scriptstyle "
    r"\scriptscriptstyle \limits \nolimits \displaylimits \nonumber \notag \hfill \allowbreak "
    r"\nobreak \big \Big \bigg \Bigg \bigl \Bigl \biggl \Biggl \bigr \Bigr \biggr \Biggr "
    r"\bigm \Bigm \biggm \Biggm \middle \hline \toprule \midrule \bottomrule \mathstrut \strut "
    r"\rm \centering \boldmath \unboldmath \relax \nobreakspace \break \newline \space ~".split()
) | {"\\ ", "\\\n"}
# Commands whose single braced argument has no spoken meaning.
IGNORED_ARGUMENT = set(
    r"\label \hspace \vspace \hskip \mspace \color \phantom \hphantom \vphantom \cline".split()
)
FENCES = {
    "(": (")", "("),
    "[": ("]", "["),
    r"\{": (r"\}", "{"),
    r"\langle": (r"\rangle", "<"),
    r"\lvert": (r"\rvert", "|"),
    r"\lVert": (r"\rVert", "||"),
    r"\lfloor": (r"\rfloor", "floor"),
    r"\lceil": (r"\rceil", "ceil"),
}
FENCE_ALIASES = {
    r"\lbrace": r"\{",
    r"\rbrace": r"\}",
    r"\lbrack": "[",
    r"\rbrack": "]",
    r"\vert": "|",
    r"\Vert": r"\|",
    "⟨": r"\langle",
    "⟩": r"\rangle",
    "⌊": r"\lfloor",
    "⌋": r"\rfloor",
    "⌈": r"\lceil",
    "⌉": r"\rceil",
    "‖": r"\|",
}
OPENERS = {**{k: v[1] for k, v in FENCES.items()}, "|": "|", r"\|": "||", ".": "."}
CLOSERS = {**{v[0]: v[1] for v in FENCES.values()}, "|": "|", r"\|": "||", ".": "."}
FONTS = {
    r"\mathbf": "bold",
    r"\boldsymbol": "bold",
    r"\bm": "bold",
    r"\pmb": "bold",
    r"\mathrm": "roman",
    r"\mathit": "italic",
    r"\mathnormal": "italic",
    r"\mathbb": "blackboard bold",
    r"\mathds": "blackboard bold",
    r"\mathcal": "calligraphic",
    r"\mathscr": "calligraphic",
    r"\mathsf": "sans serif",
    r"\mathtt": "monospace",
    r"\mathfrak": "fraktur",
}
ACCENTS = {
    r"\vec": "vector",
    r"\overrightarrow": "vector",
    r"\overline": "overline",
    r"\underline": "underline",
    r"\hat": "hat",
    r"\widehat": "hat",
    r"\bar": "bar",
    r"\tilde": "tilde",
    r"\widetilde": "tilde",
    r"\dot": "dot",
    r"\ddot": "double dot",
    r"\check": "check",
}
INFIX = {r"\over": "frac", r"\choose": "binom", r"\atop": "binom"}  # {a \over b}
SWITCHES = {r"\bf": "bold", r"\cal": "calligraphic", r"\it": "italic", r"\sf": "sans serif",
            r"\tt": "monospace", r"\frak": "fraktur", r"\Bbb": "blackboard bold"}  # fmt: skip
TEXT = set(r"\text \textrm \textnormal \textbf \textit \textsf \texttt \mbox \hbox \emph".split())
TRANSPARENT = {r"\mathop", r"\mathbin", r"\mathrel", r"\mathord", r"\mathopen", r"\mathclose",
               r"\mathpunct", r"\mathinner", r"\ensuremath"}  # fmt: skip
MATRICES = {
    "matrix": "matrix",
    "smallmatrix": "matrix",
    "array": "matrix",
    "pmatrix": "matrix",
    "bmatrix": "matrix",
    "Bmatrix": "matrix",
    "vmatrix": "determinant-style matrix",
    "Vmatrix": "double-bar matrix",
}
CASES = {"cases", "dcases", "rcases"}
LINES = {
    "aligned", "align", "alignat", "alignedat", "gather", "gathered", "split", "multline",
    "eqnarray", "equation", "flalign", "displaymath", "math", "subequations",
}  # fmt: skip
NEGATED = {
    "=": r"\neq",
    r"\in": r"\notin",
    r"\exists": r"\nexists",
    r"\mid": r"\nmid",
    r"\subseteq": r"\nsubseteq",
}
XARROWS = {
    r"\xrightarrow": r"\rightarrow",
    r"\xleftarrow": r"\leftarrow",
    r"\xrightleftharpoons": r"\rightleftharpoons",
    r"\xmapsto": r"\mapsto",
}


def language(code: str) -> dict[str, Any]:
    """Return the wording table for a language code such as ``en`` or ``hi-IN``."""
    base = str(code).replace("_", "-").split("-")[0].lower()
    if base not in LANGUAGES:
        raise ValueError(f"unsupported language {code!r}; choose from {', '.join(LANGUAGES)}")
    return _load(base)
