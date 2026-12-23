# Mathphrase

**Hear the structure of mathematics, not just the symbols.**

Mathphrase converts LaTeX equations into English speech text, with explicit
boundaries for fractions, roots, powers, limits, matrices, and piecewise expressions.
It runs entirely offline, with no runtime dependencies, model downloads, or API keys.

[![Test](https://github.com/Alind1007/mathphrase/actions/workflows/test.yml/badge.svg)](https://github.com/Alind1007/mathphrase/actions/workflows/test.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

**[Try the offline audio-and-text showcase](docs/demo.html)** (download and open
locally; no Python installation needed) · **[36-reading contrast evaluation](examples/contrast_pairs.jsonl)**

### Why it matters

Reading symbols one by one can hide the difference between expressions that sound
similar but mean different things.

| LaTeX | Mathphrase reads |
| --- | --- |
| `x^2+y` | x squared plus y |
| `x^{2+y}` | x to the power of 2 plus y end power |
| `\frac{1}{\sqrt{x}}+y` | start fraction 1 over square root of x end root end fraction plus y |
| `\frac{1}{\sqrt{x}+y}` | start fraction 1 over square root of x end root plus y end fraction |

The listener can hear which operation finishes first. Mathphrase deliberately
preserves the written structure rather than simplifying or solving the expression.
For a complete MathML-based accessibility stack, see mature projects such as
[MathCAT](https://github.com/daisy/MathCAT) and [Speech Rule Engine](https://github.com/speech-rule-engine/speech-rule-engine).
Mathphrase is a focused complement: direct LaTeX input, simple offline Python
integration, and explicit errors for unsupported syntax.

## Quick start

Python 3.10 or newer. Install from the repository into a virtual environment
(this requires access to GitHub at install time; reading equations does not):

```sh
python -m pip install "git+https://github.com/Alind1007/mathphrase.git"
mathphrase 'x^2+y^2=z^2'
```

```text
x squared plus y squared equals z squared
```

From a cloned source checkout, use `python -m pip install .`, or run
`python -m mathphrase 'x^2+y^2'` directly without installing anything.
Pass negative expressions after `--`, for example `mathphrase -- '-x^2'`.
The single quotes in the examples work in POSIX shells and PowerShell.

## Three outputs, one parsing engine

```sh
mathphrase '\sum_{i=1}^{n} a_i'
mathphrase --format json '\frac{a}{b}'
mathphrase --format ssml '\sqrt{x^2+y^2}'
```

The plain text output is suitable for a text-to-speech engine. JSON is machine
readable. SSML is escaped, engine-neutral XML; use an SSML-capable speech engine
and check its pronunciation. Mathphrase itself does not synthesize audio.

### Python API

```python
from mathphrase import MathError, speak, speak_ssml

try:
    speech = speak(r"\sqrt{a^2+b^2}")
    print(speech)
    print(speak_ssml(r"\frac{a}{b}"))
except MathError as error:
    print(error.as_dict())  # message, position, line, column
```

### Batch conversion for OCR or accessibility pipelines

Send valid UTF-8 text to stdin, one expression per line; every line in a valid
UTF-8 stream gets one JSON record, including parsing failures.
In a POSIX shell, for example:

```sh
printf '%s\n' 'x^3' 'x^' '\sqrt{x}' | mathphrase --jsonl
```

```jsonl
{"line": 1, "ok": true, "speech": "x cubed"}
{"line": 2, "ok": false, "error": {"message": "use braces around a compound or missing script", "position": 2, "line": 1, "column": 3}}
{"line": 3, "ok": true, "speech": "square root of x end root"}
```

In PowerShell, pipe an array: `'x^3','x^','\sqrt{x}' | mathphrase --jsonl`.
Exit status is 2 if any record failed, but later records still run. The line
number refers to stdin; error positions are relative to the original expression.
The source expression is not automatically echoed in the JSON output. A caller
can retain its own source ID and route failed records for human review.

## What it understands

| Structure | Example |
| --- | --- |
| Nested fractions and indexed roots | `\frac{1}{\sqrt[3]{x^2}}` |
| Subscripts, powers, primes, factorials | `a_{i+1}^2+n!!` |
| Functions and matched sized delimiters | `\sin\left(\theta+1\right)` |
| Limits, sums, products and integrals | `\sum_{k=0}^{n} k^2` |
| Greek letters, Unicode and relations | `α \leq \beta` |
| Binomial coefficients, accents and fonts | `\binom{n}{k}+\vec{v}` |
| Rectangular matrices | `\begin{pmatrix}a&b\\c&d\end{pmatrix}` |
| Piecewise expressions and simple text labels | `\begin{cases}x&x>0\\0&\text{otherwise}\end{cases}` |

See the [speech and syntax guide](docs/SPEECH_GUIDE.md) for supported syntax,
boundary conventions, diagnostic offsets, and intentional limitations.

## An actual integration path

For equation OCR, the upstream recognizer supplies LaTeX and a stable source ID.
Mathphrase turns a supported equation into speech text or a structured diagnostic
without guessing. A downstream speech engine reads successful results; humans
can inspect failed records.

```sh
python -m examples.pipeline
```

The synthetic six-record example produces four ready readings and two review
records, retaining every source ID. No OCR or speech service is needed to run it.

## Reliable by design

- **Predictable:** no model inference, no equation solving, no hidden multiplication.
- **Private:** local processing; no network calls, telemetric features or file reads
  beyond input explicitly provided to the CLI.
- **Fail clearly:** unsupported commands, malformed groups, oversized expressions,
  or excessive nesting raise `MathError` rather than guessing.
- **Testable:** exact-output regression cases, seeded generated expressions,
  malformed-input checks, batch recovery, and installed-package checks.

Try the [synthetic demo corpus](examples/equations.jsonl) or download
the [offline HTML showcase](docs/demo.html) and open it in a browser. The showcase
has no scripts or external assets and includes the verified readings and four
embedded synthetic audio examples (generated locally with FFmpeg/libflite).
To regenerate it and run the local benchmark:

```sh
python -m examples.demo --html docs/demo.html
python -m examples.evaluate    # 36 exact readings, 18 contrast pairs
python -m examples.benchmark   # machine-dependent throughput
python -m unittest -v
```

The frozen contrast set tests whether a structural change produces the expected
distinct speech in 18 synthetic minimal pairs. It is not a listener-comprehension
score. See the [design and evaluation notes](docs/DESIGN.md) for architecture,
tradeoffs, and how to reproduce the checks.

Mathphrase is not a general LaTeX interpreter, a proof checker, an OCR system, or
a replacement for a dedicated screen-reader math engine. It does not infer
mathematical semantics from typography. Review speech against the original
equation before using it in learning materials. No screen-reader user study has
been conducted; feedback from users of assistive technologies is particularly welcome.

## Contributing

Report a short synthetic example, the current reading, the expected reading,
and why the difference matters to a listener. See [CONTRIBUTING.md](CONTRIBUTING.md).
Please avoid sharing private documents or recordings.

This independent implementation addresses a grouping problem encountered in
[Image_captioning](https://github.com/Alind1007/Image_captioning), a collaborative
document accessibility project by Alind Sharma and Atrishi Jha. Mathphrase is
maintained by Alind Sharma and was developed with OpenAI Codex assistance.
The MIT license applies to this project only.
