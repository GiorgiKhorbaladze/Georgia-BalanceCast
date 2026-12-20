"""Build the published GSE forecast-balance dataset (Phase 1B(b)).

Offline: reads only documents already ingested by `scripts/phase1a_audit.py`. Separate from
the actual-balance dataset, which it never touches. Fails closed (exit 1, nothing written) on:
a year of the verified forecast inventory without exactly one balance file and one approval
order, a KA file that differs from the EN file (GSE publishes one Georgian file under both),
an edition-registry row not backed by the order text, any parser error or poppler mismatch not
exactly matching a reviewed source anomaly, a record-id collision, or a coverage regression
against the committed baseline. Source-consistency findings are published, not blocking.

    python scripts/build_gse_forecast.py [--out DIR] [--baseline FILE] [--bootstrap] [--accept-revision YEAR ...]
"""
from __future__ import annotations

import argparse
from decimal import Decimal
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from balancecast.normalize.forecast import load_editions, observations  # noqa: E402
from balancecast.parsers.gse_forecast import parse_pdf  # noqa: E402
from balancecast.raw_store import RawStore  # noqa: E402
from balancecast.validation.forecast_checks import (check_anomalies, consistency_findings,  # noqa: E402
                                                    explain_with_tokens, quarter_vs_annual, verify_order)
from balancecast.validation.forecast_structure import (compare_coverage, coverage_entry,  # noqa: E402
                                                       structure_problems)
from balancecast.validation.forecast_crosscheck import compare_page, page_lines, text_values  # noqa: E402

ATTRIBUTION = ("Source: Georgian State Electrosystem (GSE), forecast electricity (capacity) balances of Georgia as "
               "published by GSE next to the paired orders of the Minister of Economy and Sustainable Development, "
               "https://www.gse.com.ge (API menu id 66). Values extracted by Georgia BalanceCast; not an official publication. "
               "Original PDFs are not redistributed.")


def order_text(path) -> str:
    return subprocess.run(["pdftotext", str(path), "-"], capture_output=True, text=True, check=True).stdout


def git_head(root: Path) -> str | None:
    try:
        return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except Exception:
        return None


def committed_file(root: Path, ref: str, path: Path) -> bytes | None:
    """Bytes of `path` as committed at `ref`, or None if not retrievable."""
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
        return subprocess.run(["git", "-C", str(root), "show", f"{ref}:{rel}"], capture_output=True,
                              check=True).stdout
    except Exception:
        return None


def baseline_ref(root: Path, baseline: Path) -> str | None:
    """HEAD, if HEAD verifiably holds the baseline coverage byte for byte (so the superseded snapshot, coverage and
    CSVs, stays retrievable from Git); otherwise None, and no revision can be accepted."""
    ref = git_head(root)
    if ref and baseline.exists() and committed_file(root, ref, baseline) == baseline.read_bytes():
        return ref
    return None


def snapshot_refs(root: Path, ref: str | None, folder: Path, prev: dict) -> dict[str, str | None]:
    """Per baseline year: `ref` only if that commit holds `observations_{year}.csv` whose SHA-256 equals the
    recorded `content_sha256` (the superseded snapshot is then provably retrievable); otherwise None, and a revision
    of that year cannot be accepted (QA round 3)."""
    out = {}
    for y, e in prev.items():
        b = committed_file(root, ref, folder / f"observations_{y}.csv") if ref else None
        ok = b is not None and e.get("content_sha256") == hashlib.sha256(b).hexdigest()
        out[y] = ref if ok else None
    return out


def year_csv(records: list[dict], y: int) -> str:
    """The exact published text of `observations_{y}.csv` (its SHA-256 is the edition's content digest)."""
    buf = io.StringIO()
    w = csv.DictWriter(buf, list(records[0]), lineterminator="\n")
    w.writeheader()
    for r in records:
        if r["reference_year"] == y:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    return buf.getvalue()


# Like-for-like rows of the forecast balance page (supply table) and the accepted actual dataset.
# Mapping is by the printed label of each edition; anything else is not compared.
COMPARE = {
    "gen.total": ({"სულ გამომუშავება"}, "Total Generation"),
    "gen.thermal.total": ({"თბოსადგურები", "თბოელექტროსადგურები"}, "Thermal Power Plants"),
    "gen.hydro.total": ({"ჰიდროსადგურები", "ჰიდროელექტროსადგურები"}, "Hydro Power Plants"),
}


def compare_with_actuals(records: list[dict], actual_csv: Path) -> list[dict]:
    """Forecast (annual balance page, supply table) minus actual, per month and year, in MWh.

    Descriptive only: `prospective_scoring_eligible` is carried from the edition registry and is false
    for every edition so far (revised editions; 2026 approved after the period start)."""
    act = {}
    with open(actual_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            act[(int(r["reference_year"]), r["qualified_label"], r["reference_month"] or "total")] = r
    out = []
    for r in records:
        if r["page_kind"] != "balance" or r["page_period"] != "year" or r["section_id"] != "supply":
            continue
        ind = next((k for k, (labels, _) in COMPARE.items() if r["original_label"] in labels), None)
        if ind is None:
            continue
        col = "total" if r["column"] == "total" else str(int(r["column"]))
        a = act.get((r["reference_year"], COMPARE[ind][1], col))
        f_mwh = r["value_mwh"]
        a_mwh = a["value_mwh"] if a and a["value_mwh"] != "" else None
        basis = "no_actual" if a is None else ("actual_year_to_date" if a["period_type"] == "year_to_date" else "same_period")
        if a is not None and "month_not_covered_by_edition" in a["quality_flags"]:
            basis, a_mwh = "actual_not_yet_published", None
        out.append({"reference_year": r["reference_year"], "indicator_id": ind, "period": col,
                    "forecast_label": r["original_label"], "actual_label": COMPARE[ind][1],
                    "forecast_edition_id": r["forecast_edition_id"], "edition_class": r["edition_class"],
                    "prospective_scoring_eligible": r["prospective_scoring_eligible"],
                    "forecast_mwh": f_mwh, "actual_mwh": a_mwh, "comparison_basis": basis,
                    "forecast_minus_actual_mwh": (f_mwh - Decimal(a_mwh)) if (f_mwh is not None and a_mwh is not None
                                                                              and basis == "same_period") else None,
                    "forecast_record_id": r["record_id"], "actual_record_id": a["record_id"] if a else None})
    return out


def build(root: Path, out: Path, accept: set[int], evidence_path: Path | None, baseline: Path, bootstrap: bool) -> int:
    store = RawStore(root / "data" / "raw", root / "data" / "manifests" / "source_documents.json")
    docs = store.manifest["documents"]
    inv = json.loads((root / "data" / "manifests" / "expected_inventory.json").read_text())["gse_forecast_en"]
    editions = load_editions(root / "data" / "registry" / "gse_forecast_editions.csv")
    areg = json.loads((root / "data" / "registry" / "gse_forecast_source_anomalies.json").read_text())
    anomalies, page_notes = areg["anomalies"], areg.get("reviewed_page_notes", [])
    problems, records, findings, coverage, evidence = [], [], [], {}, []

    balances: dict[int, list[str]] = {}
    for k, v in docs.items():
        m = v["current_meta"]
        if k.startswith("gse:forecast_balance:en:") and m.get("doc_kind") == "forecast_annual":
            balances.setdefault(m["reference_year"], []).append(k)
    for y in range(inv["first"], inv["last"] + 1):
        if y not in balances:
            problems.append({"year": y, "problem": "inventory:forecast_year_missing"})
    for y in sorted(balances):
        if y < inv["first"]:
            problems.append({"year": y, "problem": "inventory:year_before_baseline"})
        if len(balances[y]) != 1:
            problems.append({"year": y, "problem": "inventory:duplicate_balance_file", "keys": balances[y]})
            continue
        if y not in editions:
            problems.append({"year": y, "problem": "edition_registry:missing_year"})
            continue
        ed = editions[y]
        key = balances[y][0]
        rec = docs[key]
        if rec["current_meta"]["file_id"] != ed["balance_file_id"]:
            problems.append({"year": y, "problem": "edition_registry:balance_file_id_mismatch"})
            continue
        okey = f"gse:forecast_balance:en:{ed['order_file_id']}"
        orec = docs.get(okey)
        if orec is None or orec["current_meta"].get("doc_kind") != "ministerial_order":
            problems.append({"year": y, "problem": "edition_registry:order_missing", "key": okey})
            continue
        v, ov = rec["versions"][-1], orec["versions"][-1]
        for k_en, r_en in ((key, rec), (okey, orec)):
            ka = docs.get(k_en.replace(":en:", ":ka:"))
            if ka is None or ka["versions"][-1]["sha256"] != r_en["versions"][-1]["sha256"]:
                problems.append({"year": y, "problem": "inventory:ka_file_differs_or_missing", "key": k_en})
        path, opath = store.cached_path(v["sha256"], "pdf"), store.cached_path(ov["sha256"], "pdf")
        if path is None or opath is None:
            problems.append({"year": y, "problem": "raw_not_cached"})
            continue
        for msg in verify_order(y, ed, order_text(opath), orec["current_meta"].get("title", "")):
            problems.append({"year": y, "problem": "edition_registry:order_text", "detail": msg})
        try:
            p = parse_pdf(path, y)
        except Exception as e:  # structure errors fail the year
            problems.append({"year": y, "problem": f"parse:{type(e).__name__}", "detail": str(e)})
            continue
        xpages = {}
        for pg in p.pages:
            vals = [c.raw for c in sorted((c for c in p.cells if c.page == pg.page and c.status == "value"),
                                          key=lambda c: (c.table_no, c.row_no, c.x))]
            lines = page_lines(path, pg.page)
            x = compare_page(vals, lines, pg.page)
            a = next((a for a in anomalies if a["sha256"] == v["sha256"] and a["page"] == pg.page), None)
            if not x["ok"] and a is not None:
                x["explained_by_anomaly"] = explain_with_tokens(vals, text_values(lines, pg.page), a["tokens"])
            xpages[pg.page] = x
        probs, accepted = check_anomalies(y, v["sha256"], p.issues, xpages, anomalies)
        problems += probs
        sprobs, page_findings = structure_problems(p, v["sha256"], page_notes)
        problems += sprobs
        fnd = consistency_findings(p) + page_findings
        by_cell = {}
        for f in fnd:
            if "row_no" in f:
                by_cell.setdefault((f["page"], f["table_no"], f["row_no"], f["column"]), []).append(
                    f"source_check:{f['check']}:{f['status']}")
        # every quarterly energy cell carries its comparison with the annual page (equal, differs, ...)
        for key, (status, _) in quarter_vs_annual(p).items():
            by_cell.setdefault(key, []).append(f"quarter_vs_annual:{status}")
        stale = {f["page"] for f in page_findings if f["check"] == "page_year_inconsistent"}
        for c in p.cells:
            if c.page in stale:
                by_cell.setdefault((c.page, c.table_no, c.row_no, c.column), []).append(
                    "source_check:page_year_inconsistent")
        findings += [{"reference_year": y, **f} for f in fnd]
        doc = {"file_id": ed["balance_file_id"], "url": rec["current_url"], "sha256": v["sha256"],
               "source_version": len(rec["versions"]), "retrieved_at": v["first_seen"]}
        records += observations(p, doc, ed, by_cell)
        coverage[str(y)] = coverage_entry(p, ed, v["sha256"], ov["sha256"])
        evidence.append({"year": y, "pages": len(p.pages), "cells": len(p.cells),
                         "cross_extractor": {"pages_ok": sum(x["ok"] for x in xpages.values()),
                                             "pages_explained_by_reviewed_anomaly": sorted(
                                                 pg for pg, x in xpages.items() if not x["ok"] and pg in accepted),
                                             "values_compared": sum(x["parser_values"] for x in xpages.values())},
                         "issues": dict(Counter(f"{i.severity}:{i.code}" for i in p.issues)),
                         "source_findings": dict(Counter(f"{f['check']}:{f.get('status', 'differs')}" for f in fnd))})
    ids = [r["record_id"] for r in records]
    if len(ids) != len(set(ids)):
        problems.append({"problem": "record_id_collision"})
    # content digest: every cell's identity, raw and canonical value, unit, status, flags and provenance, so an
    # unchanged source file must give byte-identical published records (QA round 2)
    texts = {y: year_csv(records, y) for y in sorted({r["reference_year"] for r in records})}
    for y, txt in texts.items():
        coverage[str(y)]["content_sha256"] = hashlib.sha256(txt.encode("utf-8")).hexdigest()
    if baseline.exists():
        prev = json.loads(baseline.read_text())["years"]
        ref = baseline_ref(root, baseline)
        for y, e in prev.items():
            if "content_sha256" not in e:
                # one-time migration: the digest of the reviewed, committed CSV at the verified baseline commit,
                # never of the rebuilt output
                b = committed_file(root, ref, baseline.parent / f"observations_{y}.csv") if ref else None
                if b is None:
                    problems.append({"year": int(y), "problem": "coverage:content_baseline_unavailable"})
                else:
                    e["content_sha256"] = hashlib.sha256(b).hexdigest()
        problems += compare_coverage(prev, coverage, accept, snapshot_refs(root, ref, baseline.parent, prev),
                                     __import__("datetime").date.today().isoformat())
    elif not bootstrap:
        problems.append({"problem": "coverage:baseline_missing", "path": str(baseline)})
    if problems:
        print(json.dumps({"status": "FAIL", "n_problems": len(problems), "problems": problems[:40]},
                         ensure_ascii=False, indent=1, default=str))
        return 1
    # write everything to a staging directory first; the accepted outputs are replaced only once all files exist
    final, out = out, out.parent / (out.name + ".staging")
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    for y, txt in texts.items():  # one file per edition year (review size)
        (out / f"observations_{y}.csv").write_bytes(txt.encode("utf-8"))
    comp = compare_with_actuals(records, root / "data" / "published" / "gse_actual_balance" / "observations.csv")
    with open(out / "forecast_vs_actual.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, list(comp[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(comp)
    cols = ["reference_year", "check", "status", "page", "table_no", "row_no", "column", "label", "months_sum", "total",
            "diff", "annual", "quarter", "annual_page", "annual_row_no"]
    with open(out / "source_consistency_findings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols, lineterminator="\n")
        w.writeheader()
        for r in findings:
            w.writerow({k: ("" if r.get(k) is None else r[k]) for k in cols})
    (out / "coverage.json").write_text(json.dumps({"dataset": "gse_forecast_balance", "attribution": ATTRIBUTION,
                                                   "years": coverage}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    final.mkdir(parents=True, exist_ok=True)
    staged = {f.name for f in out.iterdir()}
    for old in final.glob("observations_*.csv"):
        if old.name not in staged:
            old.unlink()
    for name in sorted(staged):
        os.replace(out / name, final / name)
    out.rmdir()
    if evidence_path:
        evidence_path.write_text(json.dumps({"parser_version": records[0]["parser_version"], "years": evidence},
                                            ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"status": "PASS", "records": len(records), "years": len(coverage),
                      "cell_status": Counter(r["cell_status"] for r in records),
                      "measures": Counter(r["measure"] for r in records),
                      "source_findings": Counter(f"{f['check']}:{f.get('status', 'differs')}" for f in findings)},
                     default=str, ensure_ascii=False))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "published" / "gse_forecast_balance")
    ap.add_argument("--baseline", type=Path, default=ROOT / "data" / "published" / "gse_forecast_balance" / "coverage.json")
    ap.add_argument("--bootstrap", action="store_true")
    ap.add_argument("--accept-revision", type=int, nargs="*", default=[])
    a = ap.parse_args(argv)
    return build(ROOT, a.out, set(a.accept_revision), ROOT / "docs" / "evidence" / "phase1b_b_build.json",
                 a.baseline, a.bootstrap)


if __name__ == "__main__":
    sys.exit(main())
