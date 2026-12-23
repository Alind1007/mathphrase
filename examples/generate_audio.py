"""Optional development tool for the synthetic showcase audio (requires FFmpeg + libflite)."""

import hashlib
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

AUDIO_IDS = ("power-addition", "fraction-denominator")
ROOT = Path(__file__).resolve().parent
AUDIO = ROOT / "audio"


def main() -> None:
    rows = [
        json.loads(line)
        for line in (ROOT / "contrast_pairs.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    AUDIO.mkdir(exist_ok=True)
    metadata = []
    for row in rows:
        if row["id"] not in AUDIO_IDS:
            continue
        for side in ("left", "right"):
            speech = row[f"{side}_speech"]
            name = f"{row['id']}-{side}.mp3"
            with TemporaryDirectory() as temp:
                Path(temp, "phrase.txt").write_text(speech, encoding="utf-8")
                subprocess.run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-y",
                        "-f",
                        "lavfi",
                        "-i",
                        "flite=textfile=phrase.txt:voice=slt",
                        "-ac",
                        "1",
                        "-ar",
                        "16000",
                        "-c:a",
                        "libmp3lame",
                        "-b:a",
                        "32k",
                        str(AUDIO / name),
                    ],
                    cwd=temp,
                    check=True,
                )
            content = (AUDIO / name).read_bytes()
            metadata.append(
                {
                    "pair": row["id"],
                    "side": side,
                    "file": name,
                    "speech": speech,
                    "sha256": hashlib.sha256(content).hexdigest(),
                }
            )
    (AUDIO / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
