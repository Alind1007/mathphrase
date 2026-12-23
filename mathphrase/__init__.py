"""Mathphrase: hear the structure of mathematics.

>>> import mathphrase
>>> mathphrase.speak(r"\\frac{1}{\\sqrt{x}+y}")
'the fraction 1, over the square root of x, end root plus y, end fraction'
"""

from __future__ import annotations

from typing import Any
from xml.etree.ElementTree import Element, SubElement, tostring

from . import asciimath as _asciimath
from . import braille as _braille
from . import mathml as _mathml
from .documents import MathStream, Segment, audit_document, collect_macros, find_math, read_document
from .errors import MathError
from .explore import Explorer
from .explore import overview as _overview
from .nodes import Node
from .parser import MAX_DEPTH, MAX_LENGTH, Macros
from .parser import parse as _parse
from .speech import PAUSE, STYLES, speaker, tidy, to_text
from .tables import LANGUAGES, language
from .unspeak import to_latex

__version__ = "1.0.0"
SOURCES = ("auto", "latex", "mathml", "asciimath")
ON_ERROR = ("keep", "spell", "raise")


def parse(
    expression: str, *, source: str = "auto", macros: Macros | None = None, strict: bool = True
) -> Node:
    """Parse one equation into a tree of :class:`Node`.

    ``source`` is ``latex``, ``mathml``, ``asciimath`` or ``auto`` (MathML when it
    starts with a tag, otherwise LaTeX). ``macros`` maps names to LaTeX, for example
    ``{"R": r"\\mathbb{R}"}``. ``strict=False`` reads unknown commands by name.
    """
    if source not in SOURCES:
        raise ValueError(f"unknown source {source!r}; choose from {', '.join(SOURCES)}")
    if not isinstance(expression, str):
        raise TypeError("expression must be a string")
    if source == "mathml" or source == "auto" and expression.lstrip()[:6].lower() == "<math>":
        expression = _mathml.read(expression)
    elif source == "auto" and expression.lstrip()[:6].lower() in ("<math ", "<math\n"):
        expression = _mathml.read(expression)
    elif source == "asciimath":
        expression = _asciimath.read(expression)
    return _parse(expression, macros=macros, strict=strict)


def speak(
    expression: str,
    *,
    style: str = "natural",
    lang: str = "en",
    capitals: bool = False,
    source: str = "auto",
    macros: Macros | None = None,
    strict: bool = True,
) -> str:
    """Return the equation as words; raise :class:`MathError` on unsupported input.

    ``style="natural"`` sounds like a teacher. ``style="structured"`` marks every
    boundary, and :func:`to_latex` can turn it back into the equation. ``capitals``
    says "capital A", which speech engines otherwise pronounce like "a".
    """
    tree = parse(expression, source=source, macros=macros, strict=strict)
    return to_text(speaker(style, lang, capitals).say(tree))


def speak_ssml(expression: str, *, lang: str = "en", pause_ms: int = 250, **options: Any) -> str:
    """Return an escaped SSML 1.0 document with real pauses at structural breaks."""
    if not 0 <= pause_ms <= 5000:
        raise ValueError("pause_ms must be between 0 and 5000")
    style = options.pop("style", "natural")
    voice = speaker(style, lang, options.pop("capitals", False))
    marked = tidy(voice.say(parse(expression, **options)))
    root = Element(
        "speak",
        {
            "xmlns": "http://www.w3.org/2001/10/synthesis",
            "version": "1.0",
            "xml:lang": language(lang)["voice"],
        },
    )
    first, *rest = marked.split(PAUSE)
    root.text = first
    for piece in rest:
        SubElement(root, "break", {"time": f"{pause_ms}ms"}).tail = piece
    return tostring(root, encoding="unicode")


def to_mathml(expression: str, *, display: bool = False, lang: str = "en", **options: Any) -> str:
    """Return accessible MathML with the natural reading as its ``alttext``."""
    tree = parse(expression, **options)
    said = to_text(speaker("natural", lang).say(tree))
    return _mathml.write(tree, display=display, alttext=said)


def to_braille(expression: str, **options: Any) -> str:
    """Return Nemeth Braille cells for common math (experimental)."""
    return _braille.write(parse(expression, **options))


def from_mathml(source: str) -> str:
    """Convert presentation MathML to LaTeX."""
    return _mathml.read(source)


def from_asciimath(source: str) -> str:
    """Convert AsciiMath to LaTeX."""
    return _asciimath.read(source)


def explore(
    expression: str, *, lang: str = "en", style: str = "natural", **options: Any
) -> Explorer:
    """Return an :class:`Explorer` positioned on the whole equation."""
    return Explorer(parse(expression, **options), lang=lang, style=style)


def overview(expression: str, *, lang: str = "en", **options: Any) -> str:
    """Return a one-line outline of a long equation."""
    return _overview(parse(expression, **options), lang)


def _segment_reader(
    *,
    style: str = "natural",
    lang: str = "en",
    capitals: bool = False,
    macros: Macros | None = None,
    on_error: str = "spell",
):
    if on_error not in ON_ERROR:
        raise ValueError(f"unknown on_error {on_error!r}; choose from {', '.join(ON_ERROR)}")
    voice = speaker(style, lang, capitals)

    def read(segment: Segment) -> str:
        try:
            tree = _parse(segment.text, macros=macros, strict=on_error != "spell")
        except MathError:
            if on_error == "raise":
                raise
            return segment.source
        return to_text(voice.say(tree))

    return read


def read_text(
    text: str,
    *,
    style: str = "natural",
    lang: str = "en",
    capitals: bool = False,
    macros: Macros | None = None,
    markdown: bool = True,
    on_error: str = "spell",
) -> str:
    """Read a whole Markdown or LaTeX document: prose stays, equations become words.

    Macros defined in the document are used. ``on_error`` decides what happens to an
    equation that is not fully understood: ``spell`` reads unknown commands by name,
    ``keep`` leaves the source in place and ``raise`` stops with a ``MathError``.
    """
    found, body = collect_macros(text)
    reader = _segment_reader(
        style=style, lang=lang, capitals=capitals, on_error=on_error,
        macros={**found, **dict(macros or {})},
    )  # fmt: skip
    return read_document(body, reader, markdown=markdown)


__all__ = [
    "LANGUAGES",
    "MAX_DEPTH",
    "MAX_LENGTH",
    "STYLES",
    "Explorer",
    "MathError",
    "MathStream",
    "Node",
    "Segment",
    "audit_document",
    "explore",
    "find_math",
    "from_asciimath",
    "from_mathml",
    "overview",
    "parse",
    "read_text",
    "speak",
    "speak_ssml",
    "to_braille",
    "to_latex",
    "to_mathml",
]
