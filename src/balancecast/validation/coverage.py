"""Coverage monotonicity against the last accepted published snapshot (D-017, QA 1B(a) P1-B).

Compared per year: months, the ordered inventory of qualified row labels (incl. `[n]`
repeat qualifiers), the EN and KA source hashes and KA availability. Never accepted
silently: a missing year, fewer months, any previously published row label missing
(also when the count is unchanged), a changed EN or KA file of a completed year, a
change of KA availability, or a new row in a completed year. Such changes need an explicit
`--accept-revision YEAR`; the previous accepted entry is then kept under `previous_revisions`
and the previous dataset remains retrievable from Git history.
"""
from __future__ import annotations

FULL = [f"{m:02d}" for m in range(1, 13)]


def compare_coverage(prev: dict, new: dict, accept_revision=frozenset()) -> list[dict]:
    out = []
    for y, p in prev.items():
        n = new.get(y)
        if n is None:
            out.append({"year": int(y), "problem": "coverage:year_missing"})
            continue
        if not set(p["months"]) <= set(n["months"]):
            out.append({"year": int(y), "problem": "coverage:months_regressed", "before": p["months"],
                        "after": n["months"]})
        accepted = int(y) in accept_revision
        if "row_labels" in p:
            missing = [r for r in p["row_labels"] if r not in n["row_labels"]]
            added = [r for r in n["row_labels"] if r not in p["row_labels"]]
        else:  # baseline written before row inventories were recorded (PR #4 HEAD d72849e): counts only
            missing = [f"<{p['rows'] - n['rows']} row(s)>"] if n["rows"] < p["rows"] else []
            added = [f"<{n['rows'] - p['rows']} row(s)>"] if n["rows"] > p["rows"] else []
        complete = p["months"] == FULL
        if missing and not accepted:
            out.append({"year": int(y), "problem": "coverage:rows_missing", "rows": missing})
        if not accepted:
            if complete and added:
                out.append({"year": int(y), "problem": "coverage:complete_year_rows_added", "rows": added})
            if complete and p["sha256"] != n["sha256"]:
                out.append({"year": int(y), "problem": "coverage:complete_year_revised", "edition": "en",
                            "before": p["sha256"], "after": n["sha256"]})
            if complete and p.get("ka_sha256") != n.get("ka_sha256"):
                out.append({"year": int(y), "problem": "coverage:complete_year_revised", "edition": "ka",
                            "before": p.get("ka_sha256"), "after": n.get("ka_sha256")})
            if p.get("pairing") != n.get("pairing"):
                out.append({"year": int(y), "problem": "coverage:ka_availability_changed",
                            "before": p.get("pairing"), "after": n.get("pairing")})
    return out


def carry_history(prev: dict, new: dict, accept_revision) -> None:
    """Keep the previous accepted entry of each explicitly accepted revised year."""
    for y, n in new.items():
        p = prev.get(y)
        if p is None:
            continue
        hist = list(p.get("previous_revisions", []))
        changed = any(p.get(k) != n.get(k) for k in ("sha256", "ka_sha256", "row_labels", "pairing"))
        if int(y) in accept_revision and changed:
            hist.append({k: v for k, v in p.items() if k != "previous_revisions"})
        if hist:
            n["previous_revisions"] = hist
