# Design, evaluation and tradeoffs

## The product problem

LaTeX from an equation editor or OCR pipeline often arrives as plain source.
Reading its characters sequentially loses structure: `x^2+y` and `x^{2+y}`
differ in scope. Mathphrase provides a tiny structural transformation before
a text-to-speech system, with no network or model dependency. It is intended to
complement, not replace, mature math-accessibility engines and screen readers.

## Architecture

```text
LaTeX (one expression or stream)
    -> bounded lexical scan with original source offsets
    -> recursive structural reader (explicit delimiters, scripts, environments)
    -> canonical English text
    -> plain text | escaped SSML | JSON/JSONL records
```

The scanner retains code-point positions and rejects unknown tokens rather than
silently deleting them. A recursive structural reader consumes balanced groups
and marks their closing boundaries in speech. It handles nested matrices and
cases using row/cell boundaries. It intentionally does not build an algebraic
evaluation or general TeX engine: it preserves written order and supported
structure, with a depth cap and input limit. This avoids using unsafe
evaluation, invoking TeX or loading arbitrary files. At the CLI boundary,
UTF-8 is explicit, JSONL recovers from each parse error, and diagnostics point
back to the source string. A malformed UTF-8 stream cannot safely be recovered
line by line and stops with an error.

All output formats call the same `speak` function, so the speech wording does
not diverge. SSML uses the standard-library XML serializer to escape text rather
than manually interpolating markup. It does not promise identical pronunciation
across engines. The standalone showcase audio is produced separately using
FFmpeg/libflite (slt synthetic voice) from the frozen transcripts; Mathphrase
does not bundle the speech engine. It includes optional native audio controls,
visible transcripts, no autoplay and no external requests. Audio files and
transcript hashes are checked when the HTML is generated. Regenerate the audio
with `python -m examples.generate_audio` using FFmpeg with libflite and libmp3lame,
then regenerate the showcase with `python -m examples.demo --html docs/demo.html`.
Voice output can vary with FFmpeg/libflite versions.

## Evaluation contract

The [contrast set](../examples/contrast_pairs.jsonl) contains 18 synthetic
minimal pairs with authored expected outputs (36 readings), across numerator,
denominator, nested fraction/root, superscript/subscript, limit, font, accent,
factorial, function fence, explicit brace, matrix shape and case-cell scope.
For each pair, the evaluation asserts BOTH exact expected readings and that
the outputs differ. The demo corpus is a separate gallery of representative
examples. Neither corpus is a comprehensive LaTeX specification or a
perceptual evaluation with listeners.

```sh
python -m examples.evaluate
python -m examples.benchmark
python -m examples.pipeline
python -m unittest -v
```

The benchmark performs five trials over the same 16-example demo corpus, 1,000
conversions per expression per trial, and reports median expressions/second.
The value depends on Python, hardware and input. It is a throughput smoke
benchmark, not a comparison to another system or a latency guarantee.

The integration example drives six synthetic OCR-result records through the
Python API and deliberately includes two malformed/unsupported inputs. It
asserts every caller-owned ID is preserved and failures are routed to review.
This tests a real integration pattern without using a private document,
running OCR, or pretending a TTS engine is built into Mathphrase.

## Engineering choices

- **Bounded input instead of TeX expansion.** Richer syntax is possible, but
  supporting arbitrary macros would require a much larger parser, resource
  isolation, and a different security model.
- **Explicit end markers instead of terse natural language.** They can be more
  verbose, especially with matrices, but make nested boundaries testable.
  A future user-led evaluation could compare compact and explicit readings.
- **No runtime dependencies.** A pure Python wheel and the source module can
  run offline. Development tools and the optional audio generator do not
  become application dependencies.
- **Reject unsupported syntax rather than make a plausible guess.** Human
  review is appropriate when a recognition error or unsupported command could
  change a mathematical meaning.

What remains to establish: comprehension and preferred wording with actual
assistive-technology users, engine-specific pronunciation, language support,
and broader grammar coverage informed by real user feedback. No adoption,
user-study, compliance, or comparison-based performance claims are made.
