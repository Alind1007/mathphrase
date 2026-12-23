# Changelog

## 1.0.0 (unreleased)

A rewrite around an equation tree. The exact wording of 0.2 lives on as `style="structured"`.

**Changed**

- The natural style is now the default. Pass `style="structured"` for the earlier wording.
- `mathphrase` is a package instead of a single module.
- Blank matrix cells, half-open intervals, `\left.` and `?` are now read instead of rejected.

**Added**

- Natural readings in English, Spanish, French, German and Hindi
- MathML output and input, AsciiMath input, Nemeth Braille (experimental), SSML with pauses
- `read_text` and `mathphrase read` for Markdown, LaTeX and notebooks; `MathStream` for live text
- `to_latex`, which rebuilds an equation from a structured reading
- `explore`, `overview`, `say`, `check`, `serve` and `mcp` commands, and a GitHub Action
- User macros, `align` and similar environments, about 100 more symbols, old TeX forms, better hints
- A JavaScript engine with a `<math-phrase>` element, and an offline playground

**Removed**

- The static HTML showcase and its audio files, replaced by the playground and a video
