"""Visual identity of metascience studio: a research notebook on graph paper.

Prussian-blue ink on cool millimetre paper, Literata for headings and
Atkinson Hyperlegible for everything people read and click. A marker yellow
is kept for integrity signals only. The sister studios of scicomm and
image-archive have identities of their own.
"""

from __future__ import annotations

from typing import Any

__all__ = ["COLOURS", "CSS", "PALETTE", "STREAMLIT_FLAGS", "altair_theme"]

COLOURS = {
    "paper": "#F5F8F7",
    "grid": "#DCE7E3",
    "ink": "#16324A",
    "pen": "#1F5F8B",
    "sage": "#E6EEEA",
    "marker": "#E3A600",
    "muted": "#5B6B78",
}

#: Categorical colours of charts: inks and pigments of a field notebook. The marker yellow
#: is left out on purpose: it only marks integrity signals.
PALETTE = ["#1F5F8B", "#6BA292", "#8E5572", "#3D7A3D", "#9DB4C8", "#B5651D", "#4B5A66", "#7A6FA8"]

#: Options for ``streamlit run`` that set the base theme before any CSS loads.
STREAMLIT_FLAGS = [
    "--theme.base=light",
    f"--theme.primaryColor={COLOURS['pen']}",
    f"--theme.backgroundColor={COLOURS['paper']}",
    f"--theme.secondaryBackgroundColor={COLOURS['sage']}",
    f"--theme.textColor={COLOURS['ink']}",
    "--server.showEmailPrompt=false",
    "--browser.gatherUsageStats=false",
]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Literata:opsz,wght@7..72,500;7..72,700&display=swap');

.stApp *:not([data-testid="stIconMaterial"]):not(code):not(pre *) {{
  font-family: "Atkinson Hyperlegible", "Segoe UI", system-ui, sans-serif;
}}
.stApp h1, .stApp h2, .stApp h3, .stApp h1 *, .stApp h2 *, .stApp h3 * {{
  font-family: "Literata", Georgia, "Times New Roman", serif !important;
  color: {COLOURS["ink"]};
  letter-spacing: -0.01em;
}}
h1 {{ font-weight: 700; font-size: 2.3rem; }}
h2 {{ font-weight: 600; font-size: 1.55rem; }}
h3 {{ font-weight: 500; font-size: 1.2rem; }}

/* The one memorable thing: millimetre paper behind the work. */
[data-testid="stAppViewContainer"] {{
  background-color: {COLOURS["paper"]};
  background-image:
    linear-gradient({COLOURS["grid"]} 1px, transparent 1px),
    linear-gradient(90deg, {COLOURS["grid"]} 1px, transparent 1px);
  background-size: 24px 24px;
}}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ max-width: 1180px; }}
[data-testid="stSidebar"] {{ border-right: 2px solid {COLOURS["ink"]}; }}

/* Tables and charts sit on clean paper, like plots pasted into the notebook. */
[data-testid="stDataFrame"], [data-testid="stVegaLiteChart"], [data-testid="stForm"] {{
  background: #FFFFFF;
  border: 1px solid {COLOURS["grid"]};
  padding: 6px;
}}
.stTabs [data-baseweb="tab"] {{ font-weight: 700; }}
.stTabs [aria-selected="true"] {{ color: {COLOURS["pen"]}; }}
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricValue"] * {{
  font-family: "Literata", Georgia, serif !important; color: {COLOURS["ink"]};
  font-size: 1.7rem;
}}
[data-testid="stCaptionContainer"] {{ color: {COLOURS["muted"]}; }}
/* Integrity signals are marked the way a reader marks a page: with a highlighter. */
.ms-signal {{
  background: linear-gradient(transparent 55%, {COLOURS["marker"]}80 55%);
  font-weight: 700; padding: 0 2px;
}}
:focus-visible {{ outline: 3px solid {COLOURS["marker"]} !important; outline-offset: 2px; }}
</style>
"""


def altair_theme() -> dict[str, Any]:
    """Altair theme of the studio: notebook inks, quiet axes, legible labels."""
    font = "Atkinson Hyperlegible, Segoe UI, sans-serif"
    return {
        "config": {
            "background": "#FFFFFF",
            "font": font,
            "range": {"category": PALETTE},
            "mark": {"color": COLOURS["pen"]},
            "bar": {"color": COLOURS["pen"]},
            "axis": {
                "labelColor": COLOURS["ink"],
                "titleColor": COLOURS["muted"],
                "domainColor": COLOURS["ink"],
                "gridColor": COLOURS["grid"],
                "tickColor": COLOURS["ink"],
                "labelFontSize": 11,
                "titleFontWeight": "normal",
            },
            "legend": {"labelColor": COLOURS["ink"], "titleColor": COLOURS["muted"]},
            "title": {"font": "Literata, Georgia, serif", "color": COLOURS["ink"], "fontSize": 15,
                      "fontWeight": 600, "anchor": "start"},  # fmt: skip
            "view": {"stroke": None},
        }
    }
