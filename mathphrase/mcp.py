"""A Model Context Protocol server over stdio, so AI assistants can use Mathphrase.

Register the command ``mathphrase mcp`` in any MCP client. No extra packages.
"""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from . import (
    LANGUAGES,
    STYLES,
    MathError,
    __version__,
    explore,
    overview,
    read_text,
    speak,
    to_braille,
    to_latex,
    to_mathml,
)
from .explore import parts

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
LATEX = {"type": "string", "description": "One equation as LaTeX, or a <math> element"}
LANG = {"type": "string", "enum": list(LANGUAGES), "default": "en"}


def _tool(name: str, description: str, properties: dict, required: list[str]) -> dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "inputSchema": {"type": "object", "properties": properties, "required": required},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
    }


TOOLS = [
    _tool(
        "speak_math",
        "Turn one equation into words for text to speech, alt text or explanations. "
        "'natural' is concise; 'structured' marks every boundary and can be reversed.",
        {"latex": LATEX, "style": {"type": "string", "enum": list(STYLES)}, "lang": LANG},
        ["latex"],
    ),
    _tool(
        "read_document",
        "Replace every equation in a Markdown or LaTeX document with spoken words.",
        {"text": {"type": "string"}, "lang": LANG},
        ["text"],
    ),
    _tool(
        "describe_math",
        "Give a short overview of an equation and name its direct parts.",
        {"latex": LATEX, "lang": LANG},
        ["latex"],
    ),
    _tool("math_to_mathml", "Return accessible MathML with alt text.", {"latex": LATEX}, ["latex"]),
    _tool("math_to_braille", "Return Nemeth Braille (common math).", {"latex": LATEX}, ["latex"]),
    _tool(
        "speech_to_latex",
        "Turn a reading made with style 'structured' back into LaTeX.",
        {"speech": {"type": "string"}},
        ["speech"],
    ),
]


def _describe(latex: str, lang: str = "en") -> str:
    walk = explore(latex, lang=lang)
    lines = [overview(latex, lang=lang)]
    said = walk.into()
    while said is not None:
        lines.append(f"- {said}")
        said = walk.next()
    return "\n".join(lines) if parts(walk.tree) else lines[0]


HANDLERS = {
    "speak_math": speak,
    "read_document": read_text,
    "describe_math": _describe,
    "math_to_mathml": to_mathml,
    "math_to_braille": to_braille,
    "speech_to_latex": to_latex,
}


def call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Run one tool; problems with the input are reported to the model as text."""
    schema = next(tool["inputSchema"] for tool in TOOLS if tool["name"] == name)
    unknown = set(arguments) - set(schema["properties"])
    missing = set(schema["required"]) - set(arguments)
    try:
        if unknown or missing:
            raise ValueError(f"wrong arguments: {', '.join(sorted(unknown | missing))}")
        if not all(isinstance(value, str) for value in arguments.values()):
            raise ValueError("arguments must be strings")
        first = schema["required"][0]
        values = {k: v for k, v in arguments.items() if k != first}
        text = HANDLERS[name](arguments[first], **values)
        return {"content": [{"type": "text", "text": text}]}
    except (MathError, ValueError) as error:
        return {"content": [{"type": "text", "text": str(error)}], "isError": True}


def respond(message: Any) -> dict[str, Any] | None:
    """Answer one JSON-RPC message, or return ``None`` for a notification."""
    if not isinstance(message, dict) or not isinstance(message.get("method"), str):
        return _error(None, -32600, "invalid request")
    method, identity = message["method"], message.get("id")
    params = message.get("params") or {}
    if identity is None:
        return None
    if not isinstance(params, dict):
        return _error(identity, -32602, "params must be an object")
    if method == "initialize":
        asked = params.get("protocolVersion")
        result: dict[str, Any] = {
            "protocolVersion": asked if asked in VERSIONS else VERSIONS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "mathphrase", "version": __version__},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        arguments = params.get("arguments") or {}
        if params.get("name") not in HANDLERS or not isinstance(arguments, dict):
            return _error(identity, -32602, "unknown tool or invalid arguments")
        result = call(params["name"], arguments)
    else:
        return _error(identity, -32601, f"unknown method {method}")
    return {"jsonrpc": "2.0", "id": identity, "result": result}


def _error(identity: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": identity, "error": {"code": code, "message": message}}


def serve(source: TextIO | None = None, target: TextIO | None = None) -> int:
    source, target = source or sys.stdin, target or sys.stdout
    for line in source:
        if not line.strip():
            continue
        try:
            answer = respond(json.loads(line))
        except (json.JSONDecodeError, RecursionError):
            answer = _error(None, -32700, "invalid JSON")
        if answer is not None:
            target.write(json.dumps(answer, ensure_ascii=False) + "\n")
            target.flush()
    return 0
