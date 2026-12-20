"""Design tokens and the single Plotly styling function (TASK-002, Issue #3)."""
from __future__ import annotations

TEAL = "#0C4F62"        # primary: actual values
ORANGE = "#F47B35"      # secondary / highlight / comparison
LIGHT_GRAY = "#E4E7EB"
YELLOW = "#EABF42"
CANVAS = "#F5F6F8"
CARD = "#FFFFFF"
BORDER = "#E5E7EB"
INK = "#23272F"
MUTED = "#667085"
GRID = "#EEF0F3"
TEAL_FILL = "rgba(12,79,98,0.12)"
ORANGE_FILL = "rgba(244,123,53,0.14)"

FONT = "Noto Sans Georgian, Noto Sans, Segoe UI, Helvetica, Arial, sans-serif"

# Category colours (mix): thermal orange, hydro teal, wind gray-blue, solar yellow, residual light gray.
MIX_COLORS = {"gen.thermal.total": ORANGE, "gen.hydro.total": TEAL, "gen.wind.total": "#5B8A99",
              "gen.solar.total": YELLOW, "gen.residual": "#B8BEC7"}
COUNTRY_COLORS = {"ru": TEAL, "az": ORANGE, "am": "#5B8A99", "tr": YELLOW}
SEQUENTIAL = [[0.0, "#EAF2F4"], [0.5, "#5B8A99"], [1.0, TEAL]]


def style(fig, height: int = 380, legend: bool = True, top: int = 64):
    """Apply the BalanceCast chart theme in place and return the figure."""
    fig.update_layout(
        height=height, paper_bgcolor=CARD, plot_bgcolor=CARD,
        font=dict(family=FONT, size=13, color=INK),
        margin=dict(l=10, r=18, t=top, b=12),
        title=dict(x=0, xanchor="left", y=0.98, yanchor="top", font=dict(size=15, color=INK)),
        hoverlabel=dict(bgcolor=CARD, bordercolor=BORDER, font=dict(family=FONT, color=INK)),
        showlegend=legend,
        legend=dict(orientation="h", yref="container", yanchor="bottom", y=0.01, x=0, title=None, font=dict(size=12)),
        bargap=0.25, separators=". ",
    )
    fig.update_xaxes(showgrid=False, linecolor=BORDER, tickfont=dict(color=MUTED), title_font=dict(color=MUTED),
                     automargin=True)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=BORDER, linecolor=BORDER, tickfont=dict(color=MUTED),
                     title_font=dict(color=MUTED), automargin=True)
    return fig


CSS = f"""
<style>
.stApp {{ background: {CANVAS}; }}
.block-container {{ padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1280px; }}
h1, h2, h3 {{ color: {INK}; font-weight: 650; letter-spacing: -0.01em; }}
h1 {{ font-size: 1.55rem !important; }} h2 {{ font-size: 1.2rem !important; }} h3 {{ font-size: 1.02rem !important; }}
[data-testid="stSidebar"] {{ background: {CARD}; border-right: 1px solid {BORDER}; }}
div[data-testid="stPlotlyChart"], .bc-card {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px;
  padding: 0 6px; overflow: hidden; box-shadow: 0 1px 2px rgba(16,24,40,0.04); }}
.bc-kpi {{ background: {CARD}; border: 1px solid {BORDER}; border-radius: 12px; padding: 14px 16px; height: 100%;
  box-shadow: 0 1px 2px rgba(16,24,40,0.04); }}
.bc-kpi .lbl {{ color: {MUTED}; font-size: 0.82rem; margin-bottom: 4px; }}
.bc-kpi .val {{ color: {INK}; font-size: 1.55rem; font-weight: 650; line-height: 1.2; }}
.bc-kpi .unit {{ color: {MUTED}; font-size: 0.85rem; font-weight: 500; margin-left: 4px; }}
.bc-kpi .sub {{ color: {MUTED}; font-size: 0.78rem; margin-top: 6px; }}
.bc-kpi.accent {{ border-top: 3px solid {TEAL}; }} .bc-kpi.orange {{ border-top: 3px solid {ORANGE}; }}
.bc-note {{ color: {MUTED}; font-size: 0.82rem; }}
.bc-brand {{ display:flex; align-items:center; gap:10px; margin: 2px 0 10px 0; }}
.bc-brand .name {{ font-weight: 700; color: {INK}; font-size: 1.05rem; line-height:1.1; }}
.bc-brand .tag {{ color: {MUTED}; font-size: 0.75rem; }}
.bc-author {{ border: 1px solid {BORDER}; border-radius: 12px; padding: 12px; background: {CANVAS};
  display: flex; gap: 12px; align-items: center; }}
.bc-avatar {{ border-radius: 50%; flex: none; object-fit: cover; }}
.bc-foot-author {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
.bc-author .t {{ color: {MUTED}; font-size: 0.75rem; }} .bc-author .n {{ color: {INK}; font-weight: 650; }}
.bc-author a {{ color: {TEAL}; font-weight: 600; text-decoration: none; }}
.bc-author a:hover, .bc-author a:focus {{ text-decoration: underline; }}
a:focus-visible, button:focus-visible {{ outline: 2px solid {ORANGE} !important; outline-offset: 2px; }}
[data-testid="stSidebar"] .bc-note {{ font-size: 0.76rem; line-height: 1.35; }}
@media (max-width: 640px) {{
  .block-container {{ padding-left: 0.8rem; padding-right: 0.8rem; }}
  .bc-kpi .val {{ font-size: 1.3rem; }}
  h1 {{ font-size: 1.3rem !important; }}
}}
</style>
"""

LOGO_SVG = f"""<svg width="34" height="34" viewBox="0 0 34 34" role="img" aria-label="BalanceCast">
<rect x="1" y="1" width="32" height="32" rx="8" fill="{TEAL}"/>
<rect x="8" y="15" width="4" height="11" rx="1.5" fill="#FFFFFF"/>
<rect x="15" y="9" width="4" height="17" rx="1.5" fill="#FFFFFF"/>
<rect x="22" y="12" width="4" height="14" rx="1.5" fill="{ORANGE}"/>
</svg>"""


def subtitle(fig, text: str, right: bool = False):
    """Small second line under the chart title (an annotation; multi-line titles clip in Plotly)."""
    fig.add_annotation(text=text, xref="paper", yref="paper", x=1 if right else 0, y=1.0, xanchor="right" if right else "left", yanchor="bottom",
                       yshift=6, showarrow=False, font=dict(size=11, color=MUTED), align="left")
    return fig
