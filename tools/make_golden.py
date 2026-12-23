"""Write tests/golden.jsonl: the readings both the Python and JavaScript engines must give.

Run it after an intended wording change and review the diff.
"""

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import mathphrase as m  # noqa: E402
from tests.generator import equation  # noqa: E402

CURATED = r"""
\frac{-b\pm\sqrt{b^2-4ac}}{2a}
\int_{-\infty}^{\infty} e^{-x^2}\,dx=\sqrt{\pi}
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}
\operatorname{softmax}(z)_i=\frac{e^{z_i}}{\sum_{j=1}^{K} e^{z_j}}
f'(x)=\lim_{h\to 0}\frac{f(x+h)-f(x)}{h}
\begin{pmatrix}\cos\theta&-\sin\theta\\\sin\theta&\cos\theta\end{pmatrix}
|x|=\begin{cases}x&x\geq 0\\-x&x<0\end{cases}
\nabla\times\mathbf{E}=-\frac{\partial\mathbf{B}}{\partial t}
\begin{align*}a&=b+c\\&=d\end{align*}
\left.\frac{x^2}{2}\right|_0^1
|x|+|y|\geq|x+y|
||x||_2
|a+|b||
f|_U
[0,1)
s[l\dots r)
\{x\in\mathbb{R}\mid x>0\}
\frac12+\frac34x
{n \choose k}={n! \over k!(n-k)!}
{\bf x}\cdot{\cal L}
x^{''}+y^{\prime}+z^{'}
{}^{14}C
\sqrt[3]{x}+\sqrt[n]{y}
\overset{\text{def}}{=}
\underbrace{a+b}_{n}
\xrightarrow{f}
a\equiv b\pmod n
A^\top B^{-1}A^*A^\dagger
90^\circ
\sin^{-1}x+\sin^2 x+\log_2 8
\frac{d^2y}{dx^2}
\sum_{\substack{i<n\\i\neq j}} a_i
1{,}000.5
\text{if $x>0$ then }y
\begin{bmatrix}1&&3\\4&5&6\end{bmatrix}
\begin{array}{c|c}a&b\\\hline c\end{array}
\not\in \not= \not\subset
\hat{x}\bar{y}\vec{AB}\overline{z}
\boxed{E=mc^2}\cancel{x}
x_i^{n+1}y
n!!+f'''
\varepsilon\Gamma\varphi
\tag{3}x
\Pr(X\le x)
\|\cdot\|
x^
\frac{1}
\foo{x}
\left(x\right]
x^12
\begin{matrix}a&b\\c\end{matrix}
\begin{tabular}a\end{tabular}
$x
x^2^3
%x
{
"""


def attempt(function, *args, **options):
    try:
        return function(*args, **options)
    except m.MathError as error:
        return {"error": error.message, "position": error.position}


def record(latex: str) -> dict[str, object]:
    def walk() -> list[str | None]:
        steps = "into next into next out next previous into".split()
        here = m.explore(latex)
        return [getattr(here, step)() for step in steps]

    return {
        "latex": latex,
        "structured": attempt(m.speak, latex, style="structured"),
        **{code: attempt(m.speak, latex, lang=code) for code in m.LANGUAGES},
        "loose": attempt(m.speak, latex, strict=False),
        "ssml": attempt(m.speak_ssml, latex),
        "mathml": attempt(m.to_mathml, latex),
        "braille": attempt(m.to_braille, latex),
        "overview": attempt(m.overview, latex),
        "walk": attempt(walk),
    }


def render() -> str:
    rng = random.Random(2026)
    latex = [line for line in CURATED.splitlines() if line]
    latex += [equation(rng, rng.choice((1, 2, 2, 3))) for _ in range(240)]
    rows = (json.dumps(record(item), ensure_ascii=False) for item in latex)
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    (ROOT / "tests" / "golden.jsonl").write_text(render(), encoding="utf-8")
