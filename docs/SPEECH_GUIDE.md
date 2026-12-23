# Speech and syntax guide

Mathphrase is a bounded structural reader for one expression. Its design goal
is to make nested boundaries audible without pretending to understand arbitrary TeX.
This is a documented subset, not an implementation of the TeX language.

## Structure and wording

- Whitespace outside text labels is ignored. Numeric tokens are decimal digits,
  optionally followed by a decimal point and digits. Adjacent letters are
  spoken separately; multiplication is not inferred.
- Fractions (`\frac`, `\dfrac`, `\tfrac`) require two braced arguments.
  They read "start fraction ... over ... end fraction". `\binom{n}{k}`
  reads "start binomial n choose k end binomial".
- Roots require a braced radicand. An optional bracketed index changes the label;
  `\sqrt[3]{x}` is "cube root of x end root".
- A base can have one superscript and one subscript, in written order. A
  single unbraced ASCII letter/digit or Greek/infinity token is accepted;
  braces are required for compound scripts. Literal powers 2 and 3 receive
  "squared" and "cubed"; all other powers and subscripts have end markers.
  Repeated ungrouped scripts are rejected.
- Explicit parentheses, brackets, braced groups, escaped braces, angle brackets,
  floor/ceiling, and named vertical-bar delimiters have audible opening and
  closing markers. Matching `\left` / `\right` pairs are supported for
  these delimiters and vertical bars, not invisible or unmatched fences.
- Recognized functions (sine, cosine, tangent, inverse/hyperbolic variants, log,
  natural log, exponential, determinant, greatest common divisor) are spoken by
  name. Mathphrase does not infer their argument boundaries from juxtaposition;
  use explicit delimiters when needed.
- Summation, product, single/double/triple/contour integrals, limit,
  limit superior/inferior, min, and max read their subscripts and superscripts
  as lower and upper limits with separate end markers. It does not infer the
  integrand, differential, or scope of an ungrouped following expression.
- Postfix primes and factorials attach to a preceding base and are read in
  order. Multiple consecutive markers use double/triple or N-fold labels.
- Recognized set/logical symbols, Greek letters and variants, common
  comparisons, arithmetic and arrows have spoken names. Unrecognized
  symbols are rejected rather than silently dropped.
- Font commands (`\mathbf`, `\mathbb`, `\mathrm`, `\mathit`,
  `\mathcal`, `\mathsf`, `\mathtt`) preserve the font label and its
  boundary. Vector, overline, underline, hat/bar/tilde/dot/double-dot accents
  preserve their scope. A single-letter hat/bar/tilde/dot uses the familiar
  "x hat" style; compound arguments have start/end markers.
- `\text{...}` accepts a nonempty plain-text label, with whitespace normalized.
  It does not accept nested braces, commands, or control characters.
  `\operatorname{...}` additionally requires ASCII letters and spaces.
  Text labels are read as text, not interpreted as math; callers should provide
  suitable language and pronunciation separately.
- `\begin{matrix}...\end{matrix}` and the `pmatrix`, `bmatrix`,
  `Bmatrix`, `vmatrix`, and `Vmatrix` variants require rectangular,
  nonempty cells separated by `&` and rows by `\\`. A trailing row
  separator is accepted. Matrix dimensions, each row and column, and end markers
  are spoken. `vmatrix` is described as determinant-style, not evaluated;
  `Vmatrix` as a double-bar matrix. Parenthesis/bracket/brace matrix
  variants share the same matrix reading.
- `cases` uses the same row notation, with exactly two nonempty cells per
  row: value and condition. Each case and both cells have end markers.
- A single outer pair of `$`, `$$`, `\(...\)` or `\[...\]` may
  wrap the expression. Supported spacing/style commands are `\,`, `\:`,
  `\;`, `\!`, escaped space, `\quad`, `\qquad`, `\enspace`,
  `\thinspace`, `\displaystyle`, and `\textstyle`; they are ignored
  outside text labels.

## Intentional limits

Mathphrase preserves written structure; it does not enforce operator arity,
infer precedence, solve, evaluate, normalize algebra, distinguish every
possible meaning of typography, or guarantee a particular TTS pronunciation.
For example a trailing plus may be read as a symbol; `x+^2` is rejected because
the script has no supported base. Plain text may contain words that resemble
speech boundary markers. Do not treat speech text as a reversible mathematical
encoding or use it as an algebra parser.

Unsupported general TeX includes macro definitions, comments, arbitrary
environments, alignment/spacing options, invisible delimiters, arbitrary
text formatting, and mixing prose with multiple inline expressions. Expressions
are limited to 8,192 Unicode code points before trimming and 48 nested math
structures. Input is never executed.

## Error diagnostics and API

`speak(expression: str) -> str` returns speech text.
`speak_ssml(expression: str) -> str` returns a single SSML 1.0 XML document;
it uses English-US language metadata and escapes literal text. Both raise
`MathError` for unsupported syntax and `TypeError` for non-string input.

`MathError.position` is a zero-based code-point offset into the original
string, including whitespace and outer delimiters. `line` and `column`
are one-based, using newline characters as line breaks; the position can equal
the length of the expression for missing input. Errors describe the first
detected problem rather than attempting automatic repair.

`MathError.as_dict()` returns the message and coordinates. CLI stdin and stdout use UTF-8. Invalid UTF-8 bytes stop processing with exit 2
and a diagnostic on stderr (already emitted records remain). CLI single-expression
parse errors exit 2 with no stdout. JSONL mode emits one success/error JSON record per
stdin line; blank lines are errors, oversized lines are drained before advancing,
and later records are processed. No failed row is silently omitted.

## Accessibility feedback

These are testable speech conventions, not a claim of compliance with a
particular screen reader, accessibility standard, or speech engine. A user study
has not been conducted. Try synthetic expressions with the engine you use and
report pronunciation or grouping problems without sharing sensitive source material.
