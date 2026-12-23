"""Synthetic OCR-to-speech handoff. No OCR engine or private documents required."""

import json
from collections.abc import Iterable, Iterator

from mathphrase import MathError, speak

# Pretend these came from an upstream equation-recognition stage. The identifiers
# belong to the caller, not Mathphrase; keep them stable for a human review queue.
SYNTHETIC_RECORDS = (
    {"id": "demo:p1:eq1", "latex": r"\frac{1}{\sqrt{x}}+y"},
    {"id": "demo:p1:eq2", "latex": r"\sum_{i=1}^{n}a_i"},
    {"id": "demo:p2:eq1", "latex": r"\frac{x}"},
    {"id": "demo:p2:eq2", "latex": r"\begin{matrix}a&b\\c&d\end{matrix}"},
    {"id": "demo:p3:eq1", "latex": r"\unknown{x}"},
    {"id": "demo:p3:eq2", "latex": r"\sqrt{x+y}"},
)


def convert_records(
    records: Iterable[dict[str, str]],
) -> Iterator[dict[str, object]]:
    """Preserve one result per source ID, routing unsupported equations to review."""
    for record in records:
        source_id = record["id"]
        try:
            yield {"id": source_id, "status": "ready", "speech": speak(record["latex"])}
        except MathError as exc:
            yield {"id": source_id, "status": "review", "diagnostic": exc.as_dict()}


def main() -> None:
    for record in convert_records(SYNTHETIC_RECORDS):
        print(json.dumps(record, ensure_ascii=True))


if __name__ == "__main__":
    main()
