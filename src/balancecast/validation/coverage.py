"""Coverage monotonicity against the last accepted published snapshot.

Never accept silently: fewer months for a year, a year that disappears, fewer
rows, or a changed source document for a year that was already complete.
A changed document for a complete year is a revision and needs an explicit
`--accept-revision YEAR` after review.
"""
from __future__ import annotations


def compare_coverage(prev: dict, new: dict, accept_revision: set[int] | frozenset = frozenset()) -> list[dict]:
    out = []
    for y, p in prev.items():
        n = new.get(y)
        if n is None:
            out.append({"year": int(y), "problem": "coverage:year_missing"})
            continue
        if not set(p["months"]) <= set(n["months"]):
            out.append({"year": int(y), "problem": "coverage:months_regressed", "before": p["months"],
                        "after": n["months"]})
        if n["rows"] < p["rows"]:
            out.append({"year": int(y), "problem": "coverage:rows_regressed", "before": p["rows"], "after": n["rows"]})
        if p["sha256"] != n["sha256"] and len(p["months"]) == 12 and int(y) not in accept_revision:
            out.append({"year": int(y), "problem": "coverage:complete_year_revised", "before": p["sha256"],
                        "after": n["sha256"]})
    return out
