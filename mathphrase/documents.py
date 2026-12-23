"""Find equations inside prose, and read whole documents or live text streams."""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from .errors import MathError
from .tables import LINES

ENVIRONMENTS = "|".join(sorted(LINES - {"split", "aligned", "gathered", "alignedat", "math"}))
OPENING = re.compile(
    r"(?P<fence>^[ ]{0,3}(?:`{3,}|~{3,})[^\n`]*\n)"
    r"|(?P<github>\$`)|(?P<code>`+)|(?P<escape>\\[\\$`])|(?P<display>\$\$)|(?P<dollar>\$)"
    r"|(?P<bracket>\\\[)|(?P<paren>\\\()"
    rf"|(?P<env>\\begin\{{(?:{ENVIRONMENTS})\*?\}})"
    r"|(?P<comment><!--)",
    re.MULTILINE,
)
ORDINALS = ("th", "st", "nd", "rd")  # "$n$th" is read "n-th"
MAX_INLINE = 1000
MAX_DISPLAY = 8192


@dataclass(frozen=True)
class Segment:
    """A run of prose, code or math; ``start`` is its offset in the document."""

    kind: str  # "text", "code" or "math"
    text: str
    start: int
    source: str
    display: bool = False


class _Waiting(Exception):
    """More input is needed to decide what starts at ``position``."""

    def __init__(self, position: int):
        self.position = position


def _money(text: str, at: int) -> bool:
    """``$5 today`` and ``$1,000.`` are prices, not equations."""
    return bool(
        re.match(
            r"\$\d[\d,.]*(?:[kKmMbB]\b)?(?:\s+[A-Za-z]{2,}|\s*[-–]\s*\$|[ \t]*\n|\s*$)", text[at:]
        )
    )


def _segments(text: str, final: bool = True) -> Iterator[Segment]:
    """Split text; with ``final=False`` stop at anything that may still grow."""
    position = plain = 0

    def prose(end: int) -> Iterator[Segment]:
        if end > plain:
            yield Segment("text", text[plain:end], plain, text[plain:end])

    def fence_start(at: int) -> int:
        """Include the few spaces that may stand before a code fence."""
        line = text.rfind("\n", 0, at) + 1
        indented = line >= plain and re.fullmatch(" {1,3}", text[line:at])
        return line if indented and text[at : at + 1] in ("`", "~") else at

    def closing(pattern: str, start: int, limit: int, at: int, flags: int = 0) -> re.Match | None:
        found = re.compile(pattern, flags).search(text, start)
        if found is None and not final and len(text) - start < limit:
            raise _Waiting(at)
        return found if found and found.start() - start <= limit else None

    try:
        while match := OPENING.search(text, position):
            at, after, kind = match.start(), match.end(), match.lastgroup
            if not final and after == len(text):
                raise _Waiting(fence_start(at))
            position = after
            segment = None
            if kind == "escape" or kind in ("code", "fence") and len(match.group()) > 200:
                continue
            if kind == "fence":
                mark = match.group().strip()
                ticks = re.match(r"`+|~+", mark).group()
                end = closing(rf"^[ ]{{0,3}}{ticks}[`~]*[ \t]*$", after, 10**7, at, re.MULTILINE)
                stop, body = (end.end(), text[after : end.start()]) if end else (len(text), "")
                body = body or text[after:stop]
                math = mark[len(ticks) :].strip().lower() == "math"
                segment = Segment("math" if math else "code", body, after, text[at:stop], math)
            elif kind == "code":
                if not final and len(match.group()) > 2 and "\n" not in text[after:]:
                    if fence_start(at) < at or text[at - 1 : at] in ("", "\n"):
                        raise _Waiting(fence_start(at))  # this may become a fenced block
                end = closing(rf"(?<!`){match.group()}(?!`)", after, 10**4, at)
                if end and not final and end.end() == len(text):
                    raise _Waiting(at)
                if end:
                    segment = Segment(
                        "code", text[after : end.start()], after, text[at : end.end()]
                    )
            elif kind == "comment":
                end = closing("-->", after, 10**5, at)
                if end:
                    segment = Segment("comment", "", after, text[at : end.end()])
            elif kind == "env":
                name = re.escape(match.group()[len(r"\begin") :])
                end = closing(rf"\\end{name}", after, MAX_DISPLAY, at)
                if end:
                    whole = text[at : end.end()]
                    segment = Segment("math", whole, at, whole, True)
            elif kind == "dollar":
                if not final and len(text) - after < 2:
                    raise _Waiting(at)
                if text[after].isspace() if after < len(text) else True:
                    continue
                if _money(text, at) and (final or not text[at:].rstrip().isalnum()):
                    if final or re.match(r"\$[\d,.]+(?:\s+[A-Za-z]{2,}|[ \t]*\n)", text[at:]):
                        continue
                scan = after
                while end := closing(r"(?<!\\)\$|\n[ \t]*\n", scan, MAX_INLINE, at):
                    if end.group() != "$":
                        end = None
                        break
                    if not final and end.end() == len(text):
                        raise _Waiting(at)
                    follows = text[end.end() : end.end() + 1]
                    if text[end.start() - 1].isspace() or follows.isdigit():
                        end = None
                    break
                if end:
                    segment = Segment(
                        "math", text[after : end.start()], after, text[at : end.end()]
                    )
            else:
                mark = {"display": r"(?<!\\)\$\$", "bracket": r"\\\]", "paren": r"\\\)",
                        "github": r"`\$"}[kind]  # fmt: skip
                end = closing(mark, after, MAX_DISPLAY, at)
                if end:
                    shown = kind in ("display", "bracket")
                    whole = text[at : end.end()]
                    segment = Segment("math", text[after : end.start()], after, whole, shown)
            if segment and (segment.kind != "math" or segment.text.strip()):
                yield from prose(at)
                yield segment
                position = plain = at + len(segment.source)
        if not final and text.endswith(("\\", "$", "`", "<", "<!", "<!-", "~")):
            tail = len(text) - len(text.rstrip("\\$`<!-~"))
            raise _Waiting(fence_start(max(plain, len(text) - tail)))
        if not final:
            cut = re.search(
                r"(?<!\\)(?:\\\\)*(\\(?:b(?:e(?:g(?:i(?:n(?:\{[a-z*]*)?)?)?)?)?)?)$", text
            )
            if cut and cut.start(1) >= plain:
                raise _Waiting(cut.start(1))
            line = text.rfind("\n") + 1
            if line >= plain and re.fullmatch(r"[ ]{1,3}", text[line:]):
                raise _Waiting(line)
        yield from prose(len(text))
    except _Waiting as waiting:
        yield from prose(waiting.position)


def find_math(text: str) -> Iterator[Segment]:
    r"""Yield text, code and math segments of a Markdown or LaTeX document.

    Understands ``$..$``, ``$$..$$``, ``\(..\)``, ``\[..\]``, equation environments,
    GitHub's ``$`..`$`` and ```` ```math ````. Code and prices are left alone.
    """
    return _segments(text)


DEFINITION = re.compile(
    r"\\(?:re)?newcommand\*?\s*\{?\s*\\([a-zA-Z]+)\s*\}?\s*(?:\[([1-9])\])?\s*(?=\{)"
    r"|\\def\s*\\([a-zA-Z]+)\s*((?:#[1-9])*)\s*(?=\{)"
    r"|\\DeclareMathOperator\*?\s*\{\s*\\([a-zA-Z]+)\s*\}\s*(?=\{)"
)


def collect_macros(text: str) -> tuple[dict[str, tuple[int, str]], str]:
    """Return macros defined in a document, and the document without them."""
    macros: dict[str, tuple[int, str]] = {}
    pieces = []
    position = 0
    while match := DEFINITION.search(text, position):
        depth, end = 0, match.end()
        for end in range(match.end(), len(text)):
            if text[end] in "{}" and text[end - 1] != "\\":
                depth += 1 if text[end] == "{" else -1
                if depth == 0:
                    break
        if depth:
            break
        body = re.sub(r"(?<!\\)%.*\n?", "", text[match.end() + 1 : end])
        command, count, plain, slots, operator = match.groups()
        if operator:
            macros[operator] = (0, rf"\operatorname{{{body}}}")
        else:
            macros[command or plain] = (int(count or len(slots or "") // 2), body)
        pieces.append(text[position : match.start()])
        position = end + 1
    pieces.append(text[position:])
    return macros, "".join(pieces)


class MathStream:
    """Convert math inside text that arrives in pieces, such as LLM output.

    Prose passes straight through. An equation is held back only until it closes,
    so a voice agent never says "dollar sign backslash frac".

    >>> stream = MathStream()
    >>> stream.feed("The area is $\\\\pi r"), stream.feed("^2$ exactly."), stream.flush()
    ('The area is ', 'pi r squared exactly.', '')
    """

    def __init__(self, read: Callable[[Segment], str] | None = None, **options):
        if read is None:
            from . import _segment_reader

            read = _segment_reader(**options)
        elif options:
            raise TypeError("pass either a reader or options, not both")
        self._read = read
        self._buffer = ""
        self._before = ""
        self._after_math = False
        self._line_start = True

    def feed(self, chunk: str) -> str:
        """Add text and return everything that is ready to be spoken."""
        self._buffer += chunk
        return self._emit(final=False)

    def flush(self) -> str:
        """Return what is left when the stream ends."""
        return self._emit(final=True)

    def _emit(self, final: bool) -> str:
        # A marker keeps "^" in the fence pattern honest when the buffer starts mid-line.
        prefix = "" if self._line_start else "\x00"
        output = []
        used = 0
        for segment in _segments(prefix + self._buffer, final):
            if not final and self._after_math and segment.source in ("t", "s", "n", "r"):
                break  # the start of "th" or a new word; the next piece will tell
            used += len(segment.source)
            text = segment.source.lstrip("\x00") if segment.kind != "math" else ""
            if segment.kind == "math":
                said = self._read(segment)
                if self._before[-1:].isalnum() and said[:1].isalnum():
                    said = " " + said
                output.append(said)
            else:
                if self._after_math and text[:1].isalnum() and self._before[-1:].isalnum():
                    text = ("-" if text[:2] in ORDINALS else " ") + text
                output.append(text)
            self._after_math = segment.kind == "math"
            self._before = output[-1] or self._before
        consumed = self._buffer[: max(0, used - len(prefix))]
        if consumed:
            self._line_start = consumed.endswith("\n")
        self._buffer = self._buffer[len(consumed) :]
        return "".join(output)


def notebook_text(source: str) -> str:
    """Return the Markdown cells of a Jupyter notebook as one document."""
    cells = json.loads(source).get("cells", [])
    chosen = [cell for cell in cells if cell.get("cell_type") == "markdown"]
    return "\n\n".join("".join(cell.get("source", [])) for cell in chosen)


def strip_markdown(text: str) -> str:
    """Remove Markdown and simple LaTeX markup that should not be read aloud."""
    text = re.sub(r"^[ ]{0,3}#{1,6}[ \t]+(.+?)[ \t]*#*$", r"\1.", text, flags=re.MULTILINE)
    text = re.sub(r"^(.*[^\s.!?:])\.\.$", r"\1.", text, flags=re.MULTILINE)
    text = re.sub(r"!\[([^\[\]]*)\]\([^()\s]*(?:\([^()\s]*\))?(?:\s+\"[^\"]*\")?\)", r"\1", text)
    text = re.sub(r"\[([^\[\]]+)\]\([^()\s]*(?:\([^()\s]*\))?(?:\s+\"[^\"]*\")?\)", r"\1", text)
    text = re.sub(r"^[ \t]*(?:\|[ \t]*)?:?-{3,}:?[ \t]*(?:\|[ \t]*:?-+:?[ \t]*)*(?:\|[ \t]*)?$\n?", "",
                  text, flags=re.MULTILINE)  # fmt: skip
    text = re.sub(r"^[ \t]*\|(.*)\|[ \t]*$",
                  lambda m: ", ".join(c.strip() for c in m.group(1).split("|") if c.strip()) + ".",
                  text, flags=re.MULTILINE)  # fmt: skip
    text = re.sub(r"^[ \t]*(?:>[ \t]?)+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^([ \t]*)[-*+][ \t]+", r"\1", text, flags=re.MULTILINE)
    text = re.sub(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1", r"\2", text)
    text = re.sub(r"(?<![\w*])[*_](?=\S)([^*_\n]+?)(?<=\S)[*_](?![\w*])", r"\1", text)
    text = re.sub(r"</?[a-zA-Z][^<>]*>", "", text)
    text = re.sub(r"\\(?:sub)*(?:section|chapter|paragraph|title)\*?\{([^{}]*)\}", r"\1.", text)
    text = re.sub(r"\\(?:textbf|textit|emph|underline|texttt)\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"\\(?:documentclass|usepackage)(?:\[[^\]]*\])?\{[^{}]*\}\n?", "", text)
    text = re.sub(r"\\(?:begin|end)\{(?:document|itemize|enumerate|center|quote)\}\n?", "", text)
    text = re.sub(r"\\(?:maketitle|item|newpage|noindent|centering)\b[ \t]*", "", text)
    text = re.sub(r"\\([\\`*_{}\[\]()#+.!$%&|-])", r"\1", text)
    return re.sub(r"\n{3,}", "\n\n", text)


def read_document(
    text: str,
    read: Callable[[Segment], str],
    *,
    markdown: bool = True,
) -> str:
    """Replace every equation with its reading and tidy the prose around it."""
    if not markdown:
        stream = MathStream(read)
        return stream.feed(text) + stream.flush()
    # Equations are swapped for private characters so that cleaning cannot touch them.
    said: list[str] = []
    pieces = []
    for segment in _segments(text):
        if segment.kind == "comment":
            continue
        if segment.kind == "text":
            pieces.append(segment.text)
            continue
        words = segment.text if segment.kind == "code" else read(segment)
        said.append(words)
        mark = f"\ue100{len(said) - 1}\ue101"
        pieces.append(f"{mark}\ue102" if segment.display else mark)
    clean = strip_markdown("".join(pieces))
    clean = re.sub("\ue102(?=\\s*[,.;:!?])", "", clean).replace("\ue102", ".")
    clean = re.sub(r"(?<=\ue101)(?=(?:th|st|nd|rd)\b)", "-", clean)
    clean = re.sub(r"(?<=\w)(?=\ue100)|(?<=\ue101)(?=\w)", " ", clean)
    clean = re.sub(r"\ue100(\d+)\ue101(?:\s+(?=[,.;:!?]))?", lambda m: said[int(m.group(1))], clean)
    return clean.strip() + "\n"


@dataclass(frozen=True)
class Finding:
    """One equation that cannot be read, located in its file."""

    line: int
    column: int
    latex: str
    error: MathError

    def as_dict(self) -> dict[str, object]:
        return {
            "line": self.line,
            "column": self.column,
            "latex": self.latex,
            "message": self.error.message,
            **({"hint": self.error.hint} if self.error.hint else {}),
        }


def audit_document(text: str, check: Callable[[Segment], object]) -> tuple[int, list[Finding]]:
    """Return how many equations a document has, and those that fail ``check``."""
    count = 0
    findings = []
    for segment in _segments(text):
        if segment.kind != "math":
            continue
        count += 1
        try:
            check(segment)
        except MathError as error:
            at = segment.start + min(error.position, len(segment.text))
            line = text.count("\n", 0, at) + 1
            column = at - text.rfind("\n", 0, at)
            findings.append(Finding(line, column, " ".join(segment.text.split()), error))
    return count, findings
