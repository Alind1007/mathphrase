"""Speak a chatbot answer while it is still being written.

Replace ``fake_model`` with your model's stream and ``say`` with your voice engine.
"""

import re
from collections.abc import Iterable, Iterator

from mathphrase import MathStream

ANSWER = r"""The roots are $x=\frac{-b\pm\sqrt{b^2-4ac}}{2a}$. If $b^2-4ac<0$ there are no real roots.
For a $5 bet, the expected value is \(\sum_{i} p_i v_i\)."""


def fake_model(answer: str = ANSWER) -> Iterator[str]:
    """Cut the answer into the uneven pieces a language model would send."""
    for match in re.finditer(r"\s?\S{1,4}", answer):
        yield match.group()


def sentences(tokens: Iterable[str]) -> Iterator[str]:
    """Yield complete, speakable sentences as early as possible."""
    stream = MathStream()
    waiting = ""
    for token in tokens:
        waiting += stream.feed(token)
        while match := re.search(r"(?<=[.!?])\s+", waiting):
            yield waiting[: match.start()]
            waiting = waiting[match.end() :]
    waiting += stream.flush()
    if waiting.strip():
        yield waiting.strip()


def say(sentence: str) -> None:
    print(f"[voice] {sentence}")


if __name__ == "__main__":
    for sentence in sentences(fake_model()):
        say(sentence)
