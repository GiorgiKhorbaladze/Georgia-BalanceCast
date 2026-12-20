"""Phase 1A audit: discover GSE/ESCO documents, download to a local content-addressed
cache (not committed), record a public manifest (URLs + SHA-256), parse GSE actual
balances and run reconciliation checks. Writes evidence to docs/evidence/.

Usage: python scripts/phase1a_audit.py [--cache data/raw]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from balancecast import PARSER_VERSION  # noqa: E402
from balancecast.discovery import esco, gse  # noqa: E402
from balancecast.http import HttpClient  # noqa: E402
from balancecast.parsers.gse_actual import parse_pdf  # noqa: E402
from balancecast.raw_store import RawStore  # noqa: E402
from balancecast.validation.reconcile import GSE_IDENTITIES, components, monthly_vs_total  # noqa: E402


def national_identity(p):
    """GSE identity verified on all 1995-2026 files:
    Net Consumption = Total Generation + Net Import/Export - Total Losses and Self-consumption - Transmission Losses
    (Transmission Losses row present from 2012; transit is not part of Net Import/Export)."""
    R = {}
    for c in p.cells:
        R.setdefault(c.qualified, {})[c.column] = c.value
    out = []
    for col in p.columns:
        nc = R.get("Net Consumption", {}).get(col)
        if nc is None:
            continue
        g = lambda k: R.get(k, {}).get(col) or Decimal(0)  # blank treated as 0 ONLY inside this identity test
        calc = g("Total Generation") + g("Net Import/Export") - g("Total Losses and Self-consumption") - g("Transmission Losses")
        out.append(nc - calc)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", default=str(ROOT / "data/raw"))
    args = ap.parse_args()
    client = HttpClient(min_interval=1.0)
    store = RawStore(Path(args.cache), ROOT / "data/manifests/source_documents.json")
    events, failures = [], []

    docs = gse.discover(client)
    local = {}
    for d in docs:
        key = f"gse:{d.page_key}:{d.lang}:{d.file_id}"
        try:
            content = client.get(d.url).content
            ev = store.ingest(key, d.url, content, "pdf", meta=d.as_dict())
            events.append(ev)
            local[key] = store.path_for(ev["sha256"], "pdf")
        except Exception as e:  # record, never hide
            failures.append({"key": key, "url": d.url, "error": str(e)})

    idx = client.get(esco.INDEX).text
    esco_links = {}
    for page in esco.year_pages(idx):
        esco_links.update(esco.pdf_links(client.get(page).text, "https://esco.ge"))
    for y, url in sorted(esco_links.items()):
        key = f"esco:energobalans:{y}"
        try:
            events.append(store.ingest(key, url, client.get(url).content, "pdf", meta={"reference_year": y, "linked_from_index": True}))
        except Exception as e:
            failures.append({"key": key, "url": url, "error": str(e)})
    store.save()

    # Parse and validate GSE actual balances (English edition)
    results = []
    for d in docs:
        if d.page_key != "actual_balance" or d.lang != "en":
            continue
        key = f"gse:{d.page_key}:{d.lang}:{d.file_id}"
        if key not in local:
            continue
        try:
            p = parse_pdf(local[key])
        except Exception as e:
            failures.append({"key": key, "stage": "parse", "error": str(e)})
            continue
        L = set(p.labels())
        mvt = monthly_vs_total(p)
        comp = []
        for parent, ch in GSE_IDENTITIES:
            comp += components(p, parent, [c for c in ch if c in L])
        nat = national_identity(p)
        months = sorted({c.column for c in p.cells if c.column != "total" and c.value is not None
                         and c.qualified == "Total Generation"})
        results.append({
            "file_id": d.file_id, "title": d.title, "year": p.year, "unit": p.unit,
            "rows": len(L), "cells_total": len(p.cells),
            "cells_with_value": sum(c.value is not None for c in p.cells),
            "cells_blank": sum(c.value is None for c in p.cells),
            "months_with_total_generation": months,
            "parser_warnings": p.warnings,
            "monthly_vs_total": dict(Counter(f.status for f in mvt)),
            "component_checks": dict(Counter(f.status for f in comp)),
            "component_discrepancies": [f.as_dict() for f in comp if f.status == "discrepancy"],
            "national_identity_max_abs_diff_gwh": str(max((abs(x) for x in nat), default=None)),
        })
    results.sort(key=lambda r: r["year"] or 0)
    ev = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "parser_version": PARSER_VERSION,
        "documents_discovered": {"gse": len(docs), "esco": len(esco_links)},
        "download_events": dict(Counter(e["status"] for e in events)),
        "failures": failures,
        "gse_actual_validation": results,
    }
    out = ROOT / "docs/evidence/phase1a_validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(ev, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in ev.items() if k != "gse_actual_validation"}, indent=1))
    print("years validated:", [r["year"] for r in results])
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
