"""Evaluate a frozen, manually specified collection of structural minimal pairs."""

import json
from pathlib import Path

from mathphrase import speak


def evaluate() -> tuple[int, int, int]:
    """Return exact readings, distinct pairs, and pair count; raise on any mismatch."""
    rows = [
        json.loads(line)
        for line in Path(__file__)
        .with_name("contrast_pairs.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    exact = distinct = 0
    for row in rows:
        left, right = speak(row["left"]), speak(row["right"])
        if left != row["left_speech"] or right != row["right_speech"]:
            raise AssertionError(f"{row['id']}: unexpected readings {left!r}, {right!r}")
        exact += 2
        if left == right:
            raise AssertionError(f"{row['id']}: structural readings collide")
        distinct += 1
    return exact, distinct, len(rows)


def main() -> None:
    exact, distinct, total = evaluate()
    print(f"Exact readings: {exact}/{total * 2}; distinguished pairs: {distinct}/{total}")
    print("Synthetic, authored expectations; not a human-listener or general-LaTeX benchmark.")


if __name__ == "__main__":
    main()
