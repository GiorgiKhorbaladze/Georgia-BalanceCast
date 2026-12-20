"""Render source-cell evidence crops for manual review (output is local, never committed).

For each (year, row_no, column) it renders, from the cached EN and KA PDFs, the header
strip and the row strip of the table at 200 dpi (header strip + row strip).
Reviewers compare the printed value with `observations.csv`.

    python scripts/render_cell_evidence.py OUTDIR 2016:30:01 2025:5:total ...
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pdfplumber  # noqa: E402
from PIL import Image  # noqa: E402

from balancecast.parsers.gse_actual import _grid, parse_pdf  # noqa: E402
from balancecast.raw_store import RawStore  # noqa: E402


def strip(page, top, bottom, _unused=None, res=200):
    return page.crop((0, max(0, top), page.width, min(page.height, bottom))).to_image(resolution=res).original


def render(path, row_no, column, out_png):
    parsed = parse_pdf(path)
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        _, hy = _grid(page.edges)
        row_cells = [c for c in parsed.cells if c.row_no == row_no]
        any_top = next((c.top for c in row_cells if c.top is not None), None)
        words = page.extract_words()
        label = row_cells[0].label
        if any_top is None:  # all-blank row: locate by the label's first word
            any_top = next(w["top"] for w in words if w["text"] == label.split()[0])
        r = max(i for i, y in enumerate(hy) if y <= any_top + 1)
        hdr_top = next(y for y in hy)
        head = strip(page, hdr_top - 2, hy[min(len(hy) - 1, 2)] + 2, None)
        row = strip(page, hy[r] - 1, hy[r + 1] + 1, None)
    img = Image.new("RGB", (max(head.width, row.width), head.height + row.height + 6), "white")
    img.paste(head, (0, 0))
    img.paste(row, (0, head.height + 6))
    img.save(out_png)
    return {c.column: (c.status, c.raw) for c in row_cells if c.column == column}, label


def main(argv):
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    store = RawStore(ROOT / "data" / "raw", ROOT / "data" / "manifests" / "source_documents.json")
    docs = store.manifest["documents"]
    res = []
    for spec in argv[1:]:
        y, rn, col = spec.split(":")
        for lang in ("en", "ka"):
            key = next(k for k, v in docs.items() if k.startswith(f"gse:actual_balance:{lang}:")
                       and v["current_meta"]["reference_year"] == int(y))
            sha = docs[key]["versions"][-1]["sha256"]
            png = out / f"{y}_{rn}_{col}_{lang}.png"
            cell, label = render(store.cached_path(sha, "pdf"), int(rn), col, png)
            res.append({"year": int(y), "row_no": int(rn), "column": col, "lang": lang, "sha256": sha,
                        "label": label, "extracted": cell[col], "png": str(png)})
    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
