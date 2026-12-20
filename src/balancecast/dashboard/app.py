"""Georgia BalanceCast - Streamlit dashboard v0.1 (read-only, accepted GSE actual balances)."""
from __future__ import annotations

import base64
import html
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import APP_VERSION
from . import data as D
from .i18n import LINKEDIN, MONTHS, MONTHS_FULL, country, ind, t
from .theme import (subtitle, CSS, LOGO_SVG, MIX_COLORS, COUNTRY_COLORS, ORANGE, SEQUENTIAL, TEAL, TEAL_FILL, ORANGE_FILL, MUTED, style)

PAGES = ["p_overview", "p_generation", "p_consumption", "p_exchange", "p_trends", "p_data"]
CHART_CFG = {"displaylogo": False, "responsive": True,
             "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"]}


@st.cache_data(show_spinner=False)
def _load() -> pd.DataFrame:
    return D.load_observations()


@st.cache_data(show_spinner=False)
def _coverage() -> dict:
    return D.load_coverage()


def gwh(mwh) -> float | None:
    return None if mwh is None or pd.isna(mwh) else mwh / 1000.0


def fmt(v, nd: int = 1) -> str:
    return "-" if v is None or pd.isna(v) else f"{v:,.{nd}f}".replace(",", " ")


def kpi(col, label: str, value, unit: str, sub: str = "", cls: str = "accent"):
    col.markdown(f'<div class="bc-kpi {cls}" role="group" aria-label="{html.escape(label)}">'
                 f'<div class="lbl">{html.escape(label)}</div>'
                 f'<div class="val">{fmt(value)}<span class="unit">{unit}</span></div>'
                 f'<div class="sub">{html.escape(sub)}</div></div>', unsafe_allow_html=True)


def pct(a, b) -> str:
    if a is None or b is None or b == 0:
        return ""
    d = (a - b) / abs(b) * 100
    return f"{'+' if d >= 0 else '−'}{abs(d):.{2 if abs(d) < 0.1 else 1}f}%"


@st.cache_data
def _avatar_b64() -> str:
    """Author avatar supplied by the owner (assets/author.jpg, 192 px), embedded so no external request is made."""
    p = Path(__file__).resolve().parents[3] / "assets" / "author.jpg"
    return base64.b64encode(p.read_bytes()).decode() if p.exists() else ""


def avatar_img(lang: str, size: int) -> str:
    b = _avatar_b64()
    return (f'<img class="bc-avatar" src="data:image/jpeg;base64,{b}" width="{size}" height="{size}" '
            f'alt="{html.escape(t("author_n", lang))}">') if b else ""


def sidebar():
    qp = st.query_params
    lang_default = qp.get("lang", "ka") if qp.get("lang") in ("ka", "en") else "ka"
    page_default = qp.get("page") if qp.get("page") in PAGES else PAGES[0]
    with st.sidebar:
        st.markdown(f'<div class="bc-brand">{LOGO_SVG}<div><div class="name">Georgia BalanceCast</div>'
                    f'<div class="tag">v{APP_VERSION}</div></div></div>', unsafe_allow_html=True)
        lang = st.radio("Language / ენა", ["ka", "en"], index=0 if lang_default == "ka" else 1, horizontal=True,
                        format_func=lambda x: "ქართული" if x == "ka" else "English", key="lang")
        page = st.radio(t("nav", lang), PAGES, index=PAGES.index(page_default), format_func=lambda p: t(p, lang),
                        key="page")
        st.query_params.update({"lang": lang, "page": page})
        st.markdown("---")
        st.markdown(f'<div class="bc-author">{avatar_img(lang, 56)}<div><div class="t">{t("author_t", lang)}</div>'
                    f'<div class="n">{t("author_n", lang)}</div>'
                    f'<a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer" '
                    f'aria-label="{t("author_n", lang)} - {t("linkedin", lang)}">{t("linkedin", lang)} ↗</a></div></div>',
                    unsafe_allow_html=True)
        st.markdown(f'<p class="bc-note" style="margin-top:10px">{t("independent", lang)}</p>', unsafe_allow_html=True)
    return lang, page


def header(lang: str, snap: D.Snapshot, title_key: str):
    st.markdown(f"# {t(title_key, lang)}")
    m = MONTHS_FULL[lang][snap.latest_month - 1]
    st.markdown(f'<p class="bc-note">{t("latest", lang, m=m, y=snap.latest_year)} · '
                f'{t("snapshot", lang, f=snap.first_year, y=snap.latest_year, r=snap.retrieved_at)}</p>',
                unsafe_allow_html=True)


def year_picker(lang: str, snap: D.Snapshot, first: int, key: str) -> int:
    years = list(range(snap.latest_year, first - 1, -1))
    return st.selectbox(t("year", lang), years, index=0, key=key)


def month_picker(lang: str, key: str) -> int:
    """0 = all months (published annual or year-to-date value); 1-12 = one calendar month."""
    return st.selectbox(t("month", lang), list(range(13)), index=0, key=key,
                        format_func=lambda m: t("all_months", lang) if m == 0 else MONTHS[lang][m - 1])


def month_value(d, indicator: str, year: int, month: int):
    m = D.monthly(d, indicator)
    m = m[(m.year == year) & (m.month == month)]
    return None if m.empty or pd.isna(m.mwh.iloc[0]) else float(m.mwh.iloc[0])


def period_label(lang: str, year: int, period_type: str, last_month: int) -> str:
    if period_type == "year_to_date":
        return t("ytd", lang, m1=MONTHS[lang][0], m2=MONTHS[lang][last_month - 1], y=year)
    return t("full_year", lang, y=year)


def months_published(d, indicator: str, year: int) -> int:
    m = D.monthly(d, indicator)
    m = m[(m.year == year) & m.mwh.notna()]
    return int(m.month.max()) if len(m) else 0


# ---------------------------------------------------------------- overview
def page_overview(d, lang, snap):
    header(lang, snap, "p_overview")
    c1, c2 = st.columns(2)
    with c1:
        year = year_picker(lang, snap, 2000, "ov_year")
    with c2:
        month = month_picker(lang, "ov_month")
    if month:
        overview_month_kpis(d, lang, year, month)
    else:
        overview_period_kpis(d, lang, year)
    overview_monthly_chart(d, lang, year, month)
    c1, c2 = st.columns([3, 2])
    with c1:
        mix_chart(d, lang, last_n=15)
    with c2:
        plants_chart(d, lang, year, snap)


def overview_month_kpis(d, lang, year, month):
    """One calendar month; compared only with the same month of the previous year, and only if both are published."""
    mname = MONTHS[lang][month - 1]
    cols = st.columns(3)
    for col, k, cls in zip(cols, ("gen.total", "demand.net", "exch.net.total"), ("accent", "accent", "orange")):
        v = month_value(d, k, year, month)
        if v is None:
            kpi(col, f"{ind(k, lang)} · {mname} {year}", None, t("gwh", lang),
                t("month_not_published", lang, m=mname, y=year), cls)
            continue
        prev = month_value(d, k, year - 1, month)
        if k == "exch.net.total":
            sub = t("net_import", lang) if v > 0 else (t("net_export", lang) if v < 0 else "")
        else:
            sub = t("vs_same_month", lang, d=pct(v, prev)) if prev is not None else t("no_compare", lang)
        kpi(col, f"{ind(k, lang)} · {mname} {year}", gwh(v), t("gwh", lang), sub, cls)


def overview_period_kpis(d, lang, year):
    ann = {k: D.annual(d, k).set_index("year") for k in ("gen.total", "demand.net", "exch.net.total")}
    pt = ann["gen.total"].loc[year, "period_type"] if year in ann["gen.total"].index else "year"
    last_m = months_published(d, "gen.total", year)
    plabel = period_label(lang, year, pt, last_m)
    cols = st.columns(3)
    for col, k, cls in zip(cols, ("gen.total", "demand.net", "exch.net.total"), ("accent", "accent", "orange")):
        a = ann[k]
        v = gwh(a.loc[year, "mwh"]) if year in a.index else None
        if pt == "year_to_date":
            cur = D.same_period_sum(d, k, year, last_m)
            prev = D.same_period_sum(d, k, year - 1, last_m)
            sub = t("vs_same", lang, d=pct(cur, prev)) if cur is not None and prev is not None and k != "exch.net.total" \
                else (t("no_compare", lang) if k != "exch.net.total" else "")
        else:
            prev = gwh(a.loc[year - 1, "mwh"]) if (year - 1) in a.index and a.loc[year - 1, "period_type"] == "year" else None
            sub = t("vs_prev", lang, d=pct(v, prev)) if prev is not None and k != "exch.net.total" else ""
        if k == "exch.net.total" and v is not None:
            sub = t("net_import", lang) if v > 0 else (t("net_export", lang) if v < 0 else "")
        kpi(col, f"{ind(k, lang)} · {plabel}", v, t("gwh", lang), sub if v is not None else t("not_published", lang), cls)


def overview_monthly_chart(d, lang, year, month):
    st.markdown("&nbsp;")
    fig = go.Figure()
    for k, color, dash, fill in (("gen.total", TEAL, "solid", None), ("demand.net", ORANGE, "dash", None)):
        m = D.monthly(d, k)
        cur = m[m.year == year]
        fig.add_trace(go.Scatter(x=[MONTHS[lang][i - 1] for i in cur.month], y=cur.mwh / 1000, name=ind(k, lang),
                                 mode="lines+markers", line=dict(color=color, width=2.5, dash=dash),
                                 marker=dict(size=7, symbol="circle" if k == "gen.total" else "diamond"),
                                 connectgaps=False,
                                 hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + ind(k, lang) + "</extra>"))
    prevm = D.monthly(d, "gen.total")
    prevm = prevm[prevm.year == year - 1]
    if len(prevm):
        fig.add_trace(go.Bar(x=[MONTHS[lang][i - 1] for i in prevm.month], y=prevm.mwh / 1000,
                             name=t("prev_year_bar", lang, y=year - 1),
                             marker_color="#D6DBE1", hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra></extra>"))
    fig.update_layout(title=dict(text=t("monthly_title", lang, y=year)), barmode="overlay")
    fig.update_yaxes(title=t("gwh", lang), rangemode="tozero")
    fig.data = (fig.data[-1],) + fig.data[:-1] if len(prevm) else fig.data
    if month:
        fig.add_vrect(x0=month - 1.5, x1=month - 0.5, fillcolor=ORANGE_FILL, line_width=0, layer="below")
        fig.update_xaxes(categoryorder="array", categoryarray=MONTHS[lang], range=[-0.5, 11.5])
    st.plotly_chart(style(fig, 380), use_container_width=True, config=CHART_CFG)


def mix_chart(d, lang, last_n: int | None = None):
    mx = D.mix(d)
    if last_n:
        mx = mx.tail(last_n)
    fig = go.Figure()
    xs = mx.year
    for k in D.MIX + ["gen.residual"]:
        vals = mx[k] / 1000
        if vals.notna().sum() == 0 or (k == "gen.residual" and vals.abs().max() < 0.05):
            continue
        fig.add_trace(go.Bar(x=xs, y=vals, name=ind(k, lang), marker_color=MIX_COLORS[k],
                             hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + ind(k, lang) + "</extra>"))
    fig.update_layout(barmode="relative", title=dict(text=t("mix_title", lang)))
    fig.update_yaxes(title=t("gwh", lang))
    fig.update_xaxes(dtick=5 if last_n is None else 2, tickangle=0,
                     range=[int(xs.min()) - 0.8, int(xs.max()) + 0.8])   # keeps the first/last year tick inside
    for y, tot in zip(mx.year[mx.period_type == "year_to_date"], mx["gen.total"][mx.period_type == "year_to_date"]):
        fig.add_annotation(x=y, y=tot / 1000, text="*", showarrow=False, yshift=10, font=dict(size=16, color=MUTED))
    st.plotly_chart(style(fig, 400), use_container_width=True, config=CHART_CFG)
    ytd = mx[mx.period_type == "year_to_date"]
    note = ""
    if len(ytd):
        y = int(ytd.year.iloc[0])
        lm = months_published(d, "gen.total", y)
        note = "*" + t("ytd_marker", lang, y=y, m1=MONTHS[lang][0], m2=MONTHS[lang][lm - 1])
    st.markdown(f'<p class="bc-note">{t("mix_note", lang, ytd=note)}</p>', unsafe_allow_html=True)


def plants_chart(d, lang, year, snap):
    tp = D.top_plants(d, year, 10)
    if tp.empty:
        st.info(t("no_data", lang))
        return
    names = [(r.original_label_ka or r.original_label) if lang == "ka" else r.original_label for r in tp.itertuples()]
    pt = tp.period_type.iloc[0]
    plabel = period_label(lang, year, pt, months_published(d, "gen.total", year))
    fig = go.Figure(go.Bar(x=tp.value_mwh / 1000, y=names, orientation="h", marker_color=TEAL,
                           hovertemplate="%{y}: %{x:,.1f} " + t("gwh", lang) + "<extra></extra>"))
    fig.update_yaxes(autorange="reversed")
    fig.update_xaxes(title=t("gwh", lang), range=[0, float(tp.value_mwh.max()) / 1000 * 1.12])  # last tick inside
    lm = months_published(d, "gen.total", year)
    subtitle(fig, f"{MONTHS[lang][0]}-{MONTHS[lang][lm - 1]} {year}" if pt == "year_to_date" else str(year), right=True)
    fig.update_layout(title=dict(text=t("plants_title", lang, p="").rstrip(", ")))
    st.plotly_chart(style(fig, 420, legend=False, top=88), use_container_width=True, config=CHART_CFG)


# ---------------------------------------------------------------- generation
def page_generation(d, lang, snap):
    header(lang, snap, "p_generation")
    mix_chart(d, lang)
    year = year_picker(lang, snap, 1995, "gen_year")
    c1, c2 = st.columns(2)
    with c1:
        # regulating + seasonal = hydro total (checked to the printed precision); the deregulated (small) HPPs
        # are a subset of seasonal, so they are drawn as an "of which" line, never stacked.
        names = {"gen.hydro.regulated": ("მარეგულირებელი ჰესები", "Regulating HPPs"),
                 "gen.hydro.seasonal": ("სეზონური ჰესები", "Seasonal HPPs"),
                 "gen.hydro.deregulated": ("მ.შ. მცირე (დერეგულირებული) ჰესები", "of which small (deregulated) HPPs")}
        fig = go.Figure()
        for k, color in (("gen.hydro.regulated", TEAL), ("gen.hydro.seasonal", "#5B8A99")):
            m = D.monthly(d, k)
            m = m[m.year == year]
            label = names[k][0 if lang == "ka" else 1]
            fig.add_trace(go.Bar(x=[MONTHS[lang][i - 1] for i in m.month], y=m.mwh / 1000, name=label,
                                 marker_color=color,
                                 hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + label + "</extra>"))
        m = D.monthly(d, "gen.hydro.deregulated")
        m = m[m.year == year]
        label = names["gen.hydro.deregulated"][0 if lang == "ka" else 1]
        fig.add_trace(go.Scatter(x=[MONTHS[lang][i - 1] for i in m.month], y=m.mwh / 1000, name=label,
                                 mode="lines+markers", line=dict(color=ORANGE, width=2, dash="dash"),
                                 connectgaps=False,
                                 hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + label + "</extra>"))
        fig.update_layout(barmode="stack", title=dict(text=f"{t('hydro_split', lang)}, {year}"))
        fig.update_yaxes(title=t("gwh", lang))
        st.plotly_chart(style(fig, 380), use_container_width=True, config=CHART_CFG)
    with c2:
        plants_chart(d, lang, year, snap)
    heatmap(d, lang, "gen.total", "heat_gen")


def heatmap(d, lang, indicator, title_key):
    mm = D.monthly_matrix(d, indicator).dropna(how="all")
    z = mm.values / 1000
    fig = go.Figure(go.Heatmap(z=z, x=MONTHS[lang], y=[str(y) for y in mm.index], colorscale=SEQUENTIAL,
                               hoverongaps=False, colorbar=dict(title=t("gwh", lang), thickness=10),
                               hovertemplate="%{y} %{x}: %{z:,.1f} " + t("gwh", lang) + "<extra></extra>"))
    fig.update_yaxes(autorange="reversed", type="category", dtick=5)
    fig.update_layout(title=dict(text=t(title_key, lang)))
    st.plotly_chart(style(fig, 560, legend=False), use_container_width=True, config=CHART_CFG)


# ---------------------------------------------------------------- consumption
def page_consumption(d, lang, snap):
    header(lang, snap, "p_consumption")
    fig = go.Figure()
    for k, color, dash in (("demand.total_incl_losses", "#5B8A99", "dot"), ("demand.net", TEAL, "solid"),
                           ("loss.plant_and_self", ORANGE, "dash"), ("loss.transmission", "#B8BEC7", "dashdot")):
        a = D.full_years(d, k)
        fig.add_trace(go.Scatter(x=a.year, y=a.mwh / 1000, name=ind(k, lang), mode="lines+markers",
                                 line=dict(color=color, width=2.5, dash=dash), marker=dict(size=5),
                                 hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + ind(k, lang) + "</extra>"))
    fig.update_layout(title=dict(text=t("dem_title", lang)))
    fig.update_yaxes(title=t("gwh", lang), rangemode="tozero")
    st.plotly_chart(style(fig, 420), use_container_width=True, config=CHART_CFG)
    st.markdown(f'<p class="bc-note">{t("dem_note", lang)} {trend_note(d, lang, snap)}</p>', unsafe_allow_html=True)
    heatmap(d, lang, "demand.net", "heat_dem")


def trend_note(d, lang, snap) -> str:
    return t("trend_note", lang, y=snap.latest_year, m1=MONTHS[lang][0], m2=MONTHS[lang][snap.latest_month - 1])


# ---------------------------------------------------------------- exchange
def page_exchange(d, lang, snap):
    header(lang, snap, "p_exchange")
    x = D.exchange(d)
    x = x[x.period_type == "year"]
    fig = go.Figure()
    for c in D.COUNTRIES:
        for flow, sign in (("import", 1), ("export", -1)):
            s = x[(x.country == c) & (x.flow == flow)]
            name = f"{country(c, lang)} · {t(flow, lang)}"
            fig.add_trace(go.Bar(x=s.year, y=sign * s.mwh / 1000, name=country(c, lang), marker_color=COUNTRY_COLORS[c],
                                 marker_pattern_shape="" if flow == "import" else "/", legendgroup=c,
                                 showlegend=flow == "import",
                                 customdata=s.mwh / 1000,
                                 hovertemplate="%{x}: %{customdata:,.1f} " + t("gwh", lang) + "<extra>" + name + "</extra>"))
    net = D.full_years(d, "exch.net.total")
    fig.add_trace(go.Scatter(x=net.year, y=net.mwh / 1000, name=t("net_line", lang), mode="lines+markers",
                             line=dict(color="#23272F", width=2), marker=dict(size=5, symbol="diamond"),
                             hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra></extra>"))
    fig.update_layout(barmode="relative", title=dict(text=t("exch_title", lang)))
    fig.update_yaxes(title=t("gwh", lang))
    st.plotly_chart(style(fig, 460), use_container_width=True, config=CHART_CFG)
    st.markdown(f'<p class="bc-note">{t("exch_note", lang)} {trend_note(d, lang, snap)}</p>', unsafe_allow_html=True)
    year = year_picker(lang, snap, 1995, "ex_year")
    m = D.monthly(d, "exch.net.total")
    m = m[m.year == year]
    colors = [TEAL if (v or 0) >= 0 else ORANGE for v in m.mwh]
    fig2 = go.Figure(go.Bar(x=[MONTHS[lang][i - 1] for i in m.month], y=m.mwh / 1000, marker_color=colors,
                            hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra></extra>"))
    fig2.update_yaxes(title=t("gwh", lang))
    fig2.update_layout(title=dict(text=t("exch_month", lang, y=year)))
    subtitle(fig2, f"+ {t('net_import', lang)} · − {t('net_export', lang)}")
    st.plotly_chart(style(fig2, 360, legend=False, top=88), use_container_width=True, config=CHART_CFG)


# ---------------------------------------------------------------- trends
def page_trends(d, lang, snap):
    header(lang, snap, "p_trends")
    fig = go.Figure()
    for k, color, dash, fill in (("gen.total", TEAL, "solid", "tozeroy"), ("demand.net", ORANGE, "dash", None)):
        a = D.full_years(d, k)
        fig.add_trace(go.Scatter(x=a.year, y=a.mwh / 1000, name=ind(k, lang), mode="lines+markers",
                                 line=dict(color=color, width=2.5, dash=dash), marker=dict(size=5),
                                 fill=fill, fillcolor=TEAL_FILL if fill else None,
                                 hovertemplate="%{x}: %{y:,.1f} " + t("gwh", lang) + "<extra>" + ind(k, lang) + "</extra>"))
    fig.update_layout(title=dict(text=t("trend_title", lang)))
    fig.update_yaxes(title=t("gwh", lang), rangemode="tozero")
    st.plotly_chart(style(fig, 440), use_container_width=True, config=CHART_CFG)
    st.markdown(f'<p class="bc-note">{trend_note(d, lang, snap)} {t("dem_note", lang)}</p>', unsafe_allow_html=True)


# ---------------------------------------------------------------- data & methodology
METHOD = {
    "ka": """
**წყარო.** სს „საქართველოს სახელმწიფო ელექტროსისტემის“ (GSE) მიერ გამოქვეყნებული საქართველოს ელექტროენერგიის ფაქტობრივი ბალანსები (gse.com.ge), 1995 წლიდან ბოლო გამოქვეყნებულ თვემდე. ინგლისური გამოცემა ძირითადია, ქართული გამოცემა დამოუკიდებლად მოწმდება.

**დამუშავება.** თითოეული უჯრა ამოღებულია ცხრილის ბადის მიხედვით და გადამოწმებულია მეორე, დამოუკიდებელი ექსტრაქტორით. მნიშვნელობები ინახება მგვტ·სთ-ში (გამოქვეყნებული მლნ.კვტ·სთ × 1000); ეკრანზე ნაჩვენებია გვტ·სთ-ში. ცარიელი უჯრა რჩება ცარიელად - ნულად არ გარდაიქმნება. ჩანაწერებს თან ახლავს წყაროს URL, SHA-256 და ვერსია.

**ინდიკატორები.** სტრიქონები ინდიკატორებს უკავშირდება მხოლოდ განხილული რეესტრით; გაურკვეველი სტრიქონები არ მიეკუთვნება ინდიკატორს და არ შედის ჯამებში. წლიური ჯამი, წლის დასაწყისიდან ჯამი და თვიური მნიშვნელობები ერთმანეთისგან გამიჯნულია; არასრული წელი სრულ წელს არ ედარება. ჯამი და მისი შემადგენელი ნაწილები ერთად არ ჯამდება.

**ვერსია.** ეს არის ფიქსირებული მდგომარეობა (snapshot); ავტომატური განახლება ჯერ არ არის ჩართული.
""",
    "en": """
**Source.** Actual electricity balances of Georgia published by JSC Georgian State Electrosystem (GSE) (gse.com.ge), from 1995 to the latest published month. The English edition is primary; the Georgian edition is checked independently.

**Processing.** Each cell is extracted by the table grid and cross-checked with a second, independent extractor. Values are stored in MWh (published Mln.kWh × 1000) and shown in GWh. Blank cells stay blank; they are never converted to zero. Each record carries the source URL, SHA-256 and version.

**Indicators.** Rows are linked to indicators only through the reviewed label registry; unresolved rows are not assigned and are excluded from aggregates. Annual totals, year-to-date totals and monthly values are kept apart; a partial year is never compared with a full year. A total is never added to its own components.

**Version.** This is a fixed snapshot; automatic updates are not yet enabled.
""",
}


def page_data(d, lang, snap):
    header(lang, snap, "p_data")
    st.markdown(METHOD[lang])
    st.markdown(f'<p class="bc-note">{t("coming", lang)}</p>', unsafe_allow_html=True)
    cov = _coverage()
    yrs = cov.get("years", cov)
    rows = []
    for y in sorted(yrs, key=int):
        e = yrs[y]
        m = e.get("months")
        rows.append({t("year", lang): int(y), t("months_pub", lang): len(m) if isinstance(m, (list, dict)) else m,
                     "EN SHA-256": (e.get("sha256") or "")[:12]})
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, height=260)
    st.markdown(f"### {t('download', lang)}")
    c1, c2 = st.columns(2)
    y0, y1 = c1.select_slider(t("year", lang), options=list(range(snap.first_year, snap.latest_year + 1)),
                              value=(snap.latest_year - 4, snap.latest_year), key="dl_years")
    inds = ["gen.total", "gen.thermal.total", "gen.hydro.total", "gen.wind.total", "gen.solar.total", "demand.net",
            "demand.total_incl_losses", "exch.net.total"]
    sel = c2.multiselect(t("indicators", lang), inds, default=inds[:3] + ["demand.net", "exch.net.total"],
                         format_func=lambda k: ind(k, lang), key="dl_inds")
    out = d[(d.reference_year.between(y0, y1)) & (d.indicator_id.isin(sel)) & d.entity_id.isna()]
    out = out[["reference_year", "reference_month", "period_type", "indicator_id", "original_label", "value_mwh",
               "cell_status", "quality_flags", "source_url", "source_document_sha256", "record_id"]]
    st.markdown(f'<p class="bc-note">{t("download_note", lang)} {t("source", lang)}</p>', unsafe_allow_html=True)
    st.download_button(t("download", lang), out.to_csv(index=False).encode("utf-8"),
                       file_name=f"balancecast_gse_actual_{y0}_{y1}.csv", mime="text/csv")


def main():
    st.set_page_config(page_title="Georgia BalanceCast", page_icon="⚡", layout="wide",
                       initial_sidebar_state="auto")
    st.markdown(CSS, unsafe_allow_html=True)
    d = _load()
    snap = D.snapshot(d)
    lang, page = sidebar()
    {"p_overview": page_overview, "p_generation": page_generation, "p_consumption": page_consumption,
     "p_exchange": page_exchange, "p_trends": page_trends, "p_data": page_data}[page](d, lang, snap)
    st.markdown("---")
    st.markdown(f'<p class="bc-note bc-foot-author">{avatar_img(lang, 32)}{t("author_t", lang)}: <b>{t("author_n", lang)}</b> · '
                f'<a href="{LINKEDIN}" target="_blank" rel="noopener noreferrer">{t("linkedin", lang)} ↗</a></p>',
                unsafe_allow_html=True)
    st.markdown(f'<p class="bc-note">{t("source", lang)} {t("independent", lang)} '
                f'v{APP_VERSION} · {snap.parser_version} · {snap.records:,} records</p>', unsafe_allow_html=True)
