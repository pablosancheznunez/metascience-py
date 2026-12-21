"""Figures for papers that the shared drawing (:mod:`metascience.paper`) does not make.

:func:`three_field_figure` draws the three-field plot of :func:`metascience.three_fields`
(as in bibliometrix): authors, keywords and journals in three columns, each item
a bar as tall as its works, and bands between items that go together. Black and
greys, 300 dpi PNG and SVG, ready for a journal.
"""

from __future__ import annotations

import io
from collections import defaultdict

import pandas as pd

from ..paper import Figure

__all__ = ["FIELD_NAMES", "three_field_figure"]

FIELD_NAMES = {
    "author_names": ("Autores", "Authors"),
    "keywords": ("Palabras clave", "Keywords"),
    "source": ("Revistas", "Journals"),
    "countries": ("Países", "Countries"),
    "institution_names": ("Instituciones", "Institutions"),
    "topic": ("Temas", "Topics"),
}


def _short(text: str, size: int = 34) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= size else text[: size - 1] + "…"


def three_field_figure(
    links: pd.DataFrame, *, title: str = "", lang: str = "en", note: str = ""
) -> Figure | None:
    """Draw the links of :func:`metascience.three_fields`; ``None`` when there are none."""
    if links.empty:
        return None
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import PathPatch, Rectangle
    from matplotlib.path import Path

    rows = list(zip(links["from_field"], links["from"], links["to_field"], links["to"],
                    links["weight"], strict=True))  # fmt: skip
    fields = list(dict.fromkeys([*links["from_field"], *links["to_field"]]))
    targets = set(links["to_field"])
    order = [f for f in fields if f not in targets] + [f for f in fields if f in targets]
    size: dict[tuple[str, str], float] = defaultdict(float)
    out_w: dict[tuple[str, str], float] = defaultdict(float)
    in_w: dict[tuple[str, str], float] = defaultdict(float)
    for ff, fv, tf, tv, w in rows:
        out_w[(ff, fv)] += w
        in_w[(tf, tv)] += w
    for key in set(out_w) | set(in_w):
        size[key] = max(out_w[key], in_w[key])
    gap = 0.012
    columns = {f: sorted([k for k in size if k[0] == f], key=lambda k: -size[k]) for f in order}
    scale = min((1 - gap * (len(v) - 1)) / sum(size[k] for k in v) for v in columns.values() if v)
    top: dict[tuple[str, str], float] = {}
    for keys in columns.values():
        y = 1.0
        for k in keys:
            top[k] = y
            y -= size[k] * scale + gap
    width = 0.035
    xs = {f: i for i, f in enumerate(order)}
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    ax.set_xlim(-0.75, len(order) - 0.25)
    ax.set_ylim(min(top[k] - size[k] * scale for k in top) - 0.03, 1.06)
    ax.axis("off")
    used_out: dict[tuple[str, str], float] = defaultdict(float)
    used_in: dict[tuple[str, str], float] = defaultdict(float)
    for ff, fv, tf, tv, w in sorted(rows, key=lambda r: -r[4]):
        a, b = (ff, fv), (tf, tv)
        h = w * scale
        x0, x1 = xs[a[0]] + width / 2, xs[b[0]] - width / 2
        y0 = top[a] - used_out[a]
        y1 = top[b] - used_in[b]
        used_out[a] += h
        used_in[b] += h
        mid = (x0 + x1) / 2
        verts = [(x0, y0), (mid, y0), (mid, y1), (x1, y1),
                 (x1, y1 - h), (mid, y1 - h), (mid, y0 - h), (x0, y0 - h), (x0, y0)]  # fmt: skip
        curve = [Path.CURVE4] * 3
        codes = [Path.MOVETO, *curve, Path.LINETO, *curve, Path.CLOSEPOLY]
        band = PathPatch(Path(verts, codes), facecolor="#9A9A9A", edgecolor="none", alpha=0.35)
        ax.add_patch(band)
    for (f, item), y in top.items():
        h = size[(f, item)] * scale
        x = xs[f]
        bar = Rectangle((x - width / 2, y - h), width, h, facecolor="#333333", edgecolor="none")
        ax.add_patch(bar)
        first, last = x == 0, x == len(order) - 1
        where = -width if first else width
        halo = {"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 0.6}
        ax.text(x + where, y - h / 2, _short(item), ha="right" if first else "left", va="center",
                fontsize=6.5, zorder=3, bbox=None if first or last else halo)  # fmt: skip
    i = 0 if lang == "es" else 1
    for f, x in xs.items():
        name = FIELD_NAMES.get(f, (f.replace("_", " ").capitalize(),) * 2)[i]
        ax.text(x, 1.045, name, ha="center", va="bottom", fontsize=9, fontweight="bold")
    png, svg = io.BytesIO(), io.BytesIO()
    fig.savefig(png, format="png", dpi=300, bbox_inches="tight")
    fig.savefig(svg, format="svg", bbox_inches="tight")
    plt.close(fig)
    return Figure(title, png.getvalue(), svg.getvalue(), note)
