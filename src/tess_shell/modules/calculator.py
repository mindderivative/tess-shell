"""A small calculator for the launcher's ``=`` provider (Launcher Extras).

It parses the typed text with a parser of its own: numbers (a ``.`` decimal mark), ``+ - * / % ^``
(``^`` is a power, right to left), parentheses, unary minus and plus, the functions ``sqrt``,
``abs``, ``round``, ``floor``, ``ceil``, ``min`` and ``max``, and the constants ``pi`` and ``e``.
Nothing else is accepted, and the text is never passed to ``eval``, ``exec``, ``compile`` or
anything that runs it: a name that is not listed is a syntax error. The text is at most
:data:`MAX_LENGTH` characters and nested at most :data:`MAX_DEPTH` deep."""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from dataclasses import dataclass

MAX_LENGTH = 200
MAX_DEPTH = 40
MAX_ARGS = 32
NOT_A_NUMBER = "Not a number"

_TOKEN = re.compile(r"\s*(?:(\d+\.?\d*|\.\d+)|([A-Za-z_][A-Za-z_0-9]*)|(.))")

CONSTANTS = {"pi": math.pi, "e": math.e}
FUNCTIONS: dict[str, Callable[..., float]] = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": lambda x: float(round(x)),
    "floor": lambda x: float(math.floor(x)),
    "ceil": lambda x: float(math.ceil(x)),
    "min": min,
    "max": max,
}
ONE_ARGUMENT = {"sqrt", "abs", "round", "floor", "ceil"}


class CalcError(Exception):
    """The text is not an expression this calculator takes."""


@dataclass(frozen=True, slots=True)
class Result:
    """``value`` is ``None`` for an expression that parses but has no number (a division by
    zero, a root of a negative number, an overflow)."""

    value: float | None


def tokens(text: str) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        match = _TOKEN.match(text, pos)
        if match is None or match.end() == pos:
            break
        number, name, other = match.groups()
        pos = match.end()
        if number is not None:
            out.append(("num", number))
        elif name is not None:
            out.append(("name", name))
        elif other is not None and other in "+-*/%^(),":
            out.append(("op", other))
        elif other is not None and other.strip():
            raise CalcError(f"unexpected {other!r}")
    if text[pos:].strip():
        raise CalcError("unexpected text")
    return out


class Parser:
    def __init__(self, items: list[tuple[str, str]]) -> None:
        self.items = items
        self.i = 0
        self.depth = 0

    def peek(self) -> tuple[str, str] | None:
        return self.items[self.i] if self.i < len(self.items) else None

    def take(self, op: str | None = None) -> tuple[str, str]:
        item = self.peek()
        if item is None or (op is not None and item != ("op", op)):
            raise CalcError("syntax")
        self.i += 1
        return item

    def accept(self, *ops: str) -> str | None:
        item = self.peek()
        if item is not None and item[0] == "op" and item[1] in ops:
            self.i += 1
            return item[1]
        return None

    def expression(self) -> float:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError("too deep")
        try:
            value = self.term()
            while (op := self.accept("+", "-")) is not None:
                right = self.term()
                value = value + right if op == "+" else value - right
            return value
        finally:
            self.depth -= 1

    def term(self) -> float:
        value = self.unary()
        while (op := self.accept("*", "/", "%")) is not None:
            right = self.unary()
            if op == "*":
                value *= right
            elif right == 0:
                raise ZeroDivisionError
            elif op == "/":
                value /= right
            else:
                value = math.fmod(value, right)
        return value

    def unary(self) -> float:
        if self.accept("-"):
            return -self.unary()
        if self.accept("+"):
            return self.unary()
        return self.power()

    def power(self) -> float:
        base = self.atom()
        if self.accept("^"):
            exponent = self.unary()  # right to left, and -2^2 is -(2^2)
            if abs(exponent) > 10_000:
                raise OverflowError
            return math.pow(base, exponent)
        return base

    def atom(self) -> float:
        kind, text = self.take()
        if kind == "num":
            return float(text)
        if kind == "name":
            if self.peek() == ("op", "("):
                return self.call(text)
            if text.lower() in CONSTANTS:
                return CONSTANTS[text.lower()]
            raise CalcError(f"unknown name {text!r}")
        if (kind, text) == ("op", "("):
            value = self.expression()
            self.take(")")
            return value
        raise CalcError("syntax")

    def call(self, name: str) -> float:
        function = FUNCTIONS.get(name.lower())
        if function is None:
            raise CalcError(f"unknown function {name!r}")
        self.take("(")
        args = [self.expression()]
        while self.accept(","):
            args.append(self.expression())
            if len(args) > MAX_ARGS:
                raise CalcError("too many arguments")
        self.take(")")
        if name.lower() in ONE_ARGUMENT and len(args) != 1:
            raise CalcError("one argument")
        return function(*args)


def evaluate(text: str) -> Result:
    """The value of ``text``, ``Result(None)`` when it parses but has no number, and
    :class:`CalcError` when it is not an expression of this calculator."""
    if not text.strip() or len(text) > MAX_LENGTH:
        raise CalcError("empty or too long")
    parser = Parser(tokens(text))
    try:
        value = parser.expression()
        if parser.peek() is not None:
            raise CalcError("syntax")
    except ZeroDivisionError, OverflowError, ValueError:
        return Result(None)
    return Result(value if math.isfinite(value) else None)


def show(value: float, digits: int = 12) -> str:
    """``value`` with at most ``digits`` significant digits, no trailing zeros, no ``-0``."""
    digits = min(max(digits, 6), 15)
    text = f"{value:.{digits}g}"
    if "e" not in text and "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text
