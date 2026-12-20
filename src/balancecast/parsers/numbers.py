"""Number parsing for GSE/ESCO publications.

Observed conventions (verified on real documents, see docs/DATA_SOURCES.md):
* GSE actual balances 1995-2014 and some later years: dot decimal ("7073.00").
* GSE actual balances 2015, 2020-2026: comma decimal, space thousands ("1 102,67").
* ESCO energobalans: dot decimal, space thousands ("1 363.608").
An empty cell is NOT zero: it is returned as None and the caller records it as "blank".
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_ALLOWED = re.compile(r"^[+\-\u2212]?[\d\s\u00a0.,]+$")


def parse_number(token: str | None) -> Decimal | None:
    """Parse a published numeric token into Decimal, preserving source precision.

    Returns None for blank tokens. Raises ValueError for non-numeric text so
    that the caller can record a failed extraction instead of guessing.
    """
    if token is None:
        return None
    s = token.strip().replace("\u00a0", " ")
    if s == "" or s in {"-", "–"}:
        return None
    if not _ALLOWED.match(s):
        raise ValueError(f"not a number: {token!r}")
    s = s.replace("\u2212", "-").replace(" ", "")
    has_c, has_d = "," in s, "." in s
    if has_c and has_d:
        # the right-most separator is the decimal separator
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif has_c:
        if s.count(",") > 1:
            raise ValueError(f"ambiguous separators: {token!r}")
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        raise ValueError(f"ambiguous separators: {token!r}")
    try:
        return Decimal(s)
    except InvalidOperation as exc:  # pragma: no cover - guarded by regex
        raise ValueError(f"not a number: {token!r}") from exc


def decimals(d: Decimal) -> int:
    """Number of published decimal places (used for rounding tolerances)."""
    exp = d.as_tuple().exponent
    return -exp if isinstance(exp, int) and exp < 0 else 0
