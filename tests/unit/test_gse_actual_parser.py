"""Parser tests on synthetic word layouts (coordinates modelled on real GSE files,
values invented) - real-document evidence is produced by scripts/phase1a_audit.py."""
from decimal import Decimal

import pytest

from balancecast.parsers.gse_actual import parse_words
from balancecast.validation.reconcile import components, monthly_vs_total

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]


def W(text, x0, top, width=None):
    width = width or 3.4 * len(text)
    return {"text": text, "x0": x0, "x1": x0 + width, "top": top}


def layout(rows, year=2025, total_header="Total", header_top=27):
    words = [W("ELECTRICITY", 370, 13), W("BALANCE", 410, 13), W("OF", 440, 13), W("GEORGIA", 450, 13),
             W(str(year), 480, 13), W("(Mln.kWh)", 620, 20), W("NAME", 227, header_top)]
    xs = [280 + 30 * i for i in range(12)]
    for x, m in zip(xs, MONTHS):
        words.append(W(m, x, header_top, 20))
    words.append(W(total_header, 640, header_top + 2, 15))
    top = 40
    for label, vals in rows:
        lx = 150
        for part in label.split():
            words.append(W(part, lx, top))
            lx += 3.6 * len(part) + 2
        for i, v in enumerate(vals):
            if v is None:
                continue
            xc = (xs[i] + 10) if i < 12 else 647.5
            if " " in v:  # thousands-separated: two adjacent tokens
                a, b = v.split(" ")
                w1 = W(a, xc - 10, top, 3)
                words += [w1, W(b, w1["x1"] + 1, top, 13)]
            else:
                words.append(W(v, xc - 7, top, 14))
        top += 9
    return words


def test_blank_cells_stay_blank_and_thousands_merge():
    rows = [("Total Generation", ["1 102,67"] + ["1,00"] * 11 + ["1113,67"]),
            ("Solar Power Plants", [None] * 12 + ["0,0"])]
    p = parse_words(layout(rows))
    cells = {(c.qualified, c.column): c for c in p.cells}
    assert cells[("Total Generation", "01")].value == Decimal("1102.67")
    assert cells[("Solar Power Plants", "05")].value is None
    assert cells[("Solar Power Plants", "05")].raw is None
    assert cells[("Solar Power Plants", "total")].value == Decimal("0.0")
    assert p.year == 2025 and p.unit == "Mln.kWh" and not p.warnings


def test_label_with_trailing_digit_and_qualified_subrows():
    rows = [("Khelvachauri HPP 1", ["1.0"] * 12 + ["12.0"]),
            ("Net Import/Export Russia", ["2.0"] * 12 + ["24.0"]),
            ("- Import", ["2.0"] * 12 + ["24.0"]),
            ("Net Import/Export Turkey", ["1.0"] * 12 + ["12.0"]),
            ("- Import", ["1.0"] * 12 + ["12.0"])]
    p = parse_words(layout(rows))
    assert p.labels() == ["Khelvachauri HPP 1", "Net Import/Export Russia", "Net Import/Export Russia > Import",
                          "Net Import/Export Turkey", "Net Import/Export Turkey > Import"]


def test_repeated_label_is_numbered_and_warned():
    rows = [("From Armenia to Turkey", ["1.0"] * 13), ("From Armenia to Turkey", ["1.0"] * 13)]
    p = parse_words(layout(rows))
    assert "From Armenia to Turkey [2]" in p.labels()
    assert p.warnings


def test_structure_change_detected():
    words = [W("Something", 100, 10), W("else", 140, 10)]
    with pytest.raises(ValueError, match="month header"):
        parse_words(words)


def test_reconciliation_flags_discrepancy_without_altering_values():
    rows = [("Total Generation", ["10.0"] * 12 + ["125.0"]),  # months sum to 120.0
            ("Thermal Power Plants", ["4.0"] * 12 + ["48.0"]),
            ("Hydro Power Plants", ["6.0"] * 12 + ["72.0"])]
    p = parse_words(layout(rows))
    mvt = {f.item: f for f in monthly_vs_total(p)}
    assert mvt["Total Generation"].status == "discrepancy"
    assert mvt["Total Generation"].diff == Decimal("5.0")
    assert mvt["Thermal Power Plants"].status == "ok"
    comp = components(p, "Total Generation", ["Thermal Power Plants", "Hydro Power Plants"])
    assert [f.status for f in comp if f.column == "01"] == ["ok"]
    assert [f.status for f in comp if f.column == "total"] == ["discrepancy"]
    # original published value preserved
    assert [c.value for c in p.cells if c.qualified == "Total Generation" and c.column == "total"] == [Decimal("125.0")]


def test_missing_component_not_evaluable():
    rows = [("Total Generation", ["1.0"] * 13)]
    p = parse_words(layout(rows))
    (f,) = components(p, "Total Generation", ["Wind Power Plants"])
    assert f.status.startswith("not_evaluable")


def test_year_as_total_header():
    rows = [("Total Generation", ["1.0"] * 12 + ["12.0"])]
    p = parse_words(layout(rows, year=1996, total_header="1996"))
    assert p.columns[-1] == "total"
