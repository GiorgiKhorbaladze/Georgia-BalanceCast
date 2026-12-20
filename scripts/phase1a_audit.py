"""Phase 1A audit (reproducible, live).

1. Discover GSE (JSON API) and ESCO (links) documents; probe the predictable ESCO URL
   only for index years whose page has no link (provenance recorded as `unlinked_probe`).
2. Download into a local content-addressed cache (git-ignored); the manifest with
   URLs/SHA-256/versions is committed. Cache files are re-created if missing or corrupt.
3. Parse every GSE actual-balance file (EN) with year from the inventory and expected
   month coverage from the file name; run all reconciliation rules per period.
4. Cross-check every row with an independent extractor (poppler pdftotext).
5. Compare GSE vs ESCO annual total generation for Unicode ESCO years (2019+).
6. Write docs/evidence/phase1a_validation.json and exit non-zero if ANY download/parse
   failure, error-severity parser issue, discrepancy, unexpected not-evaluable check,
   or cross-extractor mismatch occurs.

Usage: python scripts/phase1a_audit.py [--cache DIR]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from balancecast import PARSER_VERSION  # noqa: E402
from balancecast.discovery import esco, gse  # noqa: E402
from balancecast.http import FetchError, HttpClient  # noqa: E402
from balancecast.parsers.gse_actual import expected_months, parse_pdf  # noqa: E402
from balancecast.raw_store import RawStore  # noqa: E402
from balancecast.validation.crosscheck import compare, esco_annual_total_generation, pdftotext_lines  # noqa: E402
from balancecast.validation.inventory import check_inventory, check_validated  # noqa: E402
from balancecast.validation.reconcile import PASS, rule_coverage, tolerance, validate  # noqa: E402
from balancecast.scheduling import tbilisi_today  # noqa: E402


def main(argv=None, client=None, root=ROOT):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=str(root / "data/raw"))
    args = ap.parse_args(argv)
    today = tbilisi_today()
    baseline = json.loads((root / "data/manifests/expected_inventory.json").read_text())
    cache = Path(args.cache)
    cache_empty = not cache.exists() or not any(cache.rglob("*.pdf"))
    client = client or HttpClient(min_interval=1.0)
    store = RawStore(Path(args.cache), root / "data/manifests/source_documents.json")
    events, failures = [], []
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")

    docs = gse.discover(client)
    paths = {}
    for d in docs:
        key = f"gse:{d.page_key}:{d.lang}:{d.file_id}"
        try:
            ev = store.ingest(key, d.url, client.get(d.url).content, "pdf", meta=d.as_dict())
            events.append(ev)
            paths[key] = Path(ev["path"])
        except Exception as e:  # record, never hide
            failures.append({"key": key, "url": d.url, "stage": "download", "error": str(e)})

    idx = client.get(esco.INDEX).text
    esco_docs: dict[int, tuple[str, str]] = {}
    pages = esco.year_pages(idx)
    for page in pages:
        links = esco.pdf_links(client.get(page).text, "https://esco.ge")
        for y, url in links.items():
            esco_docs[y] = (url, "linked")
        if not links:
            m = re.search(r"((?:19|20)\d{2})", page.rsplit("/", 1)[-1])
            if m:
                y = int(m.group(1))
                esco_docs.setdefault(y, (esco.predictable_url(y), f"unlinked_probe:{page}"))
    esco_paths = {}
    for y, (url, prov) in sorted(esco_docs.items()):
        key = f"esco:energobalans:{y}"
        try:
            ev = store.ingest(key, url, client.get(url).content, "pdf", meta={"reference_year": y, "provenance": prov})
            events.append(ev)
            esco_paths[y] = Path(ev["path"])
        except (FetchError, ValueError) as e:
            failures.append({"key": key, "url": url, "stage": "download", "provenance": prov, "error": str(e)})
    store.save()

    inventory = check_inventory(docs, list(esco_docs), baseline, today)
    problems = [{"check": "inventory", "series": i["series"], "status": "fail", "detail": i["problems"]}
                for i in inventory if i["status"] != "ok"]
    files, all_findings = [], []
    gse_total_gen = {}
    for d in docs:
        if d.page_key != "actual_balance" or d.lang != "en":
            continue
        key = f"gse:{d.page_key}:{d.lang}:{d.file_id}"
        if key not in paths:
            continue
        sha = store.manifest["documents"][key]["versions"][-1]["sha256"]
        try:
            p = parse_pdf(paths[key], expected_year=d.reference_year)
            exp = expected_months(d.url.rsplit("/", 1)[-1], p.year)
        except Exception as e:
            failures.append({"key": key, "stage": "parse", "error": f"{type(e).__name__}: {e}"})
            continue
        findings = validate(p, exp)
        xchk = compare(p, pdftotext_lines(paths[key]))
        all_findings += [f.as_dict() | {"sha256": sha} for f in findings]
        st = Counter(f.status for f in findings)
        by_check = {}
        for f in findings:
            by_check.setdefault(f.check, Counter())[f.status] += 1
        bad = [f for f in findings if f.status not in PASS]
        for f in bad:
            problems.append({"year": p.year, "check": f.check, "item": f.item, "column": f.column, "status": f.status})
        for i in p.errors:
            problems.append({"year": p.year, "check": "parser", "item": i.row_label, "column": i.column,
                             "status": f"error:{i.code}"})
        if not xchk["ok"]:
            problems.append({"year": p.year, "check": "cross_extractor", "status": "mismatch",
                             "detail": xchk["mismatched"][:3] + xchk["not_found"][:3]
                             + xchk["unconsumed_source_rows"][:3]})
        tg = next((c for c in p.cells if c.qualified == "Total Generation" and c.column == "total"), None)
        if tg is not None and tg.value is not None:
            gse_total_gen[p.year] = (tg.value, len(exp))
        files.append({
            "file_id": d.file_id, "url": d.url, "sha256": sha, "year": p.year, "unit": p.unit,
            "expected_months": exp, "total_column": "year" if len(exp) == 12 else "year_to_date",
            "rows": len(p.labels()),
            "cells": dict(Counter(c.status for c in p.cells)),
            "parser_issues": [i.as_dict() for i in p.issues],
            "checks_by_type": {k: dict(v) for k, v in by_check.items()},
            "checks_total": dict(st),
            "rule_coverage": rule_coverage(findings, exp),
            "cross_extractor": {k: xchk[k] for k in ("rows", "source_numeric_rows", "source_lines_excluded", "matched",
                                                     "mismatched", "not_found", "unconsumed_source_rows", "ok")},
        })
    files.sort(key=lambda r: r["year"])
    validated = check_validated([f["year"] for f in files], baseline, today)
    if validated["status"] != "ok":
        problems.append({"check": "validated_coverage", "status": "fail", "detail": validated["problems"]})
    if not all_findings:
        problems.append({"check": "findings", "status": "fail", "detail": "no findings produced"})

    cross_source = []
    for y, path in sorted(esco_paths.items()):
        if y < 2019 or y not in gse_total_gen:
            continue  # 2006-2018 ESCO files use legacy font encoding: deferred to Phase 1B
        gv, n = gse_total_gen[y]
        ev_ = esco_annual_total_generation(path, n)
        if ev_ is None:
            cross_source.append({"year": y, "status": "not_evaluable", "note": "ESCO row not found"})
            continue
        tol = tolerance([gv, ev_])
        diff = gv - ev_
        cross_source.append({"year": y, "indicator": "total generation, annual" + (" (YTD)" if n < 12 else ""),
                             "gse_gwh": str(gv), "esco_gwh": str(ev_), "diff_gwh": str(diff), "tolerance": str(tol),
                             "gse_sha256": next(f["sha256"] for f in files if f["year"] == y),
                             "esco_sha256": store.manifest["documents"][f"esco:energobalans:{y}"]["versions"][-1]["sha256"],
                             "status": "agree" if abs(diff) <= tol else "differs (flagged, not adjusted)"})

    finished = datetime.now(timezone.utc).isoformat(timespec="seconds")
    ev = {
        "run": {"started_at": started, "finished_at": finished, "parser_version": PARSER_VERSION,
                "cache_dir_was_empty_at_start": cache_empty},
        "documents_discovered": {"gse": len(docs), "esco": len(esco_docs),
                                 "esco_unlinked": {str(y): p for y, (u, p) in esco_docs.items() if p != "linked"}},
        "download_events": dict(Counter(e["status"] for e in events)),
        "cache_events": dict(Counter(e["cache"] for e in events)),
        "url_changes": [e["key"] for e in events if e["url_changed"]],
        "failures": failures,
        "inventory": inventory,
        "validated_coverage": validated,
        "summary": {
            "gse_actual_files_validated": len(files),
            "checks": dict(Counter(f["status"] for f in all_findings)),
            "cross_extractor_rows": sum(f["cross_extractor"]["rows"] for f in files),
            "cross_extractor_matched": sum(f["cross_extractor"]["matched"] for f in files),
            "cross_extractor_source_numeric_rows": sum(f["cross_extractor"]["source_numeric_rows"] for f in files),
            "cross_extractor_unconsumed_source_rows": sum(len(f["cross_extractor"]["unconsumed_source_rows"]) for f in files),
            "rule_coverage_incomplete": [(f["year"], k) for f in files for k, v in f["rule_coverage"].items()
                                         if v["status"] != "ok"],
            "problems": problems,
            "cross_source_differences": [c for c in cross_source if c.get("status") != "agree"],
        },
        "gse_actual_files": files,
        "cross_source_gse_vs_esco": cross_source,
    }
    out = root / "docs/evidence/phase1a_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ev, ensure_ascii=False, indent=1))
    (root / "docs/evidence/phase1a_findings.jsonl").write_text(
        "\n".join(json.dumps(f, ensure_ascii=False) for f in all_findings) + "\n")
    print(json.dumps({k: ev[k] for k in ("run", "documents_discovered", "download_events", "cache_events",
                                         "url_changes", "failures")}, indent=1))
    print(json.dumps([{k: i[k] for k in ("series", "found", "missing", "duplicates", "new_years", "status")}
                      for i in inventory + [validated]], indent=1))
    print(json.dumps(ev["summary"], indent=1, ensure_ascii=False))
    ok = not failures and not problems
    print("AUDIT RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
