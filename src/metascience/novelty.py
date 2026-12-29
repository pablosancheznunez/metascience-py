"""Novelty and disruption of publications.

* :func:`disruption`: the CD index (Funk & Owen-Smith, 2017; Wu, Wang &
  Evans, 2019). Among later works that cite a focal work or its references,
  those citing only the focal work signal that it replaced what came before
  (disruptive, towards 1); those citing it together with its references
  signal that it built on them (consolidating, towards -1).
* :func:`combination_novelty`: the share of pairs of sources (journals) in a
  work's reference list that no earlier work of the set had combined, a
  simplification of Uzzi et al. (2013) and Wang, Veugelers & Stephan (2017).

Both take a works table with ``referenced_works``
(``fetch_works(..., include_references=True)``) and depend on how complete it
is: the CD index needs the works that cite the focal works and their
references, and combination novelty needs the source of the cited works.
Compare works of the same field and period.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from itertools import combinations

import pandas as pd

from .mapping import _items
from .openaccess import _require
from .provenance import inherit

__all__ = ["citation_links", "combination_novelty", "disruption"]


def citation_links(works: pd.DataFrame, *, id_column: str = "openalex_id") -> pd.DataFrame:
    """Return one row per citation, ``citing_id`` → ``cited_id``, from ``referenced_works``.

    Examples
    --------
    >>> import pandas as pd
    >>> w = pd.DataFrame({"openalex_id": ["W1"], "referenced_works": [["W2", "W3"]]})
    >>> citation_links(w).values.tolist()
    [['W1', 'W2'], ['W1', 'W3']]

    """
    _require(works, [id_column, "referenced_works"])
    rows = [
        (str(w), r)
        for w, refs in zip(works[id_column], works["referenced_works"], strict=True)
        for r in _items(refs)
    ]
    out = pd.DataFrame(rows, columns=["citing_id", "cited_id"]).drop_duplicates()
    return inherit(out.reset_index(drop=True), works, "citation_links")


def disruption(
    works: pd.DataFrame,
    focal: Iterable[str] | None = None,
    *,
    window: int | None = None,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Return the CD index of focal works.

    Parameters
    ----------
    works
        Works with ``referenced_works``: the focal works and the works citing
        them or their references (for instance, the works that cite each
        focal work, fetched with ``filters={"cites": id}``).
    focal
        Ids of the works to measure (by default every work in the table).
    window
        Count only citing works published up to ``window`` years after the
        focal work (CD_5 with ``window=5``). Needs ``year``.
    id_column
        Column with the work ids used in ``referenced_works``.

    Returns
    -------
    pandas.DataFrame
        ``work_id``, ``n_i`` (cite the work only), ``n_j`` (cite the work and
        some of its references), ``n_k`` (cite some reference, not the work)
        and ``cd`` = (n_i - n_j) / (n_i + n_j + n_k), empty when no later work
        cites either.

    """
    links = citation_links(works, id_column=id_column)
    refs_of: dict[str, set[str]] = defaultdict(set)
    cites_of: dict[str, set[str]] = defaultdict(set)
    for citing, cited in links.itertuples(index=False, name=None):
        refs_of[citing].add(cited)
        cites_of[cited].add(citing)
    years: dict[str, float] = {}
    if window is not None:
        _require(works, ["year"])
        years = {
            str(i): float(y)
            for i, y in zip(works[id_column], works["year"], strict=True)
            if pd.notna(y)
        }
    targets = [str(f) for f in focal] if focal is not None else [str(i) for i in works[id_column]]
    rows = []
    for f in targets:
        citing_f = set(cites_of.get(f, set()))
        citing_refs: set[str] = set()
        for r in refs_of.get(f, set()):
            citing_refs |= cites_of.get(r, set())
        citing_refs.discard(f)
        if window is not None:
            y0 = years.get(f)
            in_window = {
                w for w in citing_f | citing_refs
                if y0 is not None and w in years and 0 <= years[w] - y0 <= window
            }  # fmt: skip
            citing_f &= in_window
            citing_refs &= in_window
        n_j = len(citing_f & citing_refs)
        n_i = len(citing_f) - n_j
        n_k = len(citing_refs - citing_f)
        total = n_i + n_j + n_k
        rows.append(
            {
                "work_id": f,
                "n_i": n_i,
                "n_j": n_j,
                "n_k": n_k,
                "cd": round((n_i - n_j) / total, 4) if total else None,
            }
        )
    out = pd.DataFrame(rows, columns=["work_id", "n_i", "n_j", "n_k", "cd"])
    return inherit(out, works, f"disruption(window={window})")


def combination_novelty(
    works: pd.DataFrame,
    *,
    source: str = "source_id",
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Return the share of new source pairs in each work's references, in order of publication.

    Parameters
    ----------
    works
        Works with ``referenced_works`` and ``year`` (or
        ``publication_date``), and the cited works with their ``source``.
    source
        Column with the journal or source of each work.
    id_column
        Column with the work ids used in ``referenced_works``.

    Returns
    -------
    pandas.DataFrame
        ``work_id``, ``pairs`` (pairs of distinct sources among its
        references), ``new_pairs`` (never combined by an earlier work of the
        set) and ``novelty`` (their share). The first works of a set look
        novel only because nothing came before them: leave out a burn-in
        period.

    """
    _require(works, [id_column, source])
    ids = works[id_column].astype(str)
    src = {i: str(s) for i, s in zip(ids, works[source], strict=True) if pd.notna(s)}
    when_col = "publication_date" if "publication_date" in works else "year"
    _require(works, [when_col])
    when = {i: str(v) for i, v in zip(ids, works[when_col], strict=True) if pd.notna(v)}
    lists: dict[str, set[str]] = defaultdict(set)
    for citing, cited in citation_links(works, id_column=id_column).itertuples(
        index=False, name=None
    ):
        if cited in src:
            lists[citing].add(src[cited])
    seen: set[tuple[str, str]] = set()
    rows = []
    for w in sorted(lists, key=lambda w: (when.get(w, "9999"), w)):
        pairs = set(combinations(sorted(lists[w]), 2))
        new = pairs - seen
        rows.append(
            {
                "work_id": w,
                "pairs": len(pairs),
                "new_pairs": len(new),
                "novelty": round(len(new) / len(pairs), 4) if pairs else None,
            }
        )
        seen |= pairs
    out = pd.DataFrame(rows, columns=["work_id", "pairs", "new_pairs", "novelty"])
    return inherit(out, works, f"combination_novelty(source={source})")
