"""Display representative synthetic equations or generate an offline showcase."""

import argparse
import base64
import hashlib
import json
import sys
from html import escape
from pathlib import Path

from mathphrase import speak


def examples() -> list[dict[str, str]]:
    path = Path(__file__).with_name("equations.jsonl")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    for row in rows:
        speech = speak(row["latex"])
        if speech != row["speech"]:
            raise AssertionError(f"Unexpected reading for {row['latex']!r}: {speech}")
    return rows


def audio_samples() -> list[dict[str, str]]:
    """Return embedded audio only if its transcript and recorded hash match."""
    root = Path(__file__).resolve().parent
    pairs = {
        row["id"]: row
        for row in map(
            json.loads, (root / "contrast_pairs.jsonl").read_text(encoding="utf-8").splitlines()
        )
    }
    manifest = json.loads((root / "audio" / "manifest.json").read_text(encoding="utf-8"))
    samples = []
    for item in manifest:
        row = pairs[item["pair"]]
        side = item["side"]
        speech = speak(row[side])
        if item["speech"] != speech or speech != row[f"{side}_speech"]:
            raise ValueError(f"Audio transcript mismatch: {item['file']}")
        source = root / "audio" / item["file"]
        data = source.read_bytes()
        if hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError(f"Audio hash mismatch: {item['file']}")
        samples.append(
            {
                "latex": row[side],
                "speech": speech,
                "distinction": row["distinction"],
                "audio": base64.b64encode(data).decode("ascii"),
            }
        )
    return samples


def showcase(rows: list[dict[str, str]], samples: list[dict[str, str]] | None = None) -> str:
    """Build a self-contained accessible HTML report with escaped content."""
    items = []
    for index, row in enumerate(rows, 1):
        items.append(
            f'<article aria-labelledby="example-{index}"><h2 id="example-{index}">'
            f'Example {index:02d}</h2><p class="label">LaTeX source</p>'
            f"<pre><code>{escape(row['latex'])}</code></pre>"
            f'<p class="label">Speech text</p><p class="speech">{escape(row["speech"])}</p></article>'
        )
    listening = []
    for index, sample in enumerate(samples or [], 1):
        listening.append(
            f'<article aria-labelledby="listen-{index}"><h3 id="listen-{index}">'
            f"{escape(sample['distinction'])}</h3><pre><code>{escape(sample['latex'])}</code></pre>"
            f'<p class="label">Transcript</p><p class="speech">{escape(sample["speech"])}</p>'
            f'<audio controls preload="none" aria-label="Synthetic voice example {index}">'
            f'<source src="data:audio/mpeg;base64,{sample["audio"]}" type="audio/mpeg">'
            "Audio playback is not supported by this browser. Use the transcript above.</audio></article>"
        )
    listen_section = (
        (
            '<section aria-labelledby="listen-title"><h2 id="listen-title">Listen to the difference</h2>'
            "<p>These local synthetic speech samples use FFmpeg/libflite (slt voice), not Mathphrase itself. "
            "Playback is optional. The transcripts are the canonical expected readings.</p>"
            '<div class="grid">' + "\n".join(listening) + "</div></section>"
        )
        if listening
        else ""
    )
    return (
        """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mathphrase | Hear the structure of mathematics</title>
<style>
:root{color-scheme:light dark;--bg:#f4f7fa;--surface:#fff;--ink:#132638;--muted:#344c60;--accent:#0a625f;--border:#c5d4dc;--code:#e8f0f2}
@media(prefers-color-scheme:dark){:root{--bg:#101b27;--surface:#182b39;--ink:#f2f7fa;--muted:#c0d2dc;--accent:#8ce6d5;--border:#436070;--code:#10202e}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:1rem/1.6 system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:32px 20px 60px}
header{padding:16px 0 28px;border-bottom:1px solid var(--border);margin-bottom:24px}
.eyebrow,.label{font-size:.8rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--accent)}
h1{font-size:clamp(2rem,5vw,3.5rem);line-height:1.15;letter-spacing:-.035em;margin:.4rem 0}
h2{font-size:1.1rem;margin:1rem 0}
h3{font-size:1rem;margin:0 0 1rem}
audio{width:100%;margin-top:12px}
section+section{margin-top:30px}
header p{max-width:75ch;color:var(--muted)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:16px}
article{background:var(--surface);border:1px solid var(--border);border-radius:16px;padding:22px}
.label{margin:12px 0 6px}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:var(--code);padding:12px;border-radius:8px;margin:0}
code{font-size:.9rem}
.speech{margin:0;overflow-wrap:anywhere}
footer{margin-top:24px;padding:16px 0;border-top:1px solid var(--border);color:var(--muted)}
</style>
</head>
<body><main>
<header>
<p class="eyebrow">Mathphrase / Offline equation reader</p>
<h1>Hear the structure of mathematics.</h1>
<p>Compare the LaTeX source with the spoken text. Explicit boundaries tell a listener
where a fraction, root, exponent, or matrix cell ends.</p>
<p><strong>Dependency-free · Deterministic · No network requests</strong></p>
</header>
"""
        + listen_section
        + '<section class="grid" aria-label="Synthetic equation examples">'
        + "\n".join(items)
        + """
</section>
<footer>These synthetic examples are verified against the Python implementation.
Mathphrase provides speech text, not synthesized audio; review output before use
in learning materials. No assistive-technology user study has been conducted.</footer>
</main></body></html>
"""
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--html", type=Path, help="write a self-contained HTML showcase")
    group.add_argument("--check-html", type=Path, help="verify an existing showcase is current")
    args = parser.parse_args(argv)
    rows = examples()
    if args.html:
        args.html.write_text(showcase(rows, audio_samples()), encoding="utf-8")
    elif args.check_html:
        if args.check_html.read_text(encoding="utf-8") != showcase(rows, audio_samples()):
            parser.error("showcase is out of date; regenerate with --html")
    else:
        for row in rows:
            print(f"{row['latex']}\n  {row['speech']}\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
