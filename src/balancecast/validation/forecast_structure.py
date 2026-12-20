"""Intrinsic completeness and coverage history of a parsed GSE forecast edition (Phase 1B(b), QA round 1).

These checks always run; `--accept-revision` never bypasses them.
"""
from __future__ import annotations

from collections import Counter

KINDS = ("balance", "plants", "small_hpp", "consumers")
PERIODS = ("year", "q1", "q2", "q3", "q4")
QUARTER_MONTHS = {"q1": (1, 2, 3), "q2": (4, 5, 6), "q3": (7, 8, 9), "q4": (10, 11, 12)}


def expected_columns(period: str) -> set[str]:
    if period == "year":
        return {f"{m:02d}" for m in range(1, 13)} | {"total"}
    return {f"{m:02d}:{k}" for m in QUARTER_MONTHS[period] for k in ("energy", "min", "max")}


def structure_problems(p, sha: str, reviewed: list[dict]) -> tuple[list[dict], list[dict]]:
    """Returns (problems, page_findings).

    * exactly one page per page kind × period (4 × 5);
    * every row has the complete column set of its page (blank cells included);
    * every non-error parser note (empty page, label-only row) must be a reviewed, SHA-bound entry, and every
      reviewed entry must be observed;
    * a stale title year is published as a page-level finding (not blocking)."""
    y = p.year
    problems, findings = [], []
    combos = Counter((pg.page_kind, pg.period) for pg in p.pages)
    for k in KINDS:
        for per in PERIODS:
            if combos[(k, per)] != 1:
                problems.append({"year": y, "problem": "structure:page_kind_period_count", "kind": k,
                                 "period": per, "count": combos[(k, per)]})
    for extra in set(combos) - {(k, per) for k in KINDS for per in PERIODS}:
        problems.append({"year": y, "problem": "structure:unexpected_page_kind_period", "combo": list(extra)})
    period_of = {pg.page: pg.period for pg in p.pages}
    rows: dict[tuple, set] = {}
    for c in p.cells:
        cols = rows.setdefault((c.page, c.table_no, c.row_no), set())
        if c.column in cols:
            problems.append({"year": y, "problem": "structure:duplicate_cell", "page": c.page, "table_no": c.table_no,
                             "row_no": c.row_no, "column": c.column})
        cols.add(c.column)
    for pg in p.pages:
        if not any(c.page == pg.page for c in p.cells):
            problems.append({"year": y, "problem": "structure:page_without_cells", "page": pg.page})
    for (page, t, r), cols in rows.items():
        exp = expected_columns(period_of[page])
        if cols != exp:
            problems.append({"year": y, "problem": "structure:incomplete_row", "page": page, "table_no": t,
                             "row_no": r, "missing": sorted(exp - cols), "unexpected": sorted(cols - exp)})
    mine = [r for r in reviewed if r["sha256"] == sha]
    for r in reviewed:
        if r["reference_year"] == y and r["sha256"] != sha:
            problems.append({"year": y, "problem": "page_note_registry_sha_mismatch", "page": r["page"]})
    seen = set()
    for i in p.issues:
        if i.severity == "error":
            continue
        if i.code == "page_year_inconsistent":
            findings.append({"check": "page_year_inconsistent", "status": "differs", "page": i.page,
                             "label": i.message})
            continue
        hit = next((r for r in mine if r["page"] == i.page and r["code"] == i.code
                    and r["text"] == i.message), None)
        if hit is None:
            problems.append({"year": y, "problem": "unreviewed_page_note", "page": i.page, "code": i.code,
                             "text": i.message})
        else:
            seen.add((hit["page"], hit["code"]))
            findings.append({"check": i.code, "status": "reviewed_excluded", "page": i.page,
                             "label": i.message})
    for r in mine:
        if (r["page"], r["code"]) not in seen:
            problems.append({"year": y, "problem": "page_note_not_observed", "page": r["page"], "code": r["code"]})
    return problems, findings


def coverage_entry(p, ed: dict, sha: str, order_sha: str) -> dict:
    """Per page: kind, period, ordered printed rows (repeated labels kept) and cell counts by status."""
    pages = {}
    for pg in p.pages:
        pages[str(pg.page)] = {"kind": pg.page_kind, "period": pg.period, "rows": [], "cells": {}}
    seen = set()
    for c in sorted(p.cells, key=lambda c: (c.page, c.table_no, c.row_no)):
        e = pages[str(c.page)]
        e["cells"][c.status] = e["cells"].get(c.status, 0) + 1
        key = (c.page, c.table_no, c.row_no)
        if key not in seen:
            seen.add(key)
            e["rows"].append([c.table_no, c.printed_no or "", c.label])
    return {"file_id": ed["balance_file_id"], "sha256": sha, "order_file_id": ed["order_file_id"],
            "order_sha256": order_sha, "order_no": ed["order_no"], "order_date": ed["order_date"],
            "edition_class": ed["edition_class"], "parser_version": p.parser_version,
            "cells": dict(sorted(Counter(c.status for c in p.cells).items())), "pages": pages}


def _core(e: dict) -> dict:
    return {k: v for k, v in e.items() if k not in ("previous_revisions", "parser_version")}


def compare_coverage(prev: dict, new: dict, accept: set[int], git_ref, today: str) -> list[dict]:
    """`git_ref` must be a commit that verifiably holds the previous baseline (coverage and CSVs); without it no
    revision is accepted, because the superseded snapshot would not be retrievable (QA round 2)."""
    """Against the committed baseline: no year disappears; an unchanged file must give the identical entry; a
    changed file or changed output needs `--accept-revision YEAR`, which keeps the previous entry (and the Git
    commit holding its data) under `previous_revisions`. Mutates `new` to carry the history forward."""
    out = []
    refs = git_ref if isinstance(git_ref, dict) else {y: git_ref for y in prev}   # per year, verified by the caller
    for y, p in prev.items():
        n = new.get(y)
        if n is None:
            out.append({"year": int(y), "problem": "coverage:year_missing"})
            continue
        history = list(p.get("previous_revisions", []))
        if _core(p) != _core(n):
            if int(y) not in accept:
                changed = sorted(k for k in set(_core(p)) | set(_core(n)) if _core(p).get(k) != _core(n).get(k))
                kind = "coverage:file_changed" if p.get("sha256") != n.get("sha256") or \
                    p.get("order_sha256") != n.get("order_sha256") else "coverage:same_file_output_changed"
                out.append({"year": int(y), "problem": kind, "fields": changed})
            elif not refs.get(y):
                out.append({"year": int(y), "problem": "coverage:revision_without_retrievable_baseline"})
            else:
                history.append({**_core(p), "parser_version": p.get("parser_version"), "superseded_on": today,
                                "previous_data_git_ref": refs[y]})
        if history:
            n["previous_revisions"] = history
    return out
