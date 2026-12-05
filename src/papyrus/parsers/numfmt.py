"""Render a number the way an Excel number format displays it.

Pure and deliberately small: it understands thousands separators, fixed
decimals, literal prefixes and suffixes (`"$"`, `[$€-x]`, `"kr"`) and the
positive;negative;zero sections. Anything else — scientific, fractions,
conditions, colours, text — returns None so the caller falls back to its
plain rendering instead of guessing.
"""

from __future__ import annotations

import math
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext

_LITERAL_CHARS = set("$-+() €£¥₹")
_DIGIT_CHARS = set("#0,.")


def _sections(fmt: str) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    quoted = False
    for ch in fmt:
        if ch == '"':
            quoted = not quoted
        if ch == ";" and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(ch)
    parts.append("".join(current))
    return parts


def _parse(section: str) -> tuple[str, str, str] | None:
    """Split one section into (prefix, number pattern, suffix)."""
    prefix: list[str] = []
    pattern: list[str] = []
    suffix: list[str] = []
    i = 0
    n = len(section)
    while i < n:
        ch = section[i]
        if ch == '"':
            end = section.find('"', i + 1)
            if end < 0:
                return None
            literal = section[i + 1 : end]
            i = end
        elif ch == "\\" and i + 1 < n:
            literal = section[i + 1]
            i += 1
        elif ch == "_" and i + 1 < n:
            literal = ""
            i += 1
        elif ch == "[":
            end = section.find("]", i)
            body = section[i + 1 : end] if end > 0 else ""
            if end < 0 or not body.startswith("$"):
                return None  # [Red], [>100], [h] ...
            literal = body[1:].split("-", 1)[0]
            i = end
        elif ch in _DIGIT_CHARS:
            if suffix:
                return None  # a second number run
            pattern.append(ch)
            i += 1
            continue
        elif ch in _LITERAL_CHARS:
            literal = ch
        else:
            return None  # e, /, %, ?, @, *, letters, anything unknown
        (suffix if pattern else prefix).append(literal)
        i += 1
    text = "".join(pattern)
    integer, _, decimal = text.partition(".")
    if "0" not in text or "#" in decimal or "." in decimal or "," in decimal:
        return None
    if integer.endswith(",") or integer.startswith(","):
        return None  # trailing comma scales by 1000
    return "".join(prefix), text, "".join(suffix)


def format_number(value: float, fmt: str) -> str | None:
    """Return the displayed text for `value` under `fmt`, or None if unsure."""
    if not fmt or fmt.lower() in {"general", "@"} or (isinstance(value, float) and not math.isfinite(value)):
        return None
    sections = _sections(fmt)
    if len(sections) > 3:
        return None
    if value < 0 and len(sections) >= 2:
        chosen, negative = sections[1], False
    elif value == 0 and len(sections) == 3:
        chosen, negative = sections[2], False
    else:
        chosen, negative = sections[0], value < 0
    parsed = _parse(chosen)
    if parsed is None:
        return None
    prefix, pattern, suffix = parsed
    integer, _, decimal = pattern.partition(".")
    decimals = len(decimal)
    # Excel rounds half away from zero on the decimal value, not the binary one.
    try:
        with localcontext() as ctx:
            ctx.prec = max(28, len(repr(abs(value))) + decimals + 330)
            magnitude = Decimal(repr(abs(value))).quantize(
                Decimal(1).scaleb(-decimals), rounding=ROUND_HALF_UP
            )
            text = f"{magnitude:,.{decimals}f}" if "," in integer else f"{magnitude:.{decimals}f}"
    except (InvalidOperation, ValueError, OverflowError):
        return None
    whole, dot, frac = text.partition(".")
    minimum = integer.count("0")
    if len(whole.replace(",", "")) < minimum:
        whole = whole.replace(",", "").zfill(minimum)
    if negative and not any(c in "123456789" for c in text):
        negative = False
    return f"{'-' if negative else ''}{prefix}{whole}{dot}{frac}{suffix}"
