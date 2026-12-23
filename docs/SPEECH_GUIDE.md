# Speech and syntax guide

## How the natural style speaks

| You write | You hear |
| --- | --- |
| `x^2`, `x^n`, `x^{n+1}` | x squared · x to the power n · x to the power n plus 1, end power |
| `a_i`, `a_{ij}` | a sub i · a sub i j, end sub |
| `\frac12`, `\frac{a}{b}` | one half · a over b |
| `\frac{a+1}{b}` | the fraction a plus 1, over b, end fraction |
| `f(x)`, `\sin x`, `\sin^{-1}x`, `\log_2 x` | f of x · sine of x · inverse sine of x · log base 2 of x |
| `\sum_{i=1}^{n} i` | the sum from i equals 1 to n of i |
| `\lim_{x\to0} x` | the limit as x approaches 0 of x |
| `\frac{dy}{dx}` | d y by d x |
| `-x`, `a-x` | negative x · a minus x |
| <code>&#124;x&#124;</code>, `\lVert x\rVert` | the absolute value of x · the norm of x |
| <code>P(A&#124;B)</code>, `\{x\mid x>0\}` | … A given B … · … x such that x is greater than 0 … |
| `\mathbb{R}`, `\vec{v}`, `\hat{x}` | the real numbers · vector v · x hat |
| `A^\top`, `90^\circ`, `n!`, `f'` | A transpose · 90 degrees · n factorial · f prime |
| `\begin{pmatrix}a&b\\c&d\end{pmatrix}` | the 2 by 2 matrix, row 1: a, b, row 2: c, d, end matrix |
| `\begin{cases}x&x>0\\0&\text{else}\end{cases}` | 2 cases, case 1: x, for x is greater than 0, case 2: 0, else, end cases |

A comma in the output is a pause. The end of a part is announced unless what follows makes it obvious.

Speech engines say "A" and "a" alike. Use `capitals=True` (or `--capitals`) to hear "capital A".

A few readings are conventions rather than facts: f, g, h, F, G, H, P and Γ followed by a simple
parenthesis are read as functions, and `d` over `d` as a derivative. Everything else is read as written.

## The structured style

Every boundary has a start and an end: `x^{2+y}` is "x to the power of 2 plus y end power". Only
invisible things are normalised when it is turned back into LaTeX: spacing, `\cdot` and `\times`, and
the shape of matrix brackets. Text labels that contain the words "end text" cannot be reversed.

## What it understands

- **Structure:** fractions, binomials, roots, scripts, primes, factorials, sized and unsized delimiters,
  absolute values, half-open intervals, evaluation bars, `\overset`, `\underbrace`, `\xrightarrow`,
  `\boxed`, `\cancel`, `\substack`, `\pmod`, `\not`, `\tag`
- **Layouts:** all matrix environments, `array`, `cases`, `align`, `gather`, `split`, `multline` and
  similar, with or without a star, and rows separated by `\\`
- **Symbols:** over 200 commands and their Unicode characters, listed in
  [`core.json`](../mathphrase/data/core.json)
- **Fonts and accents:** bold, blackboard, calligraphic, fraktur and others; hats, bars, vectors, dots
- **Old habits:** `{a \over b}`, `{n \choose k}`, `{\bf x}`, `\frac12`
- **Your macros:** `speak(r"\R^n", macros={"R": r"\mathbb{R}"})`. In documents, `\newcommand`, `\def` and
  `\DeclareMathOperator` are collected for you. Macros with optional arguments are not supported.

Spacing, sizing and `\label` are ignored because they are not math. Diagrams such as `\xymatrix` and
TikZ are not supported.

## Other inputs

```sh
mathphrase --from asciimath 'sum_(i=1)^n i^2'
mathphrase '<math><msup><mi>x</mi><mn>2</mn></msup></math>'
```

`from_asciimath` and `from_mathml` return LaTeX if you want to keep it.

## Errors

Unsupported input raises `MathError` with `message`, `position` (characters from the start), `line`,
`column` and sometimes a `hint`:

```text
$ mathphrase '\alpa+1'
mathphrase: error: unsupported or misplaced token '\\alpa' (line 1, column 1); did you mean \alpha?
```

`strict=False` reads unknown commands by name instead. In documents and streams that is the default;
`on_error="keep"` leaves such equations in place and `on_error="raise"` stops. An equation is limited to
8,192 characters and 48 levels of nesting.
