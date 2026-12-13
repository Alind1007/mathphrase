"""Read a small LaTeX math vocabulary aloud as English text."""

import argparse
import re
import sys

SYMBOLS = {
    "+": "plus", "-": "minus", "−": "minus", "=": "equals",
    "/": "divided by", "*": "times", "×": "times", "÷": "divided by",
    "<": "less than", ">": "greater than", "≤": "less than or equal to",
    "≥": "greater than or equal to", "≠": "not equal to", "π": "pi",
    "∞": "infinity", "±": "plus or minus", ",": "comma",
    r"\times": "times", r"\cdot": "times", r"\div": "divided by",
    r"\pm": "plus or minus", r"\infty": "infinity", r"\neq": "not equal to",
    r"\leq": "less than or equal to", r"\geq": "greater than or equal to",
    r"\approx": "approximately equals",
}
for name in ("alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu "
             "nu xi omicron pi rho sigma tau upsilon phi chi psi omega").split():
    SYMBOLS["\\" + name] = name
    SYMBOLS["\\" + name.title()] = "capital " + name.title()

TOKEN = re.compile(r"\\[a-zA-Z]+|[0-9]+(?:\.[0-9]+)?|\S")
WRAPPERS = (("$$", "$$"), ("$", "$"), (r"\(", r"\)"), (r"\[", r"\]"))
GROUPS = {"(": (")", "parenthesis"), "[": ("]", "bracket")}


class MathError(ValueError):
    """Input is outside the supported structural subset."""


class _Reader:
    def __init__(self, text):
        self.tokens = TOKEN.findall(text)
        self.index = 0

    def peek(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else None

    def take(self):
        value = self.peek()
        if value is None:
            raise MathError("unexpected end of expression")
        self.index += 1
        return value

    def sequence(self, end, depth):
        if depth > 48:
            raise MathError("expression nested too deeply")
        words = []
        while self.peek() != end:
            if self.peek() is None:
                raise MathError(f"missing {end}")
            if self.peek() in ("^", "_"):
                if not words:
                    raise MathError("script requires a base")
                op = self.take()
                arg = self.argument(depth)
                if op == "^" and arg in ("2", "3"):
                    words.append("squared" if arg == "2" else "cubed")
                elif op == "^":
                    words.append(f"to the power of {arg} end power")
                else:
                    words.append(f"subscript {arg} end subscript")
            else:
                words.append(self.atom(depth))
        if end is not None:
            self.take()
        if not words:
            raise MathError("empty expression or group")
        return " ".join(words)

    def argument(self, depth, *, braced=False):
        if self.peek() == "{":
            self.take()
            return self.sequence("}", depth + 1)
        if braced:
            raise MathError("expected braced argument")
        token = self.peek()
        if token and (re.fullmatch("[a-zA-Z0-9]", token) or token.startswith("\\")):
            return self.atom(depth + 1)
        raise MathError("use braces around a compound script")

    def atom(self, depth):
        if depth > 48:
            raise MathError("expression nested too deeply")
        token = self.take()
        if token in GROUPS:
            end, name = GROUPS[token]
            return f"open {name} {self.sequence(end, depth + 1)} close {name}"
        if token == "{":
            return f"start group {self.sequence('}', depth + 1)} end group"
        if token in (r"\frac", r"\dfrac", r"\tfrac"):
            top = self.argument(depth, braced=True)
            bottom = self.argument(depth, braced=True)
            return f"start fraction {top} over {bottom} end fraction"
        if token == r"\sqrt":
            label = "square root"
            if self.peek() == "[":
                self.take()
                order = self.sequence("]", depth + 1)
                label = "cube root" if order == "3" else f"root of order {order}"
            return f"{label} of {self.argument(depth, braced=True)} end root"
        if token in SYMBOLS:
            return SYMBOLS[token]
        if re.fullmatch(r"[a-zA-Z]|[0-9]+(?:\.[0-9]+)?", token):
            return token
        raise MathError(f"unsupported or misplaced token {token!r} at token {self.index}")


def speak(expression: str) -> str:
    """Return English text, raising MathError on unsupported input."""
    if len(expression) > 8192:
        raise MathError("expression exceeds 8192 characters")
    text = expression.strip()
    for left, right in WRAPPERS:
        if text.startswith(left):
            if not text.endswith(right) or len(text) < len(left) + len(right):
                raise MathError("unmatched math delimiter")
            text = text[len(left):-len(right)]
            break
    return _Reader(text).sequence(None, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("expression", nargs="?", help="one expression, or use stdin")
    args = parser.parse_args()
    try:
        print(speak(args.expression if args.expression is not None else sys.stdin.read(8193)))
    except MathError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
