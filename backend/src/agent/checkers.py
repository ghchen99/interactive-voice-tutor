"""Deterministic answer checkers.

The model receives verdicts from these checkers instead of comparing strings
itself. Every checker returns a `Verdict`; `unchecked` means no deterministic
check applies and the tutor must judge the answer.
"""

from __future__ import annotations

import difflib
import math
import re
from dataclasses import dataclass
from typing import Literal

import sympy
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

Status = Literal["correct", "incorrect", "partial", "unanswered", "unchecked"]
CheckerName = Literal["exact", "numeric", "algebra", "open"]


@dataclass(frozen=True)
class Verdict:
    status: Status
    detail: str = ""

    def text(self) -> str:
        return f"{self.status} ({self.detail})" if self.detail else self.status


UNANSWERED = Verdict("unanswered")


def normalize(text: str) -> str:
    text = re.sub(r"[^\w\s.+\-/^=()]", "", text.casefold())
    return re.sub(r"\s+", " ", text).strip(" .")


def check_exact(student: str, expected: str) -> Verdict:
    """Case- and punctuation-insensitive match. `expected` may list alternatives with '|'."""
    if not student.strip():
        return UNANSWERED
    answer = normalize(student)
    options = [normalize(option) for option in expected.split("|") if option.strip()]
    if answer in options:
        return Verdict("correct")
    if any(difflib.SequenceMatcher(None, answer, option).ratio() >= 0.85 for option in options):
        return Verdict("partial", "close, check the spelling")
    return Verdict("incorrect")


_NUMBER = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?", re.IGNORECASE)


def parse_number(text: str) -> float | None:
    match = _NUMBER.search(text.replace(",", ""))
    return float(match.group()) if match else None


def check_numeric(student: str, expected: str, rel_tol: float = 0.01) -> Verdict:
    """Compare the first number in each string, within a relative tolerance (default 1%)."""
    if not student.strip():
        return UNANSWERED
    value, target = parse_number(student), parse_number(expected)
    if target is None:
        return Verdict("unchecked", "expected answer is not a number")
    if value is None:
        return Verdict("incorrect", "no number given")
    if math.isclose(value, target, rel_tol=rel_tol, abs_tol=1e-9):
        return Verdict("correct")
    return Verdict("incorrect", f"{value:g} is not within {rel_tol:.0%}")


# Student input reaches sympy, whose parser evaluates Python, so the input is
# restricted to maths characters, known function names and single-letter
# variables, and the parser gets no builtins.
_SAFE_CHARS = re.compile(r"^[0-9a-zA-Z\s+\-*/^().=,]*$")
_FUNCTIONS = {
    "sqrt": sympy.sqrt,
    "sin": sympy.sin,
    "cos": sympy.cos,
    "tan": sympy.tan,
    "log": sympy.log,
    "ln": sympy.log,
    "exp": sympy.exp,
    "abs": sympy.Abs,
    "pi": sympy.pi,
}
_GLOBALS = {
    "__builtins__": {},
    "Symbol": sympy.Symbol,
    "Integer": sympy.Integer,
    "Float": sympy.Float,
    "Rational": sympy.Rational,
    **_FUNCTIONS,
}
_TRANSFORMS = (*standard_transformations, implicit_multiplication_application, convert_xor)

MathValue = sympy.Expr | tuple[sympy.Expr, sympy.Expr]


def parse_math(text: str) -> MathValue:
    """Parse an expression, or an equation as a (lhs, rhs) tuple."""
    text = text.strip().replace("×", "*").replace("÷", "/").replace("−", "-").replace("²", "^2")
    if not text or len(text) > 200 or not _SAFE_CHARS.match(text):
        raise ValueError(f"'{text}' is not plain maths")
    for word in re.findall(r"[A-Za-z]+", text):
        if len(word) > 1 and word.lower() not in _FUNCTIONS:
            raise ValueError(f"unknown name '{word}'")
    sides = text.split("=")
    if len(sides) > 2:
        raise ValueError("more than one '='")
    try:
        parsed = [
            parse_expr(side.lower(), local_dict={}, global_dict=dict(_GLOBALS), transformations=_TRANSFORMS)
            for side in sides
        ]
    except Exception as exc:  # sympy raises many error types for bad syntax
        raise ValueError(f"could not read '{text}'") from exc
    return (parsed[0], parsed[1]) if len(parsed) == 2 else parsed[0]


def _value_of(parsed: MathValue) -> MathValue:
    """Treat 'x = 5' as the value 5 when compared with a plain expression."""
    if isinstance(parsed, tuple) and isinstance(parsed[0], sympy.Symbol):
        return parsed[1]
    return parsed


def math_equivalent(a: MathValue, b: MathValue) -> bool:
    if isinstance(a, tuple) != isinstance(b, tuple):
        a, b = _value_of(a), _value_of(b)
    if not isinstance(a, tuple) and not isinstance(b, tuple):
        return sympy.simplify(a - b) == 0
    if not (isinstance(a, tuple) and isinstance(b, tuple)):
        return False
    da, db = sympy.simplify(a[0] - a[1]), sympy.simplify(b[0] - b[1])
    if da == 0 or db == 0:
        return da == db
    ratio = sympy.simplify(da / db)
    if not ratio.free_symbols and ratio != 0 and ratio.is_finite:
        return True
    symbols = da.free_symbols | db.free_symbols
    if len(symbols) == 1:
        symbol = symbols.pop()
        return sympy.solveset(da, symbol, sympy.S.Reals) == sympy.solveset(db, symbol, sympy.S.Reals)
    return False


def check_algebra(student: str, expected: str) -> Verdict:
    """Algebraic equivalence, e.g. '2(x+1)' matches '2x + 2' and 'x = 5' matches '5'."""
    if not student.strip():
        return UNANSWERED
    try:
        target = parse_math(expected)
    except ValueError:
        return Verdict("unchecked", "expected answer is not plain maths")
    try:
        answer = parse_math(student)
    except ValueError as exc:
        return Verdict("unchecked", str(exc))
    return Verdict("correct") if math_equivalent(answer, target) else Verdict("incorrect", "not equivalent")


def check(checker: CheckerName, student: str, expected: str) -> Verdict:
    if checker == "numeric":
        return check_numeric(student, expected)
    if checker == "algebra":
        return check_algebra(student, expected)
    if checker == "open":
        return Verdict("unchecked", "open answer, judge it yourself") if student.strip() else UNANSWERED
    return check_exact(student, expected)


def check_steps(start: str, lines: list[str]) -> list[Verdict]:
    """Check each working line is equivalent to the last readable line, starting from `start`."""
    previous = parse_math(start)
    verdicts = []
    for line in lines:
        try:
            current = parse_math(line)
        except ValueError as exc:
            verdicts.append(Verdict("unchecked", str(exc)))
            continue
        if math_equivalent(current, previous):
            verdicts.append(Verdict("correct", "equivalent to the previous step"))
            previous = current
        else:
            verdicts.append(Verdict("incorrect", "not equivalent to the previous step, the error is here"))
    return verdicts


def check_order(student: list[str], expected: list[str]) -> dict[str, Verdict]:
    """Per-item verdicts for an ordering task, keyed by item text."""
    if not student:
        return {}
    position = {item: index for index, item in enumerate(expected)}
    return {
        item: Verdict("correct") if position.get(item) == index else Verdict("incorrect", f"belongs at position {position.get(item, -1) + 1}")
        for index, item in enumerate(student)
    }
