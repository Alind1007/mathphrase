# Mathphrase

Mathphrase turns a small subset of LaTeX into English text for speech synthesis. It marks where a denominator, root, or exponent ends so listeners can distinguish expressions that contain the same symbols.

| Input | Spoken text |
| --- | --- |
| `x^2+y` | x squared plus y |
| `x^{2+y}` | x to the power of 2 plus y end power |
| `\frac{1}{\sqrt{x}}+y` | start fraction 1 over square root of x end root end fraction plus y |

## Try it offline

Use Python 3.10 or later. From the source folder, run the following commands in PowerShell or a POSIX shell.

```sh
python -m mathphrase '\frac{1}{\sqrt{x^2+y^2}}'
echo 'x_{i+1}^3' | python -m mathphrase
python -m unittest -v
```

To install the command in a virtual environment, run `python -m pip install .` from this folder. There are no runtime dependencies, network requests or model downloads. The tool emits text. Pass that text to your preferred speech engine.

```python
from mathphrase import MathError, speak

try:
    print(speak(r"\sqrt{a^2+b^2}"))
except MathError as error:
    print(f"Review the source equation ({error})")
```

## Scope and limits

Use one expression per call. Supported structures include braced fractions, indexed roots, parentheses, scripts, Greek letter commands, common relations and arithmetic. Use braces around multi-character scripts. Decimal digits stay in the output for your speech engine. Adjacent letters are read separately. The reader preserves written order and does not infer multiplication or check mathematical validity.

Unsupported commands, mismatched delimiters, inputs over 8,192 characters and excessive nesting raise `MathError`. The CLI exits with status 2 on these errors. Matrices, general TeX, prose and OCR correction are outside this release. Review output against the original expression before using it in learning materials. No screen-reader user study has been conducted.

## Background

This independent implementation addresses a grouping problem encountered in [Image_captioning](https://github.com/Alind1007/Image_captioning), a collaborative document accessibility project by Alind Sharma and Atrishi Jha. Mathphrase is maintained by Alind Sharma and was developed with OpenAI Codex assistance. The MIT license applies to this project only.

See [contribution instructions](CONTRIBUTING.md) for examples of useful feedback.
