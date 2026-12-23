# Mathphrase for JavaScript

Turn LaTeX into clear spoken words, Braille and accessible MathML, in browsers and Node.js. No dependencies.

```html
<script src="mathphrase.min.js" data-enhance></script>
<math-phrase>\frac{a+b}{2}</math-phrase>
```

```js
import { MathStream, speak, toBraille, toMathml } from "mathphrase";

speak("\\sqrt{x}+y"); // "the square root of x, end root plus y"
speak("x^2", { lang: "fr" }); // "x au carré"
toMathml("x^2"); // <math … alttext="x squared">…</math>

const stream = new MathStream();
for await (const token of answer) say(stream.feed(token));
say(stream.flush());
```

| Function | Returns |
| --- | --- |
| `speak(latex, { lang, style, capitals, macros, strict })` | the spoken words |
| `speakSsml`, `toMathml`, `toBraille`, `overview` | other forms of the same equation |
| `score(latex)` | each word with the parts of the equation it belongs to |
| `explore(latex)` | an explorer with `into`, `out`, `next`, `previous` |
| `readText(text)`, `findMath(text)`, `MathStream` | equations inside prose |
| `enhance(root)` | makes KaTeX and MathJax equations on a page clickable |
| `say(text)` | speaks with the browser's voice |

Errors are `MathError` with `position`, `line`, `column` and `hint`. The package is not on npm yet; use
`dist/mathphrase.min.js` or install from a clone. See the [main README](../README.md).
