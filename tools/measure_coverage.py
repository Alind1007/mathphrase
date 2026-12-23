"""Measure how many different equations in real projects can be read.

    git clone --depth 1 https://github.com/cp-algorithms/cp-algorithms
    python -m tools.measure_coverage cp-algorithms

Macros defined anywhere in a project are used for the whole project.
"""

import sys
from collections import Counter
from pathlib import Path

from mathphrase import MathError, find_math, speak
from mathphrase.documents import collect_macros, notebook_text


def load(root: Path, *suffixes: str) -> list[str]:
    texts = []
    for path in sorted(root.rglob("*")):
        if path.suffix in suffixes and path.is_file():
            try:
                text = path.read_text(encoding="utf-8")
                texts.append(notebook_text(text) if path.suffix == ".ipynb" else text)
            except ValueError:
                continue  # not UTF-8, or not a notebook
    return texts


def measure(root: Path) -> tuple[int, int, Counter]:
    macros = {}
    for text in load(root, ".tex", ".sty", ".cls"):
        macros.update(collect_macros(text)[0])
    equations = {
        segment.text
        for text in load(root, ".md", ".ipynb", ".tex")
        for segment in find_math(text)
        if segment.kind == "math"
    }
    problems: Counter = Counter()
    for latex in equations:
        try:
            speak(latex, source="latex", macros=macros)
        except MathError as error:
            problems[error.message] += 1
    return len(equations), sum(problems.values()), problems


def main() -> None:
    all_equations = all_problems = 0
    for name in sys.argv[1:]:
        total, failed, problems = measure(Path(name))
        all_equations, all_problems = all_equations + total, all_problems + failed
        share = 100 * (total - failed) / max(total, 1)
        print(f"{Path(name).name}: {total - failed} of {total} ({share:.1f}%)")
        for message, count in problems.most_common(3):
            print(f"    {count} x {message}")
    share = 100 * (all_equations - all_problems) / max(all_equations, 1)
    print(f"Total: {all_equations - all_problems} of {all_equations} ({share:.1f}%)")


if __name__ == "__main__":
    main()
