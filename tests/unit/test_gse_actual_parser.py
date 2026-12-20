"""Parser and reconciliation tests on synthetic word layouts (coordinates modelled on
real GSE files, values invented). Real-document evidence: scripts/phase1a_audit.py."""
from decimal import Decimal

import pytest

from balancecast.parsers.gse_actual import StructureError, expected_months
from balancecast.parsers.gse_actual import parse_words as _parse_words
from balancecast.validation.reconcile import RULES, apply_rule, components, monthly_vs_total, validate

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
ALL = [f"{m:02d}" for m in range(1, 13)]
XS = [280 + 30 * i for i in range(12)]


def W(text, x0, top, width=None):
    width = width or 3.4 * len(text)
    return {"text": text, "x0": x0, "x1": x0 + width, "top": top}


def layout(rows, year=2025, total_header="Total", header_top=27, months=MONTHS, unit="(Mln.kWh)",
           title=True, shift=None):
    words = [W("NAME", 227, header_top)]
    if title:
        words += [W("ELECTRICITY", 370, 13), W("BALANCE", 410, 13), W("OF", 440, 13), W("GEORGIA", 450, 13),
                  W(str(year), 480, 13)]
    if unit:
        words.append(W(unit, 620, 20))
    for x, m in zip(XS, months):
        if m:
            words.append(W(m, x, header_top, 20))
    if total_header:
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
            xc = (XS[i] + 10) if i < 12 else 647.5
            if shift and (label, i) in shift:
                xc += shift[(label, i)]
            if " " in v:
                a, b = v.split(" ")
                w1 = W(a, xc - 10, top, 3)
                words += [w1, W(b, w1["x1"] + 1, top, 13)]
            else:
                words.append(W(v, xc - 7, top, 14))
        top += 9
    return words


def grid_edges(n_rows, header_top=27):
    """Ruling lines like the GSE tables: label column 140-275, months 30 pt wide, total 635-665."""
    xs = [140, 275] + [305 + 30 * i for i in range(12)] + [635, 665]
    xs = sorted(set(xs))
    ys = [header_top - 5, header_top + 8] + [38 + 9 * (k + 1) for k in range(n_rows)]
    top, bottom = ys[0], ys[-1]
    edges = [{"orientation": "v", "x0": x, "x1": x, "top": top, "bottom": bottom} for x in xs]
    edges += [{"orientation": "h", "x0": xs[0], "x1": xs[-1], "top": y, "bottom": y} for y in ys]
    return edges


def parse_words(words, expected_year=None, n_rows=None, edges=None):
    if edges is None:
        n = n_rows if n_rows is not None else max(1, int((max(w["top"] for w in words) - 40) // 9) + 1)
        edges = grid_edges(n)
    return _parse_words(words, edges, expected_year)


def cells(p):
    return {(c.qualified, c.column): c for c in p.cells}


# ---------------------------------------------------------------- parsing
def test_blank_cells_stay_blank_and_thousands_merge():
    rows = [("Total Generation", ["1 102,67"] + ["1,00"] * 11 + ["1113,67"]),
            ("Solar Power Plants", [None] * 12 + ["0,0"])]
    p = parse_words(layout(rows))
    c = cells(p)
    assert c[("Total Generation", "01")].value == Decimal("1102.67")
    assert c[("Solar Power Plants", "05")].status == "blank" and c[("Solar Power Plants", "05")].value is None
    assert c[("Solar Power Plants", "total")].value == Decimal("0.0")
    assert p.year == 2025 and p.unit == "Mln.kWh" and not p.issues


def test_label_with_trailing_digit_and_qualified_subrows():
    rows = [("Khelvachauri HPP 1", ["1.0"] * 12 + ["12.0"]),
            ("Net Import/Export Russia", ["2.0"] * 12 + ["24.0"]), ("- Import", ["2.0"] * 12 + ["24.0"]),
            ("Net Import/Export Turkey", ["1.0"] * 12 + ["12.0"]), ("- Import", ["1.0"] * 12 + ["12.0"])]
    assert parse_words(layout(rows)).labels() == [
        "Khelvachauri HPP 1", "Net Import/Export Russia", "Net Import/Export Russia > Import",
        "Net Import/Export Turkey", "Net Import/Export Turkey > Import"]


def test_repeated_label_is_numbered_and_warned():
    p = parse_words(layout([("From Armenia to Turkey", ["1.0"] * 13), ("From Armenia to Turkey", ["1.0"] * 13)]))
    assert "From Armenia to Turkey [2]" in p.labels()
    assert [i.code for i in p.issues] == ["repeated_label"] and not p.errors


ROW = [("Total Generation", ["1.0"] * 12 + ["12.0"])]


@pytest.mark.parametrize("kwargs,msg", [
    ({"months": MONTHS[:5] + [None] + MONTHS[6:]}, "missing=\\[6\\]"),                    # June missing
    ({"months": MONTHS[:5] + ["May"] + MONTHS[6:]}, "duplicated=\\[5\\]"),                # duplicated month
    ({"total_header": None}, "exactly one total"),                                        # total missing
    ({"unit": None}, "unit not found"),
    ({"unit": "(MW)"}, "unit not found|unsupported unit"),
    ({"title": False}, "title"),
])
def test_structure_errors(kwargs, msg):
    with pytest.raises(StructureError, match=msg):
        parse_words(layout(ROW, **kwargs))


def test_june_and_total_missing_is_rejected():  # QA repro
    with pytest.raises(StructureError):
        parse_words(layout(ROW, months=MONTHS[:5] + [None] + MONTHS[6:], total_header=None))


def test_year_mismatch_with_inventory():
    with pytest.raises(StructureError, match="expected year 2024"):
        parse_words(layout(ROW, year=2025), expected_year=2024)


def test_unknown_unit_rejected():
    with pytest.raises(StructureError, match="unsupported unit"):
        parse_words(layout(ROW, unit="(Mln.kWh/h)"))


def test_value_shifted_into_neighbour_cell_is_error_not_dropped():
    rows = [("Total Generation", ["1.0"] * 12 + ["12.0"])]
    p = parse_words(layout(rows, shift={("Total Generation", 3): 25}))  # April value printed inside the May cell
    assert p.errors and cells(p)[("Total Generation", "05")].status == "failed"


def test_value_outside_grid_columns_is_error():
    words = layout(ROW) + [W("5.0", 700, 40, 12)]  # right of the table, inside a data row
    p = parse_words(words)
    assert [i.code for i in p.errors] == ["outside_columns"]


def test_text_above_and_below_table_is_excluded_not_data():
    words = layout(ROW) + [W("gverdi", 300, 200), W("1", 330, 200)]
    p = parse_words(words, n_rows=1)
    assert not p.errors and "gverdi" in p.excluded_text


def test_missing_grid_is_structure_error():
    with pytest.raises(StructureError, match="grid"):
        _parse_words(layout(ROW), [], None)


def test_vertically_offset_value_in_same_cell_is_assigned():  # 2016 KA layout
    words = layout(ROW)
    jan = next(w for w in words if w["text"] == "1.0")
    jan["top"] += 3.5  # printed lower in the cell than the label
    assert cells(parse_words(words))[("Total Generation", "01")].value == Decimal("1.0")


def test_two_values_in_one_cell_marks_failed():
    rows = [("Total Generation", ["1.0"] * 12 + ["12.0"])]
    words = layout(rows) + [W("9.9", XS[2] + 3 - 7 + 17, 40, 1)]  # extra token inside March column
    p = parse_words(words)
    assert p.errors
    assert cells(p)[("Total Generation", "03")].status == "failed"


def test_year_as_total_header():
    assert parse_words(layout(ROW, year=1996, total_header="1996")).columns[-1] == "total"


def test_expected_months_from_file_name():
    assert expected_months("2026_11_Eng.pdf", 2026) == ALL[:11]
    assert expected_months("01KN70H1NBQP8DGVEAMPBFH8TX.pdf", 2025) == ALL
    with pytest.raises(StructureError):
        expected_months("2026_13_Eng.pdf", 2026)


# ---------------------------------------------------------------- reconciliation
def test_discrepancy_flagged_and_values_preserved():
    rows = [("Total Generation", ["10.0"] * 12 + ["125.0"]),
            ("Thermal Power Plants", ["4.0"] * 12 + ["48.0"]), ("Hydro Power Plants", ["6.0"] * 12 + ["72.0"])]
    p = parse_words(layout(rows))
    mvt = {f.item: f for f in monthly_vs_total(p, ALL)}
    assert mvt["Total Generation"].status == "discrepancy" and mvt["Total Generation"].diff == Decimal("5.0")
    comp = components(p, "Total Generation", ["Thermal Power Plants", "Hydro Power Plants"])
    assert {f.column: f.status for f in comp}["01"] == "ok"
    assert {f.column: f.status for f in comp}["total"] == "discrepancy"
    assert cells(p)[("Total Generation", "total")].value == Decimal("125.0")


def test_missing_month_is_not_a_silent_pass():  # QA repro: month missing vs total
    rows = [("Total Generation", ["1.0"] * 5 + [None] + ["1.0"] * 6 + ["12.0"])]
    (f,) = monthly_vs_total(parse_words(layout(rows)), ALL)
    assert f.status == "discrepancy" and f.diff == Decimal("1.0")


def test_blank_month_within_tolerance_is_labelled_convention():
    rows = [("Solar Power Plants", [None] * 6 + ["1.0"] * 6 + ["6.0"])]
    (f,) = monthly_vs_total(parse_words(layout(rows)), ALL)
    assert f.status == "ok_blank_convention" and f.operands["01"] == "blank"


def test_blank_parent_with_zero_child_not_plain_ok():  # QA repro
    rows = [("Total Generation", [None] * 12 + ["0.0"]), ("Thermal Power Plants", ["0.0"] * 12 + ["0.0"])]
    fs = components(parse_words(layout(rows)), "Total Generation", ["Thermal Power Plants"])
    assert {f.status for f in fs if f.column != "total"} == {"ok_blank_convention"}


def test_blank_parent_with_nonzero_child_is_discrepancy():
    rows = [("Total Generation", [None] + ["1.0"] * 11 + ["11.0"]), ("Thermal Power Plants", ["2.0"] + ["1.0"] * 11 + ["13.0"])]
    fs = {f.column: f.status for f in components(parse_words(layout(rows)), "Total Generation", ["Thermal Power Plants"])}
    assert fs["01"] == "discrepancy"


def test_national_identity_missing_required_rows_not_evaluable():  # QA repro
    rows = [("Total Generation", ["10.0"] * 12 + ["120.0"]), ("Net Consumption", ["10.0"] * 12 + ["120.0"])]
    nat = next(r for r in RULES if r.name == "national_identity")
    (f,) = apply_rule(parse_words(layout(rows, year=2025)), nat, ALL)
    assert f.status == "not_evaluable" and "Net Import/Export" in f.note


def test_national_identity_year_specific_rows():
    base = [("Total Generation", ["10.0"] * 12 + ["120.0"]), ("Net Import/Export", ["1.0"] * 12 + ["12.0"]),
            ("Net Consumption", ["11.0"] * 12 + ["132.0"])]
    nat = next(r for r in RULES if r.name == "national_identity")
    # 1999: no losses rows required -> evaluable and ok
    assert {f.status for f in apply_rule(parse_words(layout(base, year=1999)), nat, ALL)} == {"ok"}
    # 2005: losses row required from 2000
    (f,) = apply_rule(parse_words(layout(base, year=2005)), nat, ALL)
    assert f.status == "not_evaluable"


def test_failed_cell_makes_check_not_evaluable():
    rows = [("Total Generation", ["1.0"] * 12 + ["12.0"])]
    words = layout(rows) + [W("9.9", XS[2] + 3 - 7 + 17, 40, 1)]
    (f,) = monthly_vs_total(parse_words(words), ALL)
    assert f.status == "not_evaluable"


def test_ytd_file_excludes_months_and_flags_values_outside_coverage():
    rows = [("Total Generation", ["1.0"] * 11 + [None] + ["11.0"])]
    p = parse_words(layout(rows, year=2026))
    fs = validate(p, ALL[:11])
    mvt = [f for f in fs if f.check == "monthly_sum_vs_total"]
    assert mvt[0].status == "ok" and mvt[0].period_type == "year_to_date"
    rows2 = [("Total Generation", ["1.0"] * 12 + ["12.0"])]
    fs2 = validate(parse_words(layout(rows2, year=2026)), ALL[:11])
    assert any(f.check == "coverage" and f.status == "discrepancy" for f in fs2)
