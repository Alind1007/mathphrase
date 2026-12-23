"""The one exception users need to know about."""

from __future__ import annotations


class MathError(ValueError):
    """Unsupported or malformed input, with a zero-based source character offset."""

    def __init__(self, message: str, position: int = 0, expression: str = "", hint: str = ""):
        self.message = message
        self.position = position
        self.hint = hint
        self.line = expression.count("\n", 0, position) + 1
        self.column = position - expression.rfind("\n", 0, position)
        tail = f"; {hint}" if hint else ""
        super().__init__(f"{message} (line {self.line}, column {self.column}){tail}")

    def as_dict(self) -> dict[str, object]:
        """Return a serializable diagnostic (position is a Unicode code-point offset)."""
        result: dict[str, object] = {
            "message": self.message,
            "position": self.position,
            "line": self.line,
            "column": self.column,
        }
        if self.hint:
            result["hint"] = self.hint
        return result
