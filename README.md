# Mathphrase

**Hear the shape of an equation.** Mathphrase turns LaTeX into clear spoken words, Braille and accessible MathML.

[![Test](https://github.com/Alind1007/mathphrase/actions/workflows/test.yml/badge.svg)](https://github.com/Alind1007/mathphrase/actions/workflows/test.yml)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![No dependencies](https://img.shields.io/badge/dependencies-none-brightgreen)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

![The quadratic formula being read aloud. Each spoken word lights up, and coloured lines show which words belong to the fraction, the root and the power.](docs/media/scope.gif)

**[Try it now in your browser](https://alind1007.github.io/mathphrase/)** ·
**[Watch the 95-second demo with sound](docs/media/mathphrase-demo.mp4)** ·
[Use cases](docs/USE_CASES.md) · [How it compares](docs/COMPARISON.md)

## The problem

Read these symbol by symbol and they sound the same: "root x plus y".

| Equation | Mathphrase says |
| --- | --- |
| `\sqrt{x}+y` | the square root of x, end root plus y |
| `\sqrt{x+y}` | the square root of x plus y, end root |

If you cannot see the page, those last two words are the whole difference. Screen readers, voice
assistants and audiobooks need them, and a language model's `$\frac{1}{n}$` needs them too.

## Start in one minute

```sh
pip install "git+https://github.com/Alind1007/mathphrase"
mathphrase 'x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}'
```

```text
x equals the fraction negative b plus or minus the square root of b squared minus 4 a c, end root, over 2 a, end fraction
```

```python
import mathphrase as m

m.speak(r"\sum_{i=1}^{n} i^2")  # 'the sum from i equals 1 to n of i squared'
m.speak(r"\sqrt{x}", lang="es")  # 'la raíz cuadrada de x'
m.read_text("Let $x^2$ be **odd**.")  # 'Let x squared be odd.\n'
m.to_mathml(r"\frac{1}{x}")  # '<math ... alttext="1 over x">...'
m.to_braille("x^2+y")  # '⠭⠘⠆⠐⠬⠽'
```

It runs offline, needs no packages, and never sends your text anywhere.

## What you can do with it

**Make a chatbot say math properly.** Feed it tokens as they arrive. Prose passes straight through, and
an equation waits only until it closes.

```python
stream = m.MathStream()
for token in llm_tokens:
    tts.say(stream.feed(token))  # never "dollar sign backslash frac"
tts.say(stream.flush())
```

**Turn notes into audio.** Markdown, LaTeX and Jupyter files work. Code and prices like $5 are left alone,
and macros defined in the file are understood.

```sh
mathphrase read notes.md -o notes.txt
mathphrase say --file chapter.md --wav chapter.wav   # uses the voice on your computer
```

**Walk through a long equation** with the arrow keys, the way a screen reader user would.

```sh
mathphrase explore '\frac{a+b}{2}'
```

**Add it to any website.** Copy [one 38 KB (gzipped) file](js/dist/mathphrase.min.js). Readers can click
KaTeX and MathJax equations to hear them, or you can use the element.

```html
<script src="mathphrase.min.js" data-enhance></script>
<math-phrase>\frac{a+b}{2}</math-phrase>
```

**Check your docs in CI**, so no reader meets an equation that cannot be heard.

```yaml
- uses: Alind1007/mathphrase@main
  with:
    files: docs README.md
```

**Give it to an AI assistant.** `mathphrase mcp` is a Model Context Protocol server with six tools.

```json
{ "mcpServers": { "mathphrase": { "command": "mathphrase", "args": ["mcp"] } } }
```

More: [`mathphrase serve`](docs/USE_CASES.md#call-it-from-another-language) for a local API,
[MathML and AsciiMath input](docs/SPEECH_GUIDE.md#other-inputs), and SSML with real pauses.

## Two styles

| | Natural (default) | Structured |
| --- | --- | --- |
| Made for | listening | exact transcripts, tests, dictation |
| `\frac{a}{b}` | a over b | start fraction a over b end fraction |
| Languages | English, Spanish, French, German, Hindi | English |

The structured style is reversible. Mathphrase can rebuild the equation from the words, which is how the
tests prove that no structure was lost:

```python
m.to_latex(m.speak(r"\frac{a}{b}", style="structured"))  # '\\frac{a}{b}'
```

## Does it work?

Everything here can be [rerun by you](docs/COMPARISON.md#run-it-yourself).

- **Real textbooks:** 8,980 of 9,013 different equations (99.6%) from six open books and courses are read
  without an error. On the research-level Stacks Project it is 117,270 of 123,639 (94.8%).
- **Nothing lost:** 3,000 random equations per test run survive equation → words → equation.
- **Two engines, one answer:** Python and JavaScript must give identical results on a shared file of 296
  equations in every language and format.

"Read without an error" means Mathphrase understood the LaTeX. It is not a score for how well listeners
understood it. **No study with screen reader users has been done yet**, and their feedback is the most
useful thing you could [contribute](CONTRIBUTING.md).

## Good to know

- Spanish, French, German and Hindi are drafts that need review by native speakers. Each language is
  [one JSON file](mathphrase/data), so fixing a phrase needs no programming.
- Braille (Nemeth) is experimental. It refuses what it does not know, but have it checked before printing.
- It reads what is written and does not solve or simplify. Unknown commands raise an error that points at
  the exact character.
- For a full screen reader stack, use [MathCAT](https://github.com/daisy/MathCAT) or
  [Speech Rule Engine](https://github.com/speech-rule-engine/speech-rule-engine). Mathphrase is for the
  places they do not reach: LaTeX in documents, chat, scripts and pipelines.

## Contributing

Good first contributions: correct a phrase in your language, or report an equation that sounds wrong. See
[CONTRIBUTING.md](CONTRIBUTING.md). If Mathphrase is useful to you, a star helps others find it.

Mathphrase grew out of a grouping problem in
[Image_captioning](https://github.com/Alind1007/Image_captioning), a document accessibility project by
Alind Sharma and Atrishi Jha. It is maintained by Alind Sharma and was developed with help from OpenAI
Codex and Claude. [MIT license](LICENSE).
