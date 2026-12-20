"""Decode Georgian text rendered with legacy (AcadNusx-style) Latin-mapped fonts.

Parts of GSE Georgian-language PDFs (headers, month names) extract as Latin
letters, e.g. "saqarTvelos eleqtroenergiis balansi". The mapping below is the
standard AcadNusx layout. It is applied ONLY to tokens that the caller has
identified as legacy-encoded; Unicode Georgian text is left untouched.
"""
from __future__ import annotations

ACADNUSX = {
    "a": "ა", "b": "ბ", "g": "გ", "d": "დ", "e": "ე", "v": "ვ", "z": "ზ", "T": "თ",
    "i": "ი", "k": "კ", "l": "ლ", "m": "მ", "n": "ნ", "o": "ო", "p": "პ", "J": "ჟ",
    "r": "რ", "s": "ს", "t": "ტ", "u": "უ", "f": "ფ", "q": "ქ", "R": "ღ", "y": "ყ",
    "S": "შ", "C": "ჩ", "c": "ც", "Z": "ძ", "w": "წ", "W": "ჭ", "x": "ხ", "j": "ჯ",
    "h": "ჰ",
}


def decode_acadnusx(text: str) -> str:
    return "".join(ACADNUSX.get(ch, ch) for ch in text)


def has_unicode_georgian(text: str) -> bool:
    return any("\u10a0" <= ch <= "\u10ff" for ch in text)
