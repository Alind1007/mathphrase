"""Speak through the voice that is already on the computer."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .tables import language

# Text always travels on stdin, never on a command line or inside a script.
WINDOWS = """
Add-Type -AssemblyName System.Speech
[Console]::InputEncoding = [Text.Encoding]::UTF8
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $voice.SelectVoiceByHints('NotSet', 'NotSet', 0, $env:MATHPHRASE_LANG) } catch {}
if ($env:MATHPHRASE_WAV) { $voice.SetOutputToWaveFile($env:MATHPHRASE_WAV) }
$voice.Rate = [int]$env:MATHPHRASE_RATE
$voice.Speak([Console]::In.ReadToEnd())
$voice.Dispose()
"""


class VoiceError(RuntimeError):
    """No usable speech engine was found, or it failed."""


def command(
    lang: str = "en", wav: str | None = None, rate: int = 0
) -> tuple[list[str], dict[str, str]]:
    """Return the speech command for this system, and extra environment values."""
    tag = language(lang)["voice"]
    speed = 170 + 20 * rate
    if sys.platform == "win32":
        shell = shutil.which("powershell") or shutil.which("pwsh")
        if shell:
            extra = {"MATHPHRASE_LANG": tag, "MATHPHRASE_RATE": str(rate)}
            if wav:
                extra["MATHPHRASE_WAV"] = str(Path(wav).resolve())
            return [shell, "-NoProfile", "-NonInteractive", "-Command", WINDOWS], extra
    elif sys.platform == "darwin" and shutil.which("say"):
        output = ["-o", wav, "--data-format=LEI16@22050"] if wav else []
        return ["say", "-r", str(speed), *output, "-f", "-"], {}
    for engine in ("espeak-ng", "espeak"):
        if shutil.which(engine):
            output = ["-w", wav] if wav else []
            return [engine, "-v", tag.split("-")[0], "-s", str(speed), *output, "--stdin"], {}
    if not wav and shutil.which("spd-say"):
        return ["spd-say", "-w", "-l", tag.split("-")[0], "-e"], {}
    raise VoiceError(
        "no speech engine found; install espeak-ng (Linux), or pass the text to your own engine"
    )


def say(text: str, *, lang: str = "en", wav: str | None = None, rate: int = 0) -> None:
    """Speak text aloud, or write a WAV file."""
    if not -5 <= rate <= 5:
        raise ValueError("rate must be between -5 and 5")
    if wav is not None and (wav.startswith("-") or not wav.lower().endswith(".wav")):
        raise ValueError("audio output must be a .wav file")
    arguments, extra = command(lang, wav, rate)
    result = subprocess.run(
        arguments, input=text.encode("utf-8"), env={**os.environ, **extra}, capture_output=True
    )
    if result.returncode:
        detail = result.stderr.decode("utf-8", "replace").strip()[:300]
        raise VoiceError(f"{Path(arguments[0]).name} failed: {detail}")
