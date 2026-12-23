# How it compares

Checked in December 2026. Corrections are welcome.

| | Mathphrase | [MathCAT](https://github.com/daisy/MathCAT) | [Speech Rule Engine](https://github.com/speech-rule-engine/speech-rule-engine) | Asking a language model |
| --- | --- | --- | --- | --- |
| Main job | LaTeX in text, chat and pipelines | Screen readers | Math on the web, MathJax | Anything |
| Reads LaTeX directly | Yes | No, MathML | No, MathML | Yes |
| Finds equations in documents | Yes | No | No | Yes |
| Live text streams | Yes | No | No | Adds a delay |
| Words back to LaTeX | Yes (structured style) | No | No | Not guaranteed |
| Same input, same words | Yes | Yes | Yes | Not guaranteed |
| Step through an equation | Yes | Yes, more ways | Yes | No |
| Languages | 5 (4 are drafts) | 9 or more | More than 10 | Many |
| Braille | Nemeth, experimental | Nemeth, UEB and others | Nemeth and Euro Braille | Not guaranteed |
| Written in | Python and JavaScript | Rust | JavaScript | – |
| Works with NVDA, JAWS or Orca | No | Yes | Through web pages | No |

**Choose MathCAT or Speech Rule Engine** for a screen reader, for certified Braille work, or when you
already have MathML. They are mature and written by accessibility specialists. **Choose Mathphrase** when
your math is LaTeX inside other text and you want one small install.

## What was measured

**Real equations.** Every different equation in the Markdown, notebook and TeX files of these projects:

| Project | Commit | Read without an error |
| --- | --- | --- |
| cp-algorithms | `00b7b3f` | 4,739 of 4,757 |
| Dive into Deep Learning (d2l-en) | `23d7a5a` | 3,833 of 3,848 |
| fast.ai numerical linear algebra | `694453e` | 237 of 237 |
| Python Data Science Handbook | `d662314` | 86 of 86 |
| Mathematics for Machine Learning site | `01fe947` | 80 of 80 |
| Hugging Face deep RL course | `dbc53d8` | 5 of 5 |
| **Six books and courses** | | **8,980 of 9,013 (99.6%)** |
| Stacks Project (research algebraic geometry) | `c304430` | 117,270 of 123,639 (94.8%) |

Problems found in these projects were fixed along the way, so this shows coverage of common notation
rather than a blind test. Two projects that define nearly all their notation in unusual macro packages
score much lower: the HoTT book about 47% and the Open Logic Project about 30%.

**Pairs that are easy to confuse.** For 18 pairs such as `\sqrt{x}+y` and `\sqrt{x+y}`, do the two
readings differ as plain text?

| | Pairs that differ |
| --- | --- |
| Mathphrase, natural | 18 of 18 |
| Speech Rule Engine 4, MathSpeak | 18 of 18 |
| Speech Rule Engine 4, ClearSpeak | 13 of 18 |

The pairs were written for this project. Speech Rule Engine can also add pauses and other settings that
separate more of them, but plain text has no room for those.

**Braille.** On 1,500 equations sampled from cp-algorithms and d2l-en, 1,142 matched Speech Rule Engine
cell for cell, 308 differed and Mathphrase declined 50. Many differences are choices both codes allow or
quirks on either side, but nobody certified in Nemeth has reviewed them. Treat it as a draft.

**Speed.** About 10,000 short equations a second in Python on a small cloud machine.

## Run it yourself

```sh
git clone --depth 1 https://github.com/cp-algorithms/cp-algorithms
python -m tools.measure_coverage cp-algorithms

npm install --no-save mathjax-full@3 speech-rule-engine@4
node tools/compare_sre.mjs --show

python -m examples.benchmark
```
