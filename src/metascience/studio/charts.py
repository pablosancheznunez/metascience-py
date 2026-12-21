"""Charts of the studio, built with Altair (installed with Streamlit).

Each function takes the table an analysis returns and gives an Altair chart,
so the charts can also be used in a notebook.
"""

from __future__ import annotations

from typing import Any, cast

import altair as alt
import networkx as nx
import pandas as pd

__all__ = ["bars", "bradford_curve", "lotka_plot", "network", "oa_by_year", "per_year", "thematic"]

OA_COLOURS = {
    "diamond": "#6a3d9a",
    "gold": "#e6ab02",
    "hybrid": "#66a61e",
    "green": "#1b9e77",
    "bronze": "#a6761d",
    "closed": "#999999",
}


def per_year(works: pd.DataFrame, title: str = "") -> alt.Chart:
    """Works per year."""
    d = works.dropna(subset=["year"]).groupby("year").size().rename("works").reset_index()
    return (
        alt.Chart(d, title=title)
        .mark_bar()
        .encode(
            x=alt.X("year:O", title=None), y=alt.Y("works:Q", title=None), tooltip=["year", "works"]
        )
    )


def bars(table: pd.DataFrame, label: str, value: str, title: str = "", top: int = 20) -> alt.Chart:
    """Horizontal bars of the ``top`` rows, largest first."""
    d = table.nlargest(top, value)
    return (
        alt.Chart(d, title=title)
        .mark_bar()
        .encode(
            y=alt.Y(f"{label}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=170)),
            x=alt.X(f"{value}:Q", title=None),
            tooltip=list(d.columns[:4]),
        )
    )


def oa_by_year(breakdown: pd.DataFrame, title: str = "") -> alt.Chart:
    """Stacked shares of open access status per year (``oa_breakdown(by="year")``)."""
    statuses = [c for c in OA_COLOURS if c in breakdown.columns]
    d = breakdown.reset_index().melt(
        id_vars="year", value_vars=statuses, var_name="status", value_name="share"
    )
    return (
        alt.Chart(d, title=title)
        .mark_bar()
        .encode(
            x=alt.X("year:O", title=None),
            y=alt.Y("share:Q", stack="normalize", axis=alt.Axis(format="%"), title=None),
            color=alt.Color(
                "status:N",
                scale=alt.Scale(domain=statuses, range=[OA_COLOURS[s] for s in statuses]),
                sort=statuses,
            ),
            order=alt.Order("status_order:Q"),
            tooltip=["year", "status", alt.Tooltip("share:Q", format=".1%")],
        )
        .transform_calculate(status_order=f"indexof({statuses}, datum.status)")
    )


def bradford_curve(table: pd.DataFrame, title: str = "") -> alt.Chart:
    """Cumulative works against the rank of sources, coloured by Bradford zone."""
    return (
        alt.Chart(table, title=title)
        .mark_circle(size=40)
        .encode(
            x=alt.X("rank:Q", scale=alt.Scale(type="log"), title="rank (log)"),
            y=alt.Y("cumulative:Q", title="cumulative works"),
            color=alt.Color("zone:N"),
            tooltip=["source", "n", "rank", "zone"],
        )
    )


def lotka_plot(table: pd.DataFrame, title: str = "") -> alt.Chart:
    """Observed and expected share of authors with 1, 2, 3... works (log scales)."""
    d = table.melt(
        id_vars="n_works", value_vars=["share", "expected"], var_name="series", value_name="value"
    )
    d = d[d["value"] > 0]
    return (
        alt.Chart(d, title=title)
        .mark_line(point=True)
        .encode(
            x=alt.X("n_works:Q", scale=alt.Scale(type="log"), title="works per author"),
            y=alt.Y("value:Q", scale=alt.Scale(type="log"), title="share of authors"),
            color="series:N",
            tooltip=["n_works", "series", alt.Tooltip("value:Q", format=".3f")],
        )
    )


def thematic(
    themes: pd.DataFrame,
    title: str = "",
    *,
    x_title: str = "centrality (relevance)",
    y_title: str = "density (development)",
    legend: str = "quadrant",
) -> alt.LayerChart:
    """Strategic diagram: centrality against density, bubble size by frequency."""
    d = themes.copy()
    x0, y0 = float(d["centrality"].median()), float(d["density"].median())
    base = alt.Chart(d, title=title)
    points = base.mark_circle(opacity=0.6).encode(
        x=alt.X("centrality:Q", title=x_title),
        y=alt.Y("density:Q", title=y_title),
        size=alt.Size("frequency:Q", legend=None, scale=alt.Scale(range=[200, 3000])),
        color=alt.Color("quadrant:N", title=legend),
        tooltip=["label", "quadrant", "n_items", "frequency",
                 alt.Tooltip("centrality:Q", format=".3f"), alt.Tooltip("density:Q", format=".3f")],
    )  # fmt: skip
    text = base.mark_text(fontSize=11, dy=-14).encode(
        x="centrality:Q", y="density:Q", text="label:N"
    )
    rules = alt.Chart(pd.DataFrame({"x": [x0], "y": [y0]}))
    v = rules.mark_rule(strokeDash=[4, 4], color="#888").encode(x="x:Q")
    h = rules.mark_rule(strokeDash=[4, 4], color="#888").encode(y="y:Q")
    return alt.layer(points, text, v, h).properties(height=480)


def network(
    edges: pd.DataFrame,
    communities: pd.DataFrame | None = None,
    *,
    title: str = "",
    seed: int = 0,
    labels: int = 30,
) -> alt.LayerChart:
    """Draw a network: nodes placed with a force layout, coloured by cluster, sized by strength.

    Only the ``labels`` strongest nodes are labelled; the rest show their name on hover.
    """
    g = nx.Graph()
    for s, t, w in edges[["source", "target", "weight"]].itertuples(index=False, name=None):
        g.add_edge(str(s), str(t), weight=float(w))
    if g.number_of_nodes() == 0:
        return cast(alt.LayerChart, alt.layer(alt.Chart(pd.DataFrame({"x": []})).mark_point()))
    pos: dict[Any, Any] = nx.spring_layout(
        g, seed=seed, weight="weight", k=2.0 / max(g.number_of_nodes(), 1) ** 0.5, iterations=100
    )
    strength = dict(g.degree(weight="weight"))
    cluster = (
        dict(zip(communities["node"].astype(str), communities["cluster"], strict=True))
        if communities is not None
        else {}
    )
    nodes = pd.DataFrame(
        {
            "node": list(pos),
            "x": [float(p[0]) for p in pos.values()],
            "y": [float(p[1]) for p in pos.values()],
            "strength": [strength[n] for n in pos],
            "cluster": [str(cluster.get(n, "")) for n in pos],
        }
    )
    lines = pd.DataFrame(
        [
            {"edge": i, "x": float(pos[a][0]), "y": float(pos[a][1]), "weight": d["weight"]}
            for i, (a, b, d) in enumerate(g.edges(data=True))
        ]
        + [
            {"edge": i, "x": float(pos[b][0]), "y": float(pos[b][1]), "weight": d["weight"]}
            for i, (a, b, d) in enumerate(g.edges(data=True))
        ]
    )
    axis = alt.Axis(labels=False, ticks=False, grid=False, title=None, domain=False)
    links = (
        alt.Chart(lines)
        .mark_line(color="#bbbbbb", opacity=0.5)
        .encode(
            x=alt.X("x:Q", axis=axis),
            y=alt.Y("y:Q", axis=axis),
            detail="edge:N",
            strokeWidth=alt.StrokeWidth("weight:Q", legend=None, scale=alt.Scale(range=[0.3, 3])),
        )
    )
    dots = (
        alt.Chart(nodes)
        .mark_circle(opacity=0.85)
        .encode(
            x="x:Q",
            y="y:Q",
            size=alt.Size("strength:Q", legend=None, scale=alt.Scale(range=[40, 900])),
            color=alt.Color("cluster:N", legend=alt.Legend(title="cluster")),
            tooltip=["node", "cluster", alt.Tooltip("strength:Q", format=".1f")],
        )
    )
    named = nodes.nlargest(labels, "strength")
    text = alt.Chart(named).mark_text(fontSize=10, dy=-9).encode(x="x:Q", y="y:Q", text="node:N")
    return alt.layer(links, dots, text, title=title).properties(height=560)
