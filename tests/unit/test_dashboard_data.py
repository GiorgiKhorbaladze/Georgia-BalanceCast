"""Dashboard v0.1: values shown must be traceable to accepted records (Issue #3 acceptance)."""
import math

import pandas as pd
import pytest

from balancecast.dashboard import data as D


@pytest.fixture(scope="module")
def d():
    return D.load_observations()


def raw(d, ind, year, month=None, period=None):
    r = d[(d.indicator_id == ind) & (d.reference_year == year) & d.entity_id.isna()]
    r = r[r.period_type == "month"] if month else r[r.period_type.isin(["year", "year_to_date"])]
    if month:
        r = r[r.reference_month == month]
    assert len(r) == 1
    return r.iloc[0]


def test_snapshot_latest_month_and_boundaries(d):
    s = D.snapshot(d)
    assert (s.latest_year, s.latest_month, s.first_year, s.records) == (2026, 11, 1995, 20280)


def test_2026_is_year_to_date_and_december_is_a_gap(d):
    a = D.annual(d, "gen.total").set_index("year")
    assert a.loc[2026, "period_type"] == "year_to_date"
    assert a.loc[2026, "mwh"] == float(raw(d, "gen.total", 2026)["value_mwh"]) == 12663800.0
    m = D.monthly(d, "gen.total")
    dec = m[(m.year == 2026) & (m.month == 12)]
    assert len(dec) == 1 and math.isnan(dec.mwh.iloc[0])           # blank stays a gap, never 0
    assert 2026 not in set(D.full_years(d, "gen.total").year)       # partial year never in annual trends


def test_same_period_comparison_refuses_missing_months(d):
    assert D.same_period_sum(d, "gen.total", 2026, 12) is None
    v = D.same_period_sum(d, "gen.total", 2026, 11)
    m = D.monthly(d, "gen.total")
    assert v == m[(m.year == 2026) & (m.month <= 11)].mwh.sum()


def test_historical_boundaries(d):
    assert D.full_years(d, "gen.total").year.min() == 1995
    assert D.full_years(d, "demand.net").year.min() == 2000          # 1995-1999 row unresolved, not used
    assert D.full_years(d, "demand.total_incl_losses").year.min() == 2008


def test_net_exchange_sign_is_import_minus_export(d):
    for y in (2008, 2016, 2024):
        net = raw(d, "exch.net.total", y)["value_mwh"]
        imp = sum(raw(d, f"exch.{c}.import", y)["value_mwh"] for c in D.COUNTRIES)
        exp = sum(raw(d, f"exch.{c}.export", y)["value_mwh"] for c in D.COUNTRIES)
        assert abs(net - (imp - exp)) <= 200          # published 0.1 GWh precision per term


def test_mix_residual_never_adds_total_to_components(d):
    mx = D.mix(d).set_index("year")
    shown = mx[D.MIX].sum(axis=1, min_count=1) + mx["gen.residual"]
    assert (shown - mx["gen.total"]).abs().max() < 1e-6
    assert mx.loc[2024, "gen.residual"] == pytest.approx(77560.0)  # unmapped (2016-2025 wind row, D-015)
    assert math.isnan(mx.loc[2024, "gen.wind.total"])               # not invented


def test_hydro_subset_is_not_stacked(d):
    t = D.monthly(d, "gen.hydro.total").set_index(["year", "month"]).mwh
    r = D.monthly(d, "gen.hydro.regulated").set_index(["year", "month"]).mwh
    s = D.monthly(d, "gen.hydro.seasonal").set_index(["year", "month"]).mwh
    de = D.monthly(d, "gen.hydro.deregulated").set_index(["year", "month"]).mwh
    assert (r + s - t).dropna().abs().max() <= 100                  # regulating + seasonal = total
    assert ((de - s).dropna() <= 100).all()                         # deregulated is a subset of seasonal


def test_top_plants_are_published_values(d):
    tp = D.top_plants(d, 2025, 3)
    assert tp.value_mwh.notna().all() and tp.value_mwh.is_monotonic_decreasing
    assert tp.entity_id.notna().all()


def test_app_pages_render_without_exceptions():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    entry = str(Path(D.ROOT) / "streamlit_app.py")
    for lang in ("ka", "en"):
        for page in ("p_overview", "p_generation", "p_consumption", "p_exchange", "p_trends", "p_data"):
            at = AppTest.from_file(entry, default_timeout=60)
            at.query_params["lang"] = lang
            at.query_params["page"] = page
            at.run()
            assert not at.exception, (lang, page, at.exception)


def test_overview_month_selector_blank_is_not_zero():
    """QA round 1, P2-1: a single month can be selected; Dec 2026 is unpublished and must not show 0."""
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest
    from pathlib import Path
    entry = str(Path(D.ROOT) / "streamlit_app.py")
    for lang, blank_txt, cmp_txt in (("ka", "არ არის გამოქვეყნებული", "წინა წლის იმავე თვესთან"),
                                     ("en", "is not published", "vs same month of previous year")):
        at = AppTest.from_file(entry, default_timeout=60)
        at.query_params["lang"] = lang
        at.query_params["page"] = "p_overview"
        at.run()
        at.selectbox(key="ov_year").set_value(2026).run()
        at.selectbox(key="ov_month").set_value(12).run()
        assert not at.exception
        html = " ".join(m.value for m in at.markdown)
        assert html.count(blank_txt) >= 3 and "0.0" not in html.split(blank_txt)[0][-200:]
        at.selectbox(key="ov_month").set_value(11).run()
        html = " ".join(m.value for m in at.markdown)
        assert cmp_txt in html and blank_txt not in html
        at.selectbox(key="ov_month").set_value(0).run()
        assert "(" in " ".join(m.value for m in at.markdown) and not at.exception


def test_month_value_blank_vs_published():
    from balancecast.dashboard.app import month_value
    d = D.load_observations()
    assert month_value(d, "gen.total", 2026, 12) is None
    assert month_value(d, "gen.total", 2026, 11) > 0


def test_author_avatar_is_embedded():
    pytest.importorskip("streamlit")
    from balancecast.dashboard.app import avatar_img
    tag = avatar_img("en", 56)
    assert tag.startswith('<img class="bc-avatar" src="data:image/jpeg;base64,') and 'alt="Giorgi Khorbaladze"' in tag
