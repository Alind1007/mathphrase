"""Reproducible local throughput smoke benchmark; no network or dependencies."""

import json
from pathlib import Path
from statistics import median
from time import perf_counter

from mathphrase import speak


def main() -> None:
    path = Path(__file__).with_name("equations.jsonl")
    expressions = [
        json.loads(line)["latex"] for line in path.read_text(encoding="utf-8").splitlines()
    ]
    loops = 1000
    counts = loops * len(expressions)
    rates = []
    for _ in range(5):
        start = perf_counter()
        for _ in range(loops):
            for expression in expressions:
                speak(expression)
        rates.append(counts / (perf_counter() - start))
    print(f"{len(expressions)} synthetic equations, {counts:,} conversions per trial")
    print(f"Median of five trials: {median(rates):,.0f} expressions/sec (machine-dependent)")


if __name__ == "__main__":
    main()
