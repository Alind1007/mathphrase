"""Display representative synthetic expressions and verify their expected speech."""

import json
from pathlib import Path

from mathphrase import speak


def main() -> None:
    path = Path(__file__).with_name("equations.jsonl")
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        speech = speak(row["latex"])
        if speech != row["speech"]:
            raise AssertionError(f"Unexpected reading for {row['latex']!r}: {speech}")
        print(f"{row['latex']}\n  {speech}\n")


if __name__ == "__main__":
    main()
