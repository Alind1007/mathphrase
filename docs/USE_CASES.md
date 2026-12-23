# Where to use Mathphrase

| You are | Your problem | Use |
| --- | --- | --- |
| A teacher or student | Notes and slides cannot be listened to | `mathphrase read`, `mathphrase say` |
| Building a voice assistant or tutor | The voice reads raw LaTeX | `MathStream` |
| Publishing a course, blog or docs | Equations are silent images or markup | the web element, `mathphrase check` |
| Producing audiobooks or podcasts | Math has to be rewritten by hand | `read_text`, `speak_ssml` |
| Working on OCR or document AI | Recognised LaTeX must become speech or alt text | `speak`, `--jsonl` |
| Preparing accessible material | MathML and Braille are needed too | `to_mathml`, `to_braille` |
| Training or testing speech models | Equations need matching transcripts | the structured style, `to_latex` |

## Listen to notes and chapters

```sh
mathphrase read lecture.md                       # print the spoken version
mathphrase read thesis.tex --macros defs.sty     # use macros from another file
mathphrase read notebook.ipynb --lang de
mathphrase say --file lecture.md --wav lecture.wav
```

`say` uses the voice already on the computer: `say` on macOS, the built-in voices on Windows, or
`espeak-ng` on Linux. For a better voice, send the text to any speech service.

## Voice assistants and tutors

[`examples/voice_agent.py`](../examples/voice_agent.py) is a complete loop that speaks each sentence as
soon as it is ready. Splitting never matters: the tests cut thousands of texts at random places and expect
the same words. Unknown commands are read by name instead of stopping the conversation.

## Websites

```html
<script src="mathphrase.min.js" data-enhance data-lang="en"></script>
```

`data-enhance` lets readers click any KaTeX, MathJax 3 or annotated MathML equation to hear it. It leaves
existing accessibility markup alone, so screen readers keep their own math support.

`<math-phrase>\frac{a}{b}</math-phrase>` draws an equation that can be explored with the arrow keys and
heard with Enter. Add `lang="fr"` for another language, or `display` for a centred equation.

With a bundler, import from [`js/`](../js):

```js
import { speak, MathStream, toMathml } from "mathphrase";
```

## Alt text and OCR pipelines

One equation per line in, one JSON record per line out. A bad line does not stop the rest:

```sh
printf '%s\n' 'x^3' 'x^' '\sqrt{x}' | mathphrase --jsonl
```

```jsonl
{"line": 1, "ok": true, "speech": "x cubed"}
{"line": 2, "ok": false, "error": {"message": "use braces around a compound or missing script", "position": 2, "line": 1, "column": 3}}
{"line": 3, "ok": true, "speech": "the square root of x"}
```

[`examples/pipeline.py`](../examples/pipeline.py) keeps your own IDs and sends failures to human review.

## Documents that can be heard

```sh
mathphrase check docs/ --macros docs/macros.tex
```

This lists every equation that cannot be read, with its file, line and column, and exits with 1 if there
are any. As a GitHub Action, the same problems appear as warnings on the pull request.

## Call it from another language

`mathphrase serve` opens the playground and a small JSON API on your own computer:

```sh
curl -s localhost:8000/api/speak -d '{"latex": "x^2", "lang": "en"}'
```

It answers with `speech`, `overview`, `ssml`, `mathml` and `braille`. `/api/read` takes `{"text": "..."}`
and returns a whole document in words. The server has no login, so keep it on your own machine.

## AI assistants

`mathphrase mcp` offers `speak_math`, `read_document`, `describe_math`, `math_to_mathml`,
`math_to_braille` and `speech_to_latex` to any MCP client. It cannot open files or use the network.
