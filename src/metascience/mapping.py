"""Science mapping: networks, themes and the laws of bibliometrics.

Everything works on the table of :func:`metascience.fetch_works` (or of
:func:`metascience.enrich` for Web of Science and Scopus exports), and every
network is an edge table, ``source``, ``target``, ``weight``, that any tool
reads and :func:`export_network` writes for VOSviewer, Pajek or Gephi.

* **Who and what goes together**: :func:`cooccurrence` of keywords, topics,
  authors, institutions or countries in the same work, and
  :func:`collaboration` (co-authorship at any level).
* **The intellectual base**: :func:`cocitation` (Small, 1973) and
  :func:`coupling` (Kessler, 1963); :func:`local_citations` and
  :func:`historiograph` (Garfield, 2004) for the works the set itself cites.
* **Themes**: :func:`clusters`, :func:`thematic_map` (Callon's centrality and
  density; Cobo et al., 2011) and :func:`thematic_evolution` across periods.
* **Distributions**: :func:`frequencies`, :func:`bradford` (core sources)
  and :func:`lotka` (author productivity).
* **Three fields**: :func:`three_fields`, the links for a Sankey diagram of,
  say, authors, keywords and sources.

References
----------
- Aria, M. & Cuccurullo, C. (2017). bibliometrix: An R-tool for comprehensive
  science mapping analysis. Journal of Informetrics, 11(4), 959-975.
- Callon, M., Courtial, J. P. & Laville, F. (1991). Co-word analysis as a tool
  for describing the network of interactions between basic and technological
  research. Scientometrics, 22(1), 155-205.
- Cobo, M. J., López-Herrera, A. G., Herrera-Viedma, E. & Herrera, F. (2011).
  An approach for detecting, quantifying, and visualizing the evolution of a
  research field. Journal of Informetrics, 5(1), 146-166.
- van Eck, N. J. & Waltman, L. (2009). How to normalize cooccurrence data?
  Journal of the American Society for Information Science and Technology,
  60(8), 1635-1651.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable, Sequence
from itertools import combinations
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .openaccess import _require
from .provenance import inherit

__all__ = [
    "EDGE_COLUMNS",
    "bradford",
    "clusters",
    "cocitation",
    "collaboration",
    "cooccurrence",
    "coupling",
    "export_network",
    "frequencies",
    "historiograph",
    "local_citations",
    "lotka",
    "thematic_evolution",
    "thematic_map",
    "three_fields",
    "to_networkx",
]

EDGE_COLUMNS = ["source", "target", "weight"]
NORMALISATIONS = ("association", "cosine", "jaccard", "inclusion", "equivalence")

_LEVELS = {
    "authors": "author_ids",
    "author_names": "author_names",
    "institutions": "institution_ids",
    "countries": "countries",
}


# Helpers ---------------------------------------------------------------------------------


def _items(value: Any, *, lower: bool = False) -> list[str]:
    """Items of a list cell: a list, an array, or text separated by semicolons."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return []
    if isinstance(value, str):
        parts: Iterable[Any] = value.split(";")
    elif isinstance(value, Iterable):
        parts = value
    else:
        parts = [value]
    out = []
    for p in parts:
        if p is None or (isinstance(p, float) and math.isnan(p)):
            continue
        t = str(p).strip()
        if t:
            out.append(t.lower() if lower else t)
    return list(dict.fromkeys(out))


def _lists(works: pd.DataFrame, column: str, *, lower: bool = False) -> list[list[str]]:
    _require(works, [column])
    return [_items(v, lower=lower) for v in works[column]]


def _edges(acc: dict[tuple[str, str], float]) -> pd.DataFrame:
    out = pd.DataFrame([(a, b, w) for (a, b), w in acc.items()], columns=EDGE_COLUMNS)
    out = out.sort_values(
        ["weight", "source", "target"], ascending=[False, True, True], kind="stable"
    )
    return out.reset_index(drop=True)


def _pairs(
    groups: Iterable[list[str]], *, fractional: bool, max_size: int | None
) -> dict[tuple[str, str], float]:
    acc: dict[tuple[str, str], float] = {}
    for members in groups:
        m = sorted(set(members))
        if len(m) < 2 or (max_size is not None and len(m) > max_size):
            continue
        w = 1.0 / (len(m) - 1) if fractional else 1.0
        for a, b in combinations(m, 2):
            acc[(a, b)] = acc.get((a, b), 0.0) + w
    return acc


def _normalise(
    edges: pd.DataFrame, counts: Counter[str], how: str | None, total: int
) -> pd.DataFrame:
    if how is None or edges.empty:
        return edges
    if how not in NORMALISATIONS:
        raise ValueError(f"normalise must be one of {', '.join(NORMALISATIONS)} or None.")
    ci = edges["source"].map(counts).astype(float)
    cj = edges["target"].map(counts).astype(float)
    c = edges["weight"].astype(float)
    if how == "association":  # van Eck & Waltman (2009), scaled so that 1 = independence
        w = c * total / (ci * cj)
    elif how == "cosine":  # Salton's measure
        w = c / np.sqrt(ci * cj)
    elif how == "jaccard":
        w = c / (ci + cj - c)
    elif how == "inclusion":
        w = c / np.minimum(ci, cj)
    else:  # equivalence index (Callon et al., 1991)
        w = c**2 / (ci * cj)
    out = edges.assign(weight=w.round(6))
    return out.sort_values("weight", ascending=False, kind="stable").reset_index(drop=True)


def _keep_top(
    lists: list[list[str]], top: int | None, min_count: int
) -> tuple[list[list[str]], Counter[str]]:
    counts: Counter[str] = Counter(x for items in lists for x in items)
    keep = {k for k, n in counts.items() if n >= min_count}
    if top is not None:
        ranked = sorted(keep, key=lambda k: (-counts[k], k))[:top]
        keep = set(ranked)
    kept = [[x for x in items if x in keep] for items in lists]
    return kept, Counter({k: counts[k] for k in keep})


# Frequencies and laws --------------------------------------------------------------------


def frequencies(
    works: pd.DataFrame, column: str = "keywords", *, top: int | None = None, lower: bool = False
) -> pd.DataFrame:
    """How often each item of a column appears, one row per item.

    Works for list columns (``keywords``, ``author_names``, ``countries``,
    ``sdgs``...) and plain ones (``source``, ``topic``, ``field``...).
    Columns: ``item``, ``n`` (works that have it) and ``share`` of all works.
    """
    counts = Counter(x for items in _lists(works, column, lower=lower) for x in items)
    out = pd.DataFrame(
        sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])), columns=["item", "n"]
    ).astype({"n": int})
    out["share"] = (out["n"] / max(len(works), 1)).round(4)
    if top is not None:
        out = out.head(top)
    return inherit(out.reset_index(drop=True), works, f"frequencies({column})")


def bradford(works: pd.DataFrame, column: str = "source") -> pd.DataFrame:
    """Bradford's law: the core sources of a literature.

    Sources are ranked by their number of works and divided into three zones
    that each hold about a third of the works; zone 1 is the core.
    Columns: ``source``, ``n``, ``rank``, ``cumulative`` (works up to this
    source) and ``zone``.
    """
    f = frequencies(works, column)
    total = f["n"].sum()
    out = pd.DataFrame({"source": f["item"], "n": f["n"]})
    out["rank"] = np.arange(1, len(out) + 1)
    out["cumulative"] = out["n"].cumsum()
    out["zone"] = np.minimum(3, 1 + np.floor((out["cumulative"] - out["n"]) / (total / 3))).astype(
        int
    )
    return inherit(out, works, f"bradford({column})")


def lotka(works: pd.DataFrame, column: str = "author_ids") -> pd.DataFrame:
    """Lotka's law: how many authors write 1, 2, 3... works.

    Columns: ``n_works``, ``n_authors``, ``share`` (observed) and
    ``expected`` (the share predicted by a power law ``C / n**beta``, with
    ``beta`` fitted by least squares on the logarithms). ``df.attrs`` holds
    ``beta`` and ``c``; Lotka's original law has ``beta = 2``.
    """
    per_author = Counter(x for items in _lists(works, column) for x in items)
    dist = Counter(per_author.values())
    out = pd.DataFrame(sorted(dist.items()), columns=["n_works", "n_authors"])
    out["share"] = (out["n_authors"] / out["n_authors"].sum()).round(4)
    beta = c = float("nan")
    if len(out) >= 2:
        slope, intercept = np.polyfit(
            np.log(out["n_works"]), np.log(out["n_authors"] / out["n_authors"].sum()), 1
        )
        beta, c = -float(slope), float(np.exp(intercept))
        out["expected"] = (c / out["n_works"] ** beta).round(4)
    else:
        out["expected"] = np.nan
    out = inherit(out, works, f"lotka({column})")
    out.attrs["beta"], out.attrs["c"] = beta, c
    return out


# Networks --------------------------------------------------------------------------------


def cooccurrence(
    works: pd.DataFrame,
    column: str = "keywords",
    *,
    top: int | None = 100,
    min_count: int = 1,
    min_weight: float = 1,
    fractional: bool = False,
    normalise: str | None = None,
    lower: bool = True,
    max_items: int | None = None,
) -> pd.DataFrame:
    """Items that appear in the same works: co-words, co-topics, co-authors...

    Parameters
    ----------
    works
        The works table.
    column
        A list column: ``keywords``, ``author_names``, ``author_ids``,
        ``institution_ids``, ``countries``, ``sdgs``, ``study_designs``.
    top
        Keep only the ``top`` most frequent items (``None`` for all).
    min_count
        Leave out items in fewer works.
    min_weight
        Leave out links between items that share fewer works (before
        normalising).
    fractional
        Fractional counting: each work adds ``1/(n-1)`` to each pair of its
        ``n`` items, so works with many items do not dominate.
    normalise
        ``"association"`` (association strength, 1 = as often as chance;
        van Eck & Waltman, 2009), ``"cosine"``, ``"jaccard"``,
        ``"inclusion"`` or ``"equivalence"`` (Callon et al., 1991).
    lower
        Compare items in lower case (for keywords; turned off for identifiers).
    max_items
        Leave out works with more items than this (huge author lists, say).

    Returns
    -------
    pandas.DataFrame
        Edges ``source``, ``target``, ``weight``; ``df.attrs["counts"]`` has
        the number of works of every item kept.
    """
    lists = _lists(works, column, lower=lower and column in {"keywords", "author_names"})
    kept, counts = _keep_top(lists, top, min_count)
    raw = _edges(_pairs(kept, fractional=fractional, max_size=max_items))
    raw = raw[raw["weight"] >= min_weight].reset_index(drop=True)
    out = _normalise(raw, counts, normalise, len(works))
    out = inherit(out, works, f"cooccurrence({column}, normalise={normalise})")
    out.attrs["counts"] = dict(counts)
    return out


def collaboration(
    works: pd.DataFrame,
    level: str = "countries",
    *,
    top: int | None = 100,
    fractional: bool = True,
    max_items: int | None = 100,
    **kwargs: Any,
) -> pd.DataFrame:
    """Co-authorship between ``authors`` (ids), ``author_names``, ``institutions`` or ``countries``.

    A thin wrapper of :func:`cooccurrence` with fractional counting by
    default; works with more than ``max_items`` members are left out.
    """
    if level not in _LEVELS:
        raise ValueError(f"level must be one of {', '.join(_LEVELS)}.")
    return cooccurrence(
        works,
        _LEVELS[level],
        top=top,
        fractional=fractional,
        max_items=max_items,
        lower=False,
        **kwargs,
    )


def cocitation(
    works: pd.DataFrame,
    *,
    top: int | None = 200,
    min_weight: float = 2,
    normalise: str | None = None,
    max_references: int | None = 300,
) -> pd.DataFrame:
    """Co-citation: two works are linked as often as the set cites them together (Small, 1973).

    Needs ``referenced_works`` (``fetch_works(..., include_references=True)``).
    Nodes are OpenAlex ids of the cited works; ``top`` keeps the most cited.
    The result maps the intellectual base the literature builds on.
    """
    _require(works, ["referenced_works"])
    lists = _lists(works, "referenced_works")
    kept, counts = _keep_top(lists, top, 1)
    raw = _edges(_pairs(kept, fractional=False, max_size=max_references))
    raw = raw[raw["weight"] >= min_weight].reset_index(drop=True)
    out = _normalise(raw, counts, normalise, len(works))
    out = inherit(out, works, f"cocitation(top={top}, normalise={normalise})")
    out.attrs["counts"] = dict(counts)
    return out


def coupling(
    works: pd.DataFrame,
    *,
    min_weight: float = 1,
    normalise: str | None = "cosine",
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Bibliographic coupling: works linked by the references they share (Kessler, 1963).

    With ``normalise="cosine"`` (the default) ``weight`` is shared references
    divided by the geometric mean of the two reference lists; ``None`` gives
    the count. Coupling maps the research front: recent works group by what
    they build on.
    """
    _require(works, [id_column, "referenced_works"])
    refs = {
        str(i): set(_items(r))
        for i, r in zip(works[id_column], works["referenced_works"], strict=True)
    }
    cited_by: dict[str, list[str]] = {}
    for w, rs in refs.items():
        for r in rs:
            cited_by.setdefault(r, []).append(w)
    raw = _edges(_pairs(cited_by.values(), fractional=False, max_size=None))
    raw = raw[raw["weight"] >= min_weight].reset_index(drop=True)
    counts = Counter({w: len(rs) for w, rs in refs.items()})
    out = _normalise(raw, counts, normalise, len(works))
    return inherit(out, works, f"coupling(normalise={normalise})")


def local_citations(works: pd.DataFrame, *, id_column: str = "openalex_id") -> pd.DataFrame:
    """How often each work is cited by the other works of the set.

    Local citations (``local_citations``) say what matters to this
    literature; global ones (``cited_by_count``) what matters to all of
    science. Needs ``referenced_works``. Sorted by local citations.
    """
    _require(works, [id_column, "referenced_works"])
    ids = set(works[id_column].astype(str))
    cited = Counter(r for refs in works["referenced_works"] for r in _items(refs) if r in ids)
    cols = [
        c
        for c in (id_column, "doi", "title", "year", "source", "cited_by_count")
        if c in works.columns
    ]
    out = works[cols].copy()
    out["local_citations"] = out[id_column].astype(str).map(cited).fillna(0).astype(int)
    out = out.sort_values(["local_citations", id_column], ascending=[False, True], kind="stable")
    return inherit(out.reset_index(drop=True), works, "local_citations")


def historiograph(
    works: pd.DataFrame, *, top: int = 30, id_column: str = "openalex_id"
) -> pd.DataFrame:
    """Citations among the most locally cited works, in time (Garfield, 2004).

    Returns directed edges ``source`` (citing) → ``target`` (cited) among the
    ``top`` works with most local citations, with ``source_year`` and
    ``target_year`` to draw them on a time axis.
    """
    lc = local_citations(works, id_column=id_column)
    keep = set(lc[lc["local_citations"] > 0].head(top)[id_column].astype(str))
    year = dict(
        zip(works[id_column].astype(str), works.get("year", pd.Series(dtype="Int64")), strict=False)
    )
    rows = [
        (str(w), r, 1.0)
        for w, refs in zip(works[id_column], works["referenced_works"], strict=True)
        if str(w) in keep
        for r in _items(refs)
        if r in keep
    ]
    out = pd.DataFrame(rows, columns=EDGE_COLUMNS)
    out["source_year"] = out["source"].map(year)
    out["target_year"] = out["target"].map(year)
    return inherit(out, works, f"historiograph(top={top})")


# Clusters and themes ---------------------------------------------------------------------


def to_networkx(edges: pd.DataFrame, *, directed: bool = False) -> Any:
    """Build a networkx graph from an edge table."""
    import networkx as nx

    g = nx.DiGraph() if directed else nx.Graph()
    g.add_weighted_edges_from(edges[EDGE_COLUMNS].dropna().itertuples(index=False, name=None))
    return g


def clusters(edges: pd.DataFrame, *, resolution: float = 1.0, seed: int = 0) -> pd.DataFrame:
    """Communities of a network with the Louvain method (Blondel et al., 2008).

    Returns ``node`` and ``cluster`` (0 is the largest cluster). ``seed``
    makes the result repeatable; a higher ``resolution`` gives more, smaller
    clusters.
    """
    import networkx as nx

    g = to_networkx(edges)
    if g.number_of_nodes() == 0:
        return pd.DataFrame({"node": [], "cluster": []})
    parts = nx.community.louvain_communities(g, weight="weight", resolution=resolution, seed=seed)
    parts = sorted(parts, key=lambda p: (-len(p), min(p)))
    rows = [(node, i) for i, p in enumerate(parts) for node in sorted(p)]
    return pd.DataFrame(rows, columns=["node", "cluster"])


def _theme_table(
    edges: pd.DataFrame,
    counts: dict[str, int],
    resolution: float,
    seed: int,
    min_cluster: int,
    labels: int,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    members = clusters(edges, resolution=resolution, seed=seed)
    sizes = members["cluster"].value_counts()
    members = members[members["cluster"].map(sizes) >= min_cluster]
    of = dict(zip(members["node"], members["cluster"], strict=True))
    ci = edges["source"].map(counts).astype(float)
    cj = edges["target"].map(counts).astype(float)
    e = edges.assign(
        eq=edges["weight"] ** 2 / (ci * cj), a=edges["source"].map(of), b=edges["target"].map(of)
    )
    rows = []
    for k, group in members.groupby("cluster"):
        nodes = sorted(group["node"], key=lambda n: (-counts.get(n, 0), n))
        internal = e[(e["a"] == k) & (e["b"] == k)]
        external = e[(e["a"] == k) ^ (e["b"] == k)]
        rows.append(
            {
                "cluster": int(k),
                "label": "; ".join(nodes[:labels]),
                "n_items": len(nodes),
                "frequency": int(sum(counts.get(n, 0) for n in nodes)),
                "centrality": round(10 * float(external["eq"].sum()), 4),
                "density": round(100 * float(internal["eq"].mean()) if len(internal) else 0.0, 4),
                "items": "; ".join(nodes),
            }
        )
    themes = pd.DataFrame(
        rows, columns=["cluster", "label", "n_items", "frequency", "centrality", "density", "items"]
    )
    if len(themes):
        hi_c = themes["centrality"] >= themes["centrality"].median()
        hi_d = themes["density"] >= themes["density"].median()
        themes["quadrant"] = np.select(
            [hi_c & hi_d, ~hi_c & hi_d, ~hi_c & ~hi_d],
            ["motor", "niche", "emerging or declining"],
            default="basic",
        )
    else:
        themes["quadrant"] = pd.Series(dtype=str)
    return themes, members


def thematic_map(
    works: pd.DataFrame,
    column: str = "keywords",
    *,
    top: int | None = 250,
    min_count: int = 2,
    min_cluster: int = 3,
    resolution: float = 1.0,
    seed: int = 0,
    labels: int = 3,
) -> pd.DataFrame:
    """Themes of a literature and their place in it (Callon et al., 1991; Cobo et al., 2011).

    Keywords (or another list column) are linked by co-occurrence and grouped
    into clusters; each cluster is a theme with two measures computed from
    the equivalence index of its links:

    * ``centrality``: the strength of its links to other themes (10 × the sum
      of external equivalence), how important it is for the whole field;
    * ``density``: the strength of its internal links (100 × the mean internal
      equivalence), how developed it is.

    Themes are placed in four quadrants split at the median of each measure:
    ``motor`` (central and dense), ``niche`` (dense, peripheral),
    ``emerging or declining`` (neither) and ``basic`` (central, not dense).

    Returns one row per theme: ``cluster``, ``label`` (its most frequent
    items), ``n_items``, ``frequency``, ``centrality``, ``density``,
    ``quadrant`` and ``items``. ``df.attrs["members"]`` maps items to themes.
    """
    edges = cooccurrence(works, column, top=top, min_count=min_count)
    themes, members = _theme_table(
        edges, edges.attrs["counts"], resolution, seed, min_cluster, labels
    )
    themes = inherit(themes, works, f"thematic_map({column})")
    themes.attrs["members"] = members
    return themes


def thematic_evolution(
    works: pd.DataFrame,
    cuts: Sequence[int],
    column: str = "keywords",
    *,
    min_inclusion: float = 0.1,
    **kwargs: Any,
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    """Themes period by period, and how they flow into each other (Cobo et al., 2011).

    Parameters
    ----------
    works
        The works table, with ``year``.
    cuts
        Last year of each period but the last: ``[2015, 2020]`` gives
        ``..-2015``, ``2016-2020`` and ``2021-..``.
    column
        The list column the themes are built from.
    min_inclusion
        Leave out flows whose inclusion index is lower.
    kwargs
        Passed to :func:`thematic_map`.

    Returns
    -------
    tuple
        A dict from period label to its :func:`thematic_map`, and a table of
        flows between themes of consecutive periods: ``from_period``,
        ``from_theme``, ``to_period``, ``to_theme``, ``shared`` (items in
        both), ``inclusion`` (shared / size of the smaller theme) and
        ``items``.
    """
    _require(works, ["year"])
    years = pd.to_numeric(works["year"], errors="coerce")
    bounds = [-math.inf, *sorted(cuts), math.inf]
    maps: dict[str, pd.DataFrame] = {}
    for lo, hi in zip(bounds[:-1], bounds[1:], strict=True):
        part = works[(years > lo) & (years <= hi)]
        if part.empty:
            continue
        first = int(years[(years > lo) & (years <= hi)].min())
        last = int(years[(years > lo) & (years <= hi)].max())
        maps[f"{first}-{last}"] = thematic_map(part, column, **kwargs)
    rows = []
    labels = list(maps)
    for a, b in zip(labels[:-1], labels[1:], strict=True):
        for _, ta in maps[a].iterrows():
            sa = set(ta["items"].split("; "))
            for _, tb in maps[b].iterrows():
                sb = set(tb["items"].split("; "))
                shared = sa & sb
                if not shared:
                    continue
                inclusion = len(shared) / min(len(sa), len(sb))
                if inclusion >= min_inclusion:
                    rows.append(
                        {
                            "from_period": a,
                            "from_theme": ta["label"],
                            "to_period": b,
                            "to_theme": tb["label"],
                            "shared": len(shared),
                            "inclusion": round(inclusion, 4),
                            "items": "; ".join(sorted(shared)),
                        }
                    )
    flows = pd.DataFrame(
        rows,
        columns=[
            "from_period",
            "from_theme",
            "to_period",
            "to_theme",
            "shared",
            "inclusion",
            "items",
        ],
    )
    return maps, inherit(flows, works, f"thematic_evolution({column}, cuts={list(cuts)})")


def three_fields(
    works: pd.DataFrame,
    fields: Sequence[str] = ("author_names", "keywords", "source"),
    *,
    top: int = 20,
) -> pd.DataFrame:
    """Links between three (or more) fields, for a Sankey diagram.

    For each pair of consecutive fields, counts the works in which an item
    of one goes with an item of the next, among the ``top`` most frequent
    items of each field. Columns: ``from_field``, ``from``, ``to_field``,
    ``to``, ``weight``.
    """
    lists = {f: _lists(works, f, lower=f == "keywords") for f in fields}
    keep = {f: set(_keep_top(lists[f], top, 1)[1]) for f in fields}
    rows: Counter[tuple[str, str, str, str]] = Counter()
    for left, right in zip(fields[:-1], fields[1:], strict=True):
        for a_items, b_items in zip(lists[left], lists[right], strict=True):
            for a in a_items:
                if a not in keep[left]:
                    continue
                for b in b_items:
                    if b in keep[right]:
                        rows[(left, a, right, b)] += 1
    out = pd.DataFrame(
        [(*k, n) for k, n in rows.items()],
        columns=["from_field", "from", "to_field", "to", "weight"],
    )
    out = out.sort_values(["from_field", "weight"], ascending=[True, False], kind="stable")
    return inherit(out.reset_index(drop=True), works, f"three_fields({', '.join(fields)})")


# Export ----------------------------------------------------------------------------------


def export_network(
    edges: pd.DataFrame,
    path: str | Path,
    *,
    format: str = "vosviewer",
    labels: dict[str, str] | None = None,
) -> list[Path]:
    """Write a network for VOSviewer, Pajek or Gephi.

    Parameters
    ----------
    edges
        An edge table (``source``, ``target``, ``weight``).
    path
        File name without extension; the extensions are added.
    format
        ``"vosviewer"`` (``<path>_map.txt`` and ``<path>_network.txt``),
        ``"pajek"`` (``<path>.net``) or ``"gephi"`` (``<path>_nodes.csv``
        and ``<path>_edges.csv``).
    labels
        Labels for the nodes (by default the node names themselves).

    Returns
    -------
    list of pathlib.Path
        The files written.
    """
    base = Path(path)
    edges = edges.dropna(subset=EDGE_COLUMNS)
    nodes = sorted(set(edges["source"].astype(str)) | set(edges["target"].astype(str)))
    ids = {n: i for i, n in enumerate(nodes, start=1)}
    names = labels or {}
    if format == "vosviewer":
        m, n = base.with_name(base.name + "_map.txt"), base.with_name(base.name + "_network.txt")
        pd.DataFrame(
            {"id": [ids[x] for x in nodes], "label": [names.get(x, x) for x in nodes]}
        ).to_csv(m, sep="\t", index=False)
        pd.DataFrame(
            {
                "a": edges["source"].astype(str).map(ids),
                "b": edges["target"].astype(str).map(ids),
                "w": edges["weight"],
            }
        ).to_csv(n, sep="\t", index=False, header=False)
        return [m, n]
    if format == "pajek":
        # "net_0.5" has no extension: ".5" is part of its name
        stem = base.stem if re.fullmatch(r"\.[A-Za-z]\w*", base.suffix) else base.name
        p = base.with_name(stem + ".net")
        lines = [f"*Vertices {len(nodes)}"]
        lines += [f'{ids[x]} "{names.get(x, x).replace(chr(34), chr(39))}"' for x in nodes]
        lines.append("*Edges")
        lines += [
            f"{ids[str(a)]} {ids[str(b)]} {w:g}"
            for a, b, w in edges[EDGE_COLUMNS].itertuples(index=False)
        ]
        p.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return [p]
    if format == "gephi":
        nf, ef = base.with_name(base.name + "_nodes.csv"), base.with_name(base.name + "_edges.csv")
        pd.DataFrame({"Id": nodes, "Label": [names.get(x, x) for x in nodes]}).to_csv(
            nf, index=False
        )
        edges[EDGE_COLUMNS].rename(
            columns={"source": "Source", "target": "Target", "weight": "Weight"}
        ).assign(Type="Undirected").to_csv(ef, index=False)
        return [nf, ef]
    raise ValueError('format must be "vosviewer", "pajek" or "gephi".')
