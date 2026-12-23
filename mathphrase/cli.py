"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any, TextIO

from . import (
    LANGUAGES,
    MAX_LENGTH,
    ON_ERROR,
    SOURCES,
    STYLES,
    MathError,
    __version__,
    audit_document,
    collect_macros,
    explore,
    overview,
    parse,
    read_text,
    speak,
    speak_ssml,
    to_braille,
    to_latex,
    to_mathml,
)
from .documents import notebook_text
from .voice import VoiceError, say

FORMATS = ("text", "json", "ssml", "mathml", "braille", "overview", "tree")
COMMANDS = {
    "read": "read a Markdown, LaTeX or notebook file with every equation in words",
    "say": "speak an equation or a file aloud, or save it as audio",
    "explore": "walk through an equation part by part",
    "check": "list equations in files that cannot be read (for CI)",
    "latex": "turn a structured reading back into LaTeX",
    "serve": "open the playground and JSON API on this computer",
    "mcp": "run a Model Context Protocol server for AI assistants",
}


def _bounded_lines(stream: TextIO) -> Iterator[tuple[int, str, bool]]:
    # Consume oversized lines in bounded chunks, preserving subsequent records.
    line_number = 0
    while True:
        raw = stream.readline(MAX_LENGTH + 2)
        if not raw:
            return
        line_number += 1
        terminated = raw.endswith("\n")
        value = raw[:-1] if terminated else raw
        if len(value) > MAX_LENGTH:
            while not terminated:
                part = stream.readline(MAX_LENGTH + 2)
                if not part or part.endswith("\n"):
                    break
            yield line_number, value[: MAX_LENGTH + 1], True
        else:
            yield line_number, value, False


def _run_jsonl(stream: TextIO, **options) -> int:
    failed = False
    for line, expression, oversized in _bounded_lines(stream):
        record: dict[str, object] = {"line": line}
        try:
            if oversized:
                raise MathError(
                    f"expression exceeds {MAX_LENGTH} characters", MAX_LENGTH, expression
                )
            record.update(ok=True, speech=speak(expression, **options))
        except MathError as error:
            failed = True
            record.update(ok=False, error=error.as_dict())
        print(json.dumps(record, ensure_ascii=True))
    return 2 if failed else 0


def _tree(node, depth: int = 0) -> str:
    label = f"{node.kind} {node.value}".strip()
    return "\n".join(["  " * depth + label, *(_tree(kid, depth + 1) for kid in node.kids)])


def _load(path: str) -> str:
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return notebook_text(text) if path.lower().endswith(".ipynb") else text


def _language_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--style", choices=STYLES, default="natural", help="default: natural")
    parser.add_argument("--lang", choices=LANGUAGES, default="en", help="default: en")
    parser.add_argument("--capitals", action="store_true", help="say 'capital A' for A")


def _voice(args) -> dict[str, Any]:
    return {"style": args.style, "lang": args.lang, "capitals": args.capitals}


def _expression_parser() -> argparse.ArgumentParser:
    listing = "\n".join(f"  {name:<9}{text}" for name, text in COMMANDS.items())
    parser = argparse.ArgumentParser(
        prog="mathphrase",
        description="Turn equations into clear spoken words, Braille and MathML.",
        epilog=f"commands (see 'mathphrase COMMAND --help'):\n{listing}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("expression", nargs="?", help="one equation, or use stdin")
    formats = parser.add_mutually_exclusive_group()
    formats.add_argument("--format", choices=FORMATS, default="text", help="default: text")
    formats.add_argument(
        "--jsonl",
        action="store_true",
        help="read one equation per input line; emit JSON results and continue on errors",
    )
    _language_options(parser)
    parser.add_argument("--from", dest="source", choices=SOURCES, default="auto")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def _speak(argv: list[str] | None) -> int:
    parser = _expression_parser()
    args = parser.parse_args(argv)
    if args.jsonl:
        if args.expression is not None:
            parser.error("--jsonl reads expressions from stdin; omit the expression argument")
        return _run_jsonl(sys.stdin, source=args.source, **_voice(args))
    given = args.expression
    expression = given if given is not None else sys.stdin.read(MAX_LENGTH + 1)
    source, kind = args.source, args.format
    if kind == "ssml":
        print(speak_ssml(expression, source=source, **_voice(args)))
    elif kind == "json":
        said = speak(expression, source=source, **_voice(args))
        print(json.dumps({"speech": said}, ensure_ascii=True))
    elif kind == "mathml":
        print(to_mathml(expression, source=source, lang=args.lang))
    elif kind == "braille":
        print(to_braille(expression, source=source))
    elif kind == "overview":
        print(overview(expression, source=source, lang=args.lang))
    elif kind == "tree":
        print(_tree(parse(expression, source=source)))
    else:
        print(speak(expression, source=source, **_voice(args)))
    return 0


def _command(name: str) -> argparse.ArgumentParser:
    return argparse.ArgumentParser(prog=f"mathphrase {name}", description=COMMANDS[name] + ".")


def _macros(paths: list[str]) -> dict:
    return {k: v for path in paths for k, v in collect_macros(_load(path))[0].items()}


def _read(argv: list[str]) -> int:
    parser = _command("read")
    parser.add_argument("file", help="a .md, .tex, .txt or .ipynb file, or - for stdin")
    parser.add_argument("-o", "--output", help="write to this file instead of the screen")
    parser.add_argument("--macros", action="append", default=[], help="a .tex or .sty file")
    parser.add_argument("--keep-markup", action="store_true", help="only change the equations")
    parser.add_argument(
        "--on-error",
        choices=ON_ERROR,
        default="spell",
        help="for unsupported math: read commands by name, keep the source, or stop",
    )
    _language_options(parser)
    args = parser.parse_args(argv)
    said = read_text(
        _load(args.file),
        markdown=not args.keep_markup,
        on_error=args.on_error,
        macros=_macros(args.macros),
        **_voice(args),
    )
    if args.output:
        Path(args.output).write_text(said, encoding="utf-8")
    else:
        sys.stdout.write(said)
    return 0


def _say(argv: list[str]) -> int:
    parser = _command("say")
    parser.add_argument("expression", nargs="?", help="one equation")
    parser.add_argument("--file", help="speak a whole document instead")
    parser.add_argument("--wav", help="save the audio to this .wav file")
    parser.add_argument("--rate", type=int, default=0, help="speed from -5 to 5")
    _language_options(parser)
    args = parser.parse_args(argv)
    if (args.expression is None) == (args.file is None):
        parser.error("give one equation or --file")
    if args.file:
        text = read_text(_load(args.file), **_voice(args))
    else:
        text = speak(args.expression, **_voice(args))
    print(text)
    say(text, lang=args.lang, wav=args.wav, rate=args.rate)
    return 0


KEYS = {"\x1b[A": "out", "\x1b[B": "into", "\x1b[C": "next", "\x1b[D": "previous",
        "\xe0H": "out", "\xe0P": "into", "\xe0M": "next", "\xe0K": "previous",
        "u": "out", "d": "into", "n": "next", "p": "previous", "r": "here",
        "up": "out", "down": "into", "right": "next", "left": "previous"}  # fmt: skip


def _keypress() -> str:  # pragma: no cover - needs a real terminal
    if sys.platform == "win32":
        import msvcrt

        key = msvcrt.getwch()
        return "\xe0" + msvcrt.getwch() if key in ("\x00", "\xe0") else key
    import termios
    import tty

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        key = sys.stdin.read(1)
        return key + sys.stdin.read(2) if key == "\x1b" else key
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def _explore(argv: list[str]) -> int:
    parser = _command("explore")
    parser.add_argument("expression", help="one equation")
    parser.add_argument("--aloud", action="store_true", help="also speak every step")
    _language_options(parser)
    args = parser.parse_args(argv)
    walk = explore(args.expression, lang=args.lang, style=args.style)
    print("Down: go inside   Up: go back   Left/Right: move   r: repeat   q: quit")
    said: str | None = walk.here()
    live = sys.stdin.isatty()
    while True:
        print("  " * walk.depth + (said or "(nothing further that way)"), flush=True)
        if args.aloud and said:
            say(said, lang=args.lang)
        key = _keypress() if live else sys.stdin.readline()
        if not key or key.strip() in ("q", "quit", "\x03", "\x04"):
            return 0
        move = KEYS.get(key) or KEYS.get(key.strip().lower(), "here")
        said = getattr(walk, move)()


def _check(argv: list[str]) -> int:
    parser = _command("check")
    parser.add_argument("files", nargs="+", help="files or folders")
    parser.add_argument("--macros", action="append", default=[], help="a .tex or .sty file")
    parser.add_argument("--format", choices=("text", "json", "github"), default="text")
    args = parser.parse_args(argv)
    total, results = 0, []
    shared = _macros(args.macros)
    for name in args.files:
        path = Path(name)
        kinds = (".md", ".tex", ".ipynb", ".mdx", ".rmd", ".qmd")
        found = sorted(p for p in path.rglob("*") if p.suffix.lower() in kinds and p.is_file())
        for page in found if path.is_dir() else [path]:
            text = _load(str(page))
            macros = {**shared, **collect_macros(text)[0]}
            count, findings = audit_document(
                text, lambda s, m=macros: parse(s.text, source="latex", macros=m)
            )
            total += count
            results += [(page.as_posix(), finding) for finding in findings]
    if args.format == "json":
        rows = [{"file": file, **finding.as_dict()} for file, finding in results]
        print(json.dumps({"equations": total, "problems": rows}, ensure_ascii=False, indent=2))
        return 1 if results else 0
    for file, item in results:
        hint = f" ({item.error.hint})" if item.error.hint else ""
        text = f"{item.error.message}{hint}"
        if args.format == "github":
            clean = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
            place = file.replace("%", "%25").replace(",", "%2C").replace(":", "%3A")
            print(f"::warning file={place},line={item.line},col={item.column}::{clean}")
        else:
            print(f"{file}:{item.line}:{item.column}: {text}")
    readable = total - len(results)
    share = 100 * readable / total if total else 100
    print(f"{readable} of {total} equations can be read aloud ({share:.1f}%)")
    return 1 if results else 0


def _latex(argv: list[str]) -> int:
    parser = _command("latex")
    parser.add_argument("speech", nargs="?", help="a structured reading, or use stdin")
    args = parser.parse_args(argv)
    print(to_latex(args.speech if args.speech is not None else sys.stdin.read()))
    return 0


def _serve(argv: list[str]) -> int:
    from .server import make_server

    parser = _command("serve")
    parser.add_argument("--host", default="127.0.0.1", help="default: this computer only")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    server = make_server(args.host, args.port)
    print(f"Mathphrase is at http://{args.host}:{server.server_port} (Ctrl+C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


def _mcp(argv: list[str]) -> int:
    from .mcp import serve

    _command("mcp").parse_args(argv)
    return serve()


HANDLERS = {
    "read": _read,
    "say": _say,
    "explore": _explore,
    "check": _check,
    "latex": _latex,
    "serve": _serve,
    "mcp": _mcp,
}


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point; returns an exit status."""
    argv = sys.argv[1:] if argv is None else argv
    try:
        if argv and argv[0] in HANDLERS:
            return HANDLERS[argv[0]](argv[1:])
        return _speak(argv)
    except UnicodeDecodeError:
        raise
    except (MathError, VoiceError, OSError, ValueError) as error:
        print(f"mathphrase: error: {error}", file=sys.stderr)
        return 2


def cli() -> int:
    """Executable entry point with a predictable UTF-8 pipe/file encoding."""
    for stream in (sys.stdin, sys.stdout):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="strict")
    try:
        return main()
    except UnicodeDecodeError:
        print("mathphrase: input must be valid UTF-8", file=sys.stderr)
        return 2
    except BrokenPipeError:
        sys.stderr.close()
        return 0
