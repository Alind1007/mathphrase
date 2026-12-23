# Design

```text
LaTeX ─────────┐                          ┌─ natural or structured words, SSML
MathML ─ LaTeX ┼─ tokens ─ equation tree ─┼─ MathML, Nemeth Braille
AsciiMath ─────┘  (with source positions) └─ explorer, overview
documents and live text ─ find equations ─ the same path
```

- **One tree, many outputs.** [`parser.py`](../mathphrase/parser.py) builds a tree of
  [`Node`](../mathphrase/nodes.py) objects that remember where they came from. Every output walks it.
- **Words are data.** [`mathphrase/data`](../mathphrase/data) holds one JSON file per language and
  `core.json` for commands. Neither engine contains phrases to translate.
- **Two engines, one truth.** The JavaScript engine mirrors the Python one and embeds the same JSON.
  `tests/golden.jsonl` freezes their shared answers, and CI rebuilds the browser files to catch drift.
- **Short only when safe.** The natural style drops an end marker only if the next thing cannot be
  mistaken for part of the scope. "The square root of x" is fine before "equals" but not before "plus".
  When the end is marked by a pause alone, SSML gets a real break.
- **Never guess.** Unknown commands fail with a position and a hint. Live text is the exception: there an
  unknown command is read by name, because silence would be worse.
- **Safe with hostile input.** Length, nesting, tokens and macro expansion are bounded. Nothing runs TeX,
  opens files named in the input, or evaluates anything. MathML with a DOCTYPE is refused. The local
  server answers only to local host names. Speech engines receive text on standard input, never as
  arguments.

## What the tests prove

- Structured speech rebuilds 3,000 random equations per run.
- About 12,000 random equations produce no two different ones with the same natural reading, apart from
  harmless merges such as sin x and sin(x), or stacked decorations.
- Text cut at random places gives the same words as the whole text.
- Every language table has the same entries and slots as English.

They do not show that people understand the result. That needs listeners, and has not been done.
