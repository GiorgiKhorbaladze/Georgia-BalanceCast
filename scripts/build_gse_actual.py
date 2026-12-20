"""Build the published GSE actual-balance dataset (Phase 1B(a)).

Offline: reads only documents already ingested into the raw store by
`scripts/phase1a_audit.py` (data/raw + data/manifests/source_documents.json).
Fails closed (exit 1, nothing written) on any parser error, failed validation,
Georgian/English disagreement, unmapped label, record-id collision or coverage
regression against the previously accepted snapshot.

    python scripts/build_gse_actual.py [--out data/published/gse_actual_balance] [--accept-revision YEAR ...]
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from balancecast.normalize.actual import load_label_map, lookup, observations, pair_editions  # noqa: E402
from balancecast.parsers.gse_actual import expected_months, parse_pdf  # noqa: E402
from balancecast.raw_store import RawStore  # noqa: E402
from balancecast.validation.actual_gate import check_editions, check_ka_crosscheck, check_months  # noqa: E402
from balancecast.validation.coverage import carry_history, compare_coverage  # noqa: E402
from balancecast.validation.crosscheck import compare, pdftotext_lines  # noqa: E402
from balancecast.validation.reconcile import validate  # noqa: E402

PASS = {"ok", "ok_blank_convention"}
BLOCKING_PAIRING = {"structure_mismatch", "failed_cell", "value_mismatch", "value_vs_blank"}
ATTRIBUTION = ("Source: Georgian State Electrosystem (GSE), Electricity balance of Georgia (actual), "
               "https://www.gse.com.ge. Values extracted and converted to MWh by Georgia BalanceCast; "
               "not an official GSE publication. Original PDFs are not redistributed.")


def _group(docs, lang):
    out: dict[int, list[str]] = {}
    for k, v in docs.items():
        if k.startswith(f"gse:actual_balance:{lang}:"):
            out.setdefault(v["current_meta"]["reference_year"], []).append(k)
    return out


def build(root: Path, out: Path, accept_revision: set[int], evidence_path: Path | None = None,
          baseline_path: Path | None = None, bootstrap: bool = False) -> int:
    store = RawStore(root / "data" / "raw", root / "data" / "manifests" / "source_documents.json")
    docs = store.manifest["documents"]
    label_map = load_label_map(root / "data" / "registry" / "gse_actual_label_map.csv")
    inv = json.loads((root / "data" / "manifests" / "expected_inventory.json").read_text())["gse_actual_en"]
    exceptions = json.loads((root / "data" / "registry" / "ka_crosscheck_exceptions.json").read_text())["exceptions"]
    problems, records, pair_rows, coverage, evidence = [], [], [], {}, []
    en_years, ka_years = _group(docs, "en"), _group(docs, "ka")
    identical = {y: len(ka_years.get(y, [])) == 1 and len(ks) == 1 and
                 docs[ks[0]]["versions"][-1]["sha256"] == docs[ka_years[y][0]]["versions"][-1]["sha256"]
                 for y, ks in en_years.items()}
    problems += check_editions(en_years, ka_years, identical, inv["first"], inv["last"])
    months_by_year: dict[int, list[str]] = {}
    for year in sorted(en_years):
        if len(en_years[year]) != 1 or len(ka_years.get(year, [])) > 1:
            continue  # already a problem; never publish two active editions of one year
        key = en_years[year][0]
        en_rec = docs[key]
        meta = en_rec["current_meta"]
        if (meta.get("source_id"), meta.get("page_id"), meta.get("doc_kind"), meta.get("lang")) != \
                ("gse", 125, "actual_annual", "en"):
            problems.append({"year": year, "problem": "inventory:unexpected_source_metadata", "meta": meta})
        ka_key = (ka_years.get(year) or [None])[0]
        ka_rec = docs.get(ka_key) if ka_key else None
        v_en = en_rec["versions"][-1]
        p_en = store.cached_path(v_en["sha256"], "pdf")
        if p_en is None:
            problems.append({"year": year, "problem": "raw_not_cached", "key": key})
            continue
        en = parse_pdf(p_en, expected_year=year)
        exp = expected_months(en_rec["current_url"].rsplit("/", 1)[-1], year)
        months_by_year[year] = exp
        for i in en.errors:
            problems.append({"year": year, "problem": f"parser:{i.code}", "detail": i.message})
        for f in validate(en, exp):
            if f.status not in PASS:
                problems.append({"year": year, "problem": f"validation:{f.check}:{f.status}", "item": f.item,
                                 "column": f.column})
        xen = compare(en, pdftotext_lines(p_en))
        if not xen["ok"]:
            problems.append({"year": year, "problem": "cross_extractor_en", "detail": xen})
        xka = None
        ka_xstatus = "not_applicable"
        ka = None
        identical = False
        if ka_rec is not None:
            v_ka = ka_rec["versions"][-1]
            identical = v_ka["sha256"] == v_en["sha256"]
            p_ka = store.cached_path(v_ka["sha256"], "pdf")
            if p_ka is None:
                problems.append({"year": year, "problem": "raw_not_cached", "key": ka_key})
            elif not identical:
                ka = parse_pdf(p_ka, expected_year=year)
                # informational: the Georgian edition is corroborated cell by cell against the
                # English edition (pairing); poppler cannot attribute vertically offset values
                xka = compare(ka, pdftotext_lines(p_ka))
                ka_probs, ka_xstatus = check_ka_crosscheck(year, v_ka["sha256"], ka, xka, exceptions)
                problems += ka_probs
                for i in ka.errors:
                    problems.append({"year": year, "problem": f"parser_ka:{i.code}", "detail": i.message})
        pairing = pair_editions(en, ka, identical)
        for f in pairing.findings:
            if f["code"] in BLOCKING_PAIRING:
                problems.append({"year": year, "problem": f"pairing:{f['code']}", "detail": f})
            pair_rows.append({"reference_year": year, **{k: f.get(k) for k in
                              ("code", "severity", "row_no", "column", "label", "en_raw", "ka_raw", "diff", "detail")}})
        for lab in en.labels():
            if lookup(label_map, lab, year) is None:
                problems.append({"year": year, "problem": "label_not_in_registry", "label": lab})
        doc = {"file_id": en_rec["current_meta"]["file_id"], "url": en_rec["current_url"], "sha256": v_en["sha256"],
               "source_version": len(en_rec["versions"]), "retrieved_at": v_en["first_seen"]}
        recs = observations(en, doc, pairing, label_map, exp)
        records += recs
        coverage[str(year)] = {
            "file_id": doc["file_id"], "sha256": v_en["sha256"],
            "ka_sha256": ka_rec["versions"][-1]["sha256"] if ka_rec else None,
            "months": exp, "rows": len(en.labels()), "row_labels": en.labels(),
            "cells": dict(sorted(Counter(c.status for c in en.cells).items())),
            "pairing": pairing.status,
        }
        evidence.append({"year": year,
                         "cross_extractor_en": {k: xen[k] for k in ("ok", "rows", "matched", "blank_rows")},
                         "cross_extractor_ka_status": ka_xstatus,
                         "cross_extractor_ka": None if xka is None else
                         {k: xka[k] for k in ("ok", "rows", "matched", "blank_rows", "mismatched", "not_found",
                                              "unconsumed_source_rows")},
                         "pairing": pairing.status, "pairing_counts": pairing.counts()})
    ids = [r["record_id"] for r in records]
    if len(ids) != len(set(ids)):
        problems.append({"problem": "record_id_collision"})
    problems += check_months(months_by_year)
    prev_path = baseline_path or (out / "coverage.json")
    prev = {}
    if prev_path.exists():
        prev = json.loads(prev_path.read_text())["years"]
        problems += compare_coverage(prev, coverage, accept_revision)
        carry_history(prev, coverage, accept_revision)
    elif not bootstrap:
        problems.append({"problem": "coverage:baseline_missing", "path": str(prev_path),
                         "detail": "an accepted coverage baseline is required; use --bootstrap only for the first build"})
    if problems:
        print(json.dumps({"status": "FAIL", "problems": problems[:50], "n_problems": len(problems)},
                         ensure_ascii=False, indent=1, default=str))
        return 1
    out.mkdir(parents=True, exist_ok=True)
    fields = list(records[0])
    with open(out / "observations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        for r in records:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    with open(out / "ka_en_pairing_findings.csv", "w", newline="", encoding="utf-8") as f:
        pf = ["reference_year", "code", "severity", "row_no", "column", "label", "en_raw", "ka_raw", "diff", "detail"]
        w = csv.DictWriter(f, pf, lineterminator="\n")
        w.writeheader()
        for r in pair_rows:
            w.writerow({k: ("" if r.get(k) is None else r[k]) for k in pf})
    (out / "coverage.json").write_text(json.dumps(
        {"dataset": "gse_actual_balance", "attribution": ATTRIBUTION, "unit": "MWh (source: Mln.kWh = GWh x 1000)",
         "years": coverage}, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    st = Counter(r["cell_status"] for r in records)
    if evidence_path is not None:
        evidence_path.write_text(json.dumps({"parser_version": records[0]["parser_version"], "years": evidence},
                                            ensure_ascii=False, indent=1) + "\n")
    print(json.dumps({"status": "PASS", "records": len(records), "years": len(coverage), "cell_status": st,
                      "pairing_findings": dict(Counter(r["code"] for r in pair_rows)),
                      "unresolved_mapping_records": sum("mapping:unresolved" in r["quality_flags"] for r in records)},
                     default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "published" / "gse_actual_balance")
    ap.add_argument("--accept-revision", type=int, nargs="*", default=[])
    ap.add_argument("--baseline", type=Path, default=ROOT / "data" / "published" / "gse_actual_balance" / "coverage.json",
                    help="accepted coverage snapshot to compare against (default: the committed one)")
    ap.add_argument("--bootstrap", action="store_true", help="first build only: no accepted baseline exists")
    a = ap.parse_args(argv)
    return build(ROOT, a.out, set(a.accept_revision), ROOT / "docs" / "evidence" / "phase1b_a_build.json",
                 a.baseline, a.bootstrap)


if __name__ == "__main__":
    sys.exit(main())
