"""Check the frozen contrast pairs in both styles (run from the repository root)."""

import json
from pathlib import Path

from mathphrase import speak, to_latex


def load() -> list[dict[str, str]]:
    path = Path(__file__).with_name("contrast_pairs.jsonl")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def evaluate() -> tuple[int, int, int]:
    """Return exact structured readings, pairs distinct in both styles, and pairs."""
    pairs = load()
    exact = distinct = 0
    for pair in pairs:
        left, right = (speak(pair[side], style="structured") for side in ("left", "right"))
        if (left, right) != (pair["left_speech"], pair["right_speech"]):
            raise AssertionError(f"{pair['id']}: unexpected readings {left!r}, {right!r}")
        for said in (left, right):
            if speak(to_latex(said), style="structured") != said:
                raise AssertionError(f"{pair['id']}: {said!r} does not survive a round trip")
        exact += 2
        distinct += left != right and speak(pair["left"]) != speak(pair["right"])
    return exact, distinct, len(pairs)


if __name__ == "__main__":
    exact, distinct, total = evaluate()
    print(f"{exact}/{total * 2} exact structured readings, each rebuilt into its equation")
    print(f"{distinct}/{total} contrast pairs stay distinct in both styles")
