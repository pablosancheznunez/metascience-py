"""Forensic scientometrics: screening signals of possible research misconduct.

Forensic scientometrics uses publication and citation data to detect patterns
that *may* indicate problems: paper mills, citation manipulation, hijacked
journals, hyperprolific authorship or inflated affiliations.

.. warning::
   Every function here returns **signals for human review, never findings of
   misconduct**. Each signal has innocent explanations (large consortia,
   genuine high productivity, legitimate multiple affiliations, metadata
   errors, author-name disambiguation mistakes). Do not publish or act on a
   flag without checking the underlying records and, where appropriate,
   following institutional research-integrity procedures. Avoid naming
   individuals based on these screens alone.

References
----------
- Cabanac, Labbé & Magazinov (2021). Tortured phrases: a dubious writing style
  emerging in science. arXiv:2107.06751.
- Ioannidis, Klavans & Boyack (2018). Thousands of scientists publish a paper
  every five days. Nature. doi:10.1038/d41586-018-06185-8.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pandas as pd

from .catalogs import on_change, read_catalog
from .openaccess import _require
from .openalex import OpenAlexClient, short_id
from .provenance import inherit, stamp
from .stats import wilson_ci

#: A small, documented sample of "tortured phrases" (Cabanac et al., 2021):
#: nonsensical paraphrases of established terms produced by paraphrasing
#: tools, typical of paper-mill output. It is the catalog ``tortured_phrases.csv``,
#: which :func:`metascience.update_catalogs` keeps up to date without a new
#: release. Extend it with :func:`load_phrases`.
TORTURED_PHRASES: dict[str, str] = {}


@on_change
def _load_phrases() -> None:
    table = read_catalog("tortured_phrases.csv")[["phrase", "expected"]].fillna("")
    TORTURED_PHRASES.clear()
    TORTURED_PHRASES.update(
        {str(p).strip().lower(): str(e).strip() for p, e in table.itertuples(index=False)}
    )


_load_phrases()

#: Ioannidis et al. (2018): more than 72 papers in a year, one every 5 days.
HYPERPROLIFIC_THRESHOLD = 72


def load_phrases(path: str | Path, *, sep: str = ",") -> dict[str, str]:
    """Load extra tortured phrases from a two-column file (phrase, expected).

    Lists such as those of the Problematic Paper Screener can be exported to
    this format. Lines starting with ``#`` are ignored.
    """
    table = pd.read_csv(path, sep=sep, header=None, comment="#", names=["phrase", "expected"],
                        dtype=str)
    table = table.dropna(subset=["phrase"])
    return {p.strip().lower(): (e or "").strip() for p, e in zip(table["phrase"],
                                                                 table["expected"].astype(object).fillna(""),
                                                                 strict=True)}


def tortured_phrases(
    works: pd.DataFrame,
    phrases: dict[str, str] | None = None,
    columns: tuple[str, ...] = ("title", "abstract"),
) -> pd.DataFrame:
    """Find tortured phrases in titles and abstracts.

    Use ``fetch_works(..., include_abstracts=True)`` to have abstracts.

    Returns
    -------
    pandas.DataFrame
        One row per match: ``openalex_id``, ``doi``, ``column``, ``phrase``,
        ``expected`` (the established term it seems to replace).
    """
    phrases = {k.lower(): v for k, v in (phrases or TORTURED_PHRASES).items()}
    present = [c for c in columns if c in works.columns]
    if not present:
        raise KeyError(f"None of the columns {columns} are present.")
    pattern = re.compile(r"\b(" + "|".join(re.escape(p) for p in sorted(phrases, key=len,
                                                                           reverse=True))
                         + r")\b", re.IGNORECASE)
    works = works.reset_index(drop=True)  # joined tables repeat their row labels
    rows = []
    for col in present:
        for idx, text in works[col].dropna().items():
            for match in pattern.finditer(str(text)):
                phrase = match.group(1).lower()
                rows.append({"openalex_id": works.at[idx, "openalex_id"],
                             "doi": works.at[idx, "doi"], "column": col,
                             "phrase": phrase, "expected": phrases[phrase]})
    out = pd.DataFrame(rows, columns=["openalex_id", "doi", "column", "phrase", "expected"])
    return inherit(out, works, f"tortured_phrases({len(phrases)} phrases)")


def hijacked_sources(works: pd.DataFrame) -> pd.DataFrame:
    """Works published in sources that OpenAlex flags as suspected hijacked journals."""
    _require(works, ["source_suspected_hijacked"])
    out = works[works["source_suspected_hijacked"].eq(True).fillna(False).astype(bool)]
    return inherit(out.reset_index(drop=True), works, "hijacked_sources()")


def affiliation_inflation(
    works: pd.DataFrame, min_affiliations: int = 5, max_authors: int | None = 30
) -> pd.DataFrame:
    """Works where at least one author lists ``min_affiliations`` or more institutions.

    Extra affiliations can be legitimate, but unusual numbers have been linked
    to schemes that buy affiliations to climb university rankings. Several
    affiliations are normal in some systems (university + hospital + research
    network), which is why the default threshold is 5. Works with
    more than ``max_authors`` authors (large consortia, where several
    affiliations per author are common) are left out; pass ``None`` to keep them.
    """
    _require(works, ["max_affiliations_per_author", "n_authors"])
    keep = works["max_affiliations_per_author"].fillna(0) >= min_affiliations
    if max_authors is not None:
        keep &= works["n_authors"].fillna(0) <= max_authors
    out = works[keep]
    return inherit(out.reset_index(drop=True), works,
                   f"affiliation_inflation(min_affiliations={min_affiliations}, "
                   f"max_authors={max_authors})")


def duplicate_titles(works: pd.DataFrame, min_length: int = 30) -> pd.DataFrame:
    """Groups of different works with the same normalized title.

    Can reveal duplicate publication, salami slicing or paper-mill templates
    (and also harmless cases such as errata or reprints). Titles shorter than
    ``min_length`` characters are ignored.
    """
    _require(works, ["title", "openalex_id"])
    norm = (works["title"].astype(object).fillna("").str.lower()
            .str.replace(r"[^a-z0-9 ]+", " ", regex=True)
            .str.replace(r"\s+", " ", regex=True).str.strip())
    data = works.assign(normalized_title=norm)
    data = data[data["normalized_title"].str.len() >= min_length]
    dup = data[data.duplicated("normalized_title", keep=False)]
    out = dup.sort_values("normalized_title")[
        ["normalized_title", "openalex_id", "doi", "year", "source"]
    ].reset_index(drop=True)
    return inherit(out, works, "duplicate_titles()")


def retraction_hotspots(
    works: pd.DataFrame, by: str = "source", *, min_n: int = 20, level: float = 0.95
) -> pd.DataFrame:
    """Groups (sources, institutions, years...) whose retraction rate is
    significantly above the rate of the whole set.

    A group is flagged when the lower bound of its Wilson interval is above
    the overall rate. Only groups with at least ``min_n`` works are tested.
    """
    _require(works, ["is_retracted", by])
    data = works.assign(_r=works["is_retracted"].eq(True).fillna(False).astype(int))
    if data[by].map(lambda v: isinstance(v, list)).any():
        data = data.explode(by)
    overall = float(data["_r"].mean()) if len(works) else 0.0
    out = data.groupby(by).agg(n=("_r", "size"), retracted=("_r", "sum"))
    out = out[out["n"] >= min_n]
    out["retraction_rate"] = out["retracted"] / out["n"]
    out["ci_low"], out["ci_high"] = wilson_ci(out["retracted"], out["n"], level)
    out["overall_rate"] = overall
    out["flag"] = out["ci_low"] > overall
    out = out.sort_values(["flag", "retraction_rate"], ascending=False)
    return inherit(out, works, f"retraction_hotspots(by={by!r}, min_n={min_n})")


def hyperprolific_authors(
    works: pd.DataFrame,
    *,
    threshold: int = HYPERPROLIFIC_THRESHOLD,
    candidates: int = 25,
    max_authors: int | None = 100,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Authors with more than ``threshold`` works in a single year, worldwide.

    Works with more than ``max_authors`` authors are not counted, so that
    membership of large collaborations (common in physics) does not make
    someone hyperprolific, as in Ioannidis et al. (2018). Pass ``None`` to
    count everything.

    The ``candidates`` authors who appear most often in ``works`` are checked
    against all of OpenAlex (one request each). Returns one row per author and
    year above the threshold. OpenAlex sometimes merges different people with
    the same name, which inflates counts: always check the author profile.
    """
    _require(works, ["author_ids"])
    top = works["author_ids"].explode().dropna().value_counts().head(candidates)
    client = client or OpenAlexClient()
    rows = []
    for author_id, local_n in top.items():
        flt: dict = {"authorships.author.id": author_id}
        if max_authors is not None:
            flt["authors_count"] = f"<{max_authors + 1}"
        counts = client.group_counts(flt, "publication_year")
        for year, n in counts.items():
            if n > threshold:
                rows.append({"author_id": author_id, "year": int(str(year)), "works": int(n),
                             "works_in_this_set": int(local_n)})
    out = pd.DataFrame(rows, columns=["author_id", "year", "works", "works_in_this_set"])
    out = out.sort_values(["works"], ascending=False).reset_index(drop=True)
    return stamp(out, source="OpenAlex (group_by)",
                 query={"candidates": candidates, "threshold": threshold,
                        "max_authors": max_authors},
                 retrieved=client.last_retrieved)


def citation_concentration(
    works: pd.DataFrame,
    *,
    min_citations: int = 20,
    max_works: int = 200,
    top_share_threshold: float = 0.5,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """How concentrated the citations of each work are in a few citing sources.

    For each work with at least ``min_citations`` citations (up to
    ``max_works``, most cited first) it asks OpenAlex which sources the
    citations come from (one request per work). A large share of citations
    from a single journal, or from the work's own journal, is a classic
    signal of citation stacking or citation cartels. It is also normal in
    small specialised fields, so compare with similar works.

    Returns
    -------
    pandas.DataFrame
        ``openalex_id``, ``citations``, ``top_source`` (id and ``top_source_name``),
        ``top_share``,
        ``own_source_share``, ``hhi`` (Herfindahl index, 0-1) and ``flag``.
    """
    _require(works, ["openalex_id", "cited_by_count", "source_id"])
    eligible = works[works["cited_by_count"].fillna(0) >= min_citations]
    eligible = eligible.sort_values("cited_by_count", ascending=False).head(max_works)
    client = client or OpenAlexClient()
    rows = []
    for row in eligible.itertuples():
        counts = client.group_counts({"cites": row.openalex_id}, "primary_location.source.id",
                                     by_key=True)
        if counts.empty:
            continue
        names = counts.attrs.get("names", {})
        total = int(counts.attrs.get("total") or counts.sum())
        counts.index = [short_id(k) for k in counts.index]
        counts = counts.drop(labels=[k for k in counts.index if k in (None, "unknown")],
                             errors="ignore")
        if counts.empty:
            continue
        shares = counts / total
        own = float(shares.get(row.source_id, 0.0)) if isinstance(row.source_id, str) else 0.0
        top_key = shares.idxmax()
        rows.append({
            "openalex_id": row.openalex_id,
            "citations": total,
            "top_source": top_key,
            "top_source_name": names.get(top_key),
            "top_share": float(shares.max()),
            "own_source_share": own,
            "hhi": float((shares**2).sum()),
        })
    out = pd.DataFrame(rows, columns=["openalex_id", "citations", "top_source",
                                      "top_source_name", "top_share", "own_source_share", "hhi"])
    out["flag"] = out["top_share"] >= top_share_threshold
    out = out.sort_values("top_share", ascending=False).reset_index(drop=True)
    return stamp(out, source="OpenAlex (group_by)",
                 query={"min_citations": min_citations, "max_works": max_works},
                 retrieved=client.last_retrieved)


def source_growth(
    source_ids: list[str],
    years: tuple[int, int],
    *,
    growth_threshold: float = 3.0,
    min_works: int = 100,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Yearly output of journals, flagging sudden explosions.

    Fast growth (for example through mass special issues) is a signal of
    paper-mill activity or journal hijacking. A year is flagged when output
    is at least ``growth_threshold`` times the previous year and at least
    ``min_works``. One request per source.
    """
    client = client or OpenAlexClient()
    frames = []
    for sid in source_ids:
        sid = sid.removeprefix("https://openalex.org/")
        counts = client.group_counts(
            {"primary_location.source.id": sid, "publication_year": years}, "publication_year")
        series = counts.rename(index=int).sort_index()
        full = series.reindex(range(years[0], years[1] + 1), fill_value=0)
        frame = full.rename("works").to_frame()
        frame["growth"] = frame["works"] / frame["works"].shift(1).where(lambda s: s > 0)
        frame["flag"] = (frame["growth"] >= growth_threshold) & (frame["works"] >= min_works)
        frame.insert(0, "source_id", sid)
        frames.append(frame.rename_axis("year").reset_index())
    out = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["source_id", "year", "works", "growth", "flag"])
    return stamp(out, source="OpenAlex (group_by)",
                 query={"sources": source_ids, "years": years},
                 retrieved=client.last_retrieved)


def forensic_screen(
    works: pd.DataFrame,
    *,
    phrases: dict[str, str] | None = None,
    min_affiliations: int = 5,
) -> pd.DataFrame:
    """Run every local (no extra requests) check and list the signals per work.

    Checks: retracted; published in a suspected hijacked journal; author with
    ``min_affiliations`` or more affiliations (in works with at most 30
    authors); duplicated title; tortured
    phrases (when titles or abstracts are present).

    Returns
    -------
    pandas.DataFrame
        Only works with at least one signal: ``openalex_id``, ``doi``,
        ``title``, ``n_signals`` and ``signals`` (list), sorted by
        ``n_signals``. Remember: signals for review, not findings.
    """
    signals: dict[str, list[str]] = {}

    def add(ids: Any, label: str) -> None:
        for i in ids:
            if label not in signals.setdefault(i, []):  # a work can come twice
                signals[i].append(label)

    if "is_retracted" in works:
        add(works.loc[works["is_retracted"].eq(True).fillna(False).astype(bool), "openalex_id"],
            "retracted")
    if "source_suspected_hijacked" in works:
        add(hijacked_sources(works)["openalex_id"], "suspected hijacked journal")
    if "max_affiliations_per_author" in works:
        add(affiliation_inflation(works, min_affiliations)["openalex_id"],
            f"author with {min_affiliations}+ affiliations")
    if "title" in works:
        add(duplicate_titles(works)["openalex_id"], "duplicated title")
    if "title" in works or "abstract" in works:
        found = tortured_phrases(works, phrases)
        for wid, group in found.groupby("openalex_id"):
            add([wid], "tortured phrases: " + ", ".join(sorted(set(group["phrase"]))))

    meta = works.drop_duplicates("openalex_id").set_index("openalex_id")
    rows = [{"openalex_id": wid, "doi": meta.at[wid, "doi"] if "doi" in meta else None,
             "title": meta.at[wid, "title"] if "title" in meta else None,
             "n_signals": len(s), "signals": s} for wid, s in signals.items()]
    out = pd.DataFrame(rows, columns=["openalex_id", "doi", "title", "n_signals", "signals"])
    out = out.sort_values("n_signals", ascending=False).reset_index(drop=True)
    return inherit(out, works, "forensic_screen()")


# Text, citation and production patterns -----------------------------------------------------


def _teams(works: pd.DataFrame, id_column: str) -> dict[str, frozenset[str]]:
    from .mapping import _items

    return {
        str(w): frozenset(_items(a))
        for w, a in zip(works[id_column], works["author_ids"], strict=True)
    }


def _citations(works: pd.DataFrame, id_column: str) -> pd.DataFrame:
    from .novelty import citation_links

    return citation_links(works, id_column=id_column)


def text_reuse(
    works: pd.DataFrame,
    *,
    column: str = "abstract",
    threshold: float = 0.6,
    k: int = 5,
    different_authors: bool = True,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Pairs of works whose abstracts (or another text column) are nearly the same.

    Texts are compared by the Jaccard similarity of their ``k``-word
    shingles (:func:`metascience.texts.near_duplicates`). With
    ``different_authors``, pairs that share an author are left out: the same
    team reusing its own text (text recycling) is a different question from
    unrelated teams publishing the same text (a paper mill template).

    Returns ``work_a``, ``work_b``, ``jaccard``, ``containment``, ``shared``
    and ``shared_authors``. Needs ``include_abstracts=True`` in
    :func:`metascience.fetch_works`.
    """
    from .texts import near_duplicates

    _require(works, [id_column, column])
    table = pd.DataFrame({"unit_id": works[id_column].astype(str), "text": works[column]})
    pairs = near_duplicates(table, threshold=threshold, k=k)
    pairs = pairs.rename(columns={"unit_id_a": "work_a", "unit_id_b": "work_b"})
    team = _teams(works, id_column) if "author_ids" in works else {}
    pairs["shared_authors"] = [
        len(team.get(a, frozenset()) & team.get(b, frozenset()))
        for a, b in zip(pairs["work_a"], pairs["work_b"], strict=True)
    ]
    if different_authors and team:
        pairs = pairs[pairs["shared_authors"] == 0]
    return inherit(pairs.reset_index(drop=True), works, f"text_reuse(threshold={threshold})")


def self_citation(
    works: pd.DataFrame, *, by: str = "work", id_column: str = "openalex_id"
) -> pd.DataFrame:
    """Author self-citation: references to works that share an author with the citing work.

    Only references to works in the table (whose authors are known) count:
    ``known_refs`` says how many, so fetch the cited works too for a full
    picture. ``by="author"`` gives, per author, the share of the citations
    they received from works they co-authored.
    """
    _require(works, [id_column, "author_ids", "referenced_works"])
    team = _teams(works, id_column)
    refs = _citations(works, id_column)
    known = refs[refs["cited_id"].isin(team.keys())].copy()
    known["self"] = [
        bool(team[c] & team[d]) for c, d in zip(known["citing_id"], known["cited_id"], strict=True)
    ]
    if by == "work":
        g = known.groupby("citing_id")["self"]
        out = pd.DataFrame({"known_refs": g.size(), "self_refs": g.sum().astype(int)}).reset_index()
        out = out.rename(columns={"citing_id": id_column})
        out["self_rate"] = (out["self_refs"] / out["known_refs"]).round(3)
    elif by == "author":
        rows = [
            {"author_id": a, "by_self": a in team[c]}
            for c, d in zip(known["citing_id"], known["cited_id"], strict=True)
            for a in team[d]
        ]
        d = pd.DataFrame(rows, columns=["author_id", "by_self"])
        g = d.groupby("author_id")["by_self"]
        out = pd.DataFrame(
            {"citations": g.size(), "self_citations": g.sum().astype(int)}
        ).reset_index()
        out["self_rate"] = (out["self_citations"] / out["citations"]).round(3)
        out = out.sort_values("citations", ascending=False, kind="stable").reset_index(drop=True)
    else:
        raise ValueError("by must be work or author.")
    return inherit(out, works, f"self_citation(by={by!r})")


def journal_reciprocity(
    works: pd.DataFrame,
    *,
    min_citations: int = 10,
    min_ratio: float = 5.0,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Pairs of journals that cite each other far more than their volumes predict.

    A classic signal of citation cartels.

    For each ordered pair of different journals, ``expected`` = citations
    given by a × citations received by b / all citations between journals of
    the table. A pair is reported when both directions have at least
    ``min_citations`` and both ratios observed/expected are at least
    ``min_ratio``. The table must cover the journals' citing behaviour
    broadly (a field, with the cited works), not a sample of a few papers.
    """
    _require(works, [id_column, "source_id", "referenced_works"])
    src = {
        str(w): s for w, s in zip(works[id_column], works["source_id"], strict=True) if pd.notna(s)
    }
    refs = _citations(works, id_column)
    d = pd.DataFrame({"a": refs["citing_id"].map(src), "b": refs["cited_id"].map(src)}).dropna()
    d = d[d["a"] != d["b"]]
    cols = [
        "source_a",
        "source_b",
        "a_to_b",
        "b_to_a",
        "ratio_a_to_b",
        "ratio_b_to_a",
        "share_of_a_refs",
        "share_of_b_refs",
    ]
    if d.empty:
        return inherit(pd.DataFrame(columns=cols), works, "journal_reciprocity")
    flows = d.groupby(["a", "b"]).size()
    total = flows.sum()
    out_deg = flows.groupby(level=0).sum()
    in_deg = flows.groupby(level=1).sum()
    rows = []
    for (a, b), n_ab in flows.items():
        n_ba = flows.get((b, a), 0)
        if a >= b or n_ab < min_citations or n_ba < min_citations:
            continue
        r_ab = n_ab / (out_deg[a] * in_deg[b] / total)
        r_ba = n_ba / (out_deg[b] * in_deg[a] / total)
        if min(r_ab, r_ba) >= min_ratio:
            rows.append(
                {
                    "source_a": a,
                    "source_b": b,
                    "a_to_b": int(n_ab),
                    "b_to_a": int(n_ba),
                    "ratio_a_to_b": round(float(r_ab), 2),
                    "ratio_b_to_a": round(float(r_ba), 2),
                    "share_of_a_refs": round(float(n_ab / out_deg[a]), 3),
                    "share_of_b_refs": round(float(n_ba / out_deg[b]), 3),
                }
            )
    out = pd.DataFrame(rows, columns=cols)
    return inherit(out, works, f"journal_reciprocity(min_ratio={min_ratio})")


def productivity_spikes(
    works: pd.DataFrame,
    *,
    by: str = "source",
    factor: float = 3.0,
    min_works: int = 20,
    history: int = 3,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Years in which a journal's or author's output jumps above ``factor`` times its recent median.

    The recent median is that of the ``history`` previous years with output.
    Returns ``id``, ``year``, ``works``, ``previous_median`` and ``ratio``.
    Mass special issues and paper-mill bursts appear this way, as do real
    changes (a journal merging, a large project ending). For a journal's
    output in all of OpenAlex use :func:`source_growth`.
    """
    _require(works, [id_column, "year"])
    if by == "source":
        _require(works, ["source_id"])
        d = works[[id_column, "source_id", "year"]].rename(columns={"source_id": "id"})
    elif by == "author":
        _require(works, ["author_ids"])
        d = (
            works[[id_column, "author_ids", "year"]]
            .explode("author_ids")
            .rename(columns={"author_ids": "id"})
        )
    else:
        raise ValueError("by must be source or author.")
    counts = d.dropna(subset=["id", "year"]).groupby(["id", "year"])[id_column].nunique()
    rows = []
    for uid, s in counts.groupby(level=0):
        s = s.droplevel(0).sort_index()
        for y, n in s.items():
            prev = s[(s.index < y) & (s.index >= y - history)]
            if n < min_works or prev.empty:
                continue
            med = float(prev.median())
            if med > 0 and n >= factor * med:
                rows.append(
                    {
                        "id": uid,
                        "year": int(y),
                        "works": int(n),
                        "previous_median": med,
                        "ratio": round(n / med, 2),
                    }
                )
    out = pd.DataFrame(rows, columns=["id", "year", "works", "previous_median", "ratio"])
    return inherit(out, works, f"productivity_spikes(by={by!r}, factor={factor})")


def figure_reuse(
    figures: pd.DataFrame,
    *,
    different_works: bool = True,
    legal_basis: str | None = None,
    **kwargs: object,
) -> pd.DataFrame:
    """The same image (or a rotated, mirrored, cropped copy) in different works.

    Needs ``pip install "metascience[images]"`` (image-archive's perceptual
    hashes).

    Parameters
    ----------
    figures
        A table with ``figure_id`` (one per figure or panel), ``openalex_id``
        (the work) and ``file`` or ``url``, such as figures extracted from
        open access PDFs or PubMed Central.
    different_works
        Keep only pairs of figures of different works.
    legal_basis
        Needed for figures whose ``reuse`` column says they are not open.
    kwargs
        Passed to ``image_archive.duplicates`` (by default ``robust=True,
        verify=True``, the setting that found most altered copies with few
        false pairs in image-archive's validation).

    Returns
    -------
    pandas.DataFrame
        ``figure_a``, ``figure_b``, ``work_a``, ``work_b``, ``distance``,
        ``transform`` and ``similarity``. Generic charts and logos also
        match: look at every pair.

    """
    try:
        from image_archive import duplicates
    except ImportError as e:  # pragma: no cover - depends on the extra
        raise ImportError('figure_reuse needs: pip install "metascience[images]"') from e
    _require(figures, ["figure_id", "openalex_id"])
    opts: dict[str, Any] = {"robust": True, "verify": True, **kwargs}
    table = figures.rename(columns={"figure_id": "photo_id"})
    pairs = duplicates(table, legal_basis=legal_basis, **opts)
    owner = dict(
        zip(figures["figure_id"].astype(str), figures["openalex_id"].astype(str), strict=True)
    )
    pairs = pairs.rename(columns={"photo_id_a": "figure_a", "photo_id_b": "figure_b"})
    pairs.insert(2, "work_a", pairs["figure_a"].astype(str).map(owner))
    pairs.insert(3, "work_b", pairs["figure_b"].astype(str).map(owner))
    if different_works:
        pairs = pairs[pairs["work_a"] != pairs["work_b"]]
    return pairs.reset_index(drop=True)


def integrity_network(
    screen: pd.DataFrame,
    works: pd.DataFrame,
    *,
    text_pairs: pd.DataFrame | None = None,
    figure_pairs: pd.DataFrame | None = None,
    min_signals: int = 1,
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Links among flagged works: shared authors, citations between them, shared text or figures.

    ``screen`` is the result of :func:`forensic_screen` (or any table with
    ``openalex_id`` and ``n_signals``); ``text_pairs`` and ``figure_pairs``
    the results of :func:`text_reuse` and :func:`figure_reuse`, whose works
    count as flagged too. Returns an edge table (``source``, ``target``,
    ``weight``, ``kind``) for :func:`metascience.clusters` or
    :func:`metascience.export_network`. Clusters of connected flagged works
    point to organised production; isolated ones to individual problems.
    """
    flagged = set(screen.loc[screen["n_signals"] >= min_signals, "openalex_id"].astype(str))
    pair_tables = [
        (t.dropna(subset=["work_a", "work_b"]), k)
        for t, k in ((text_pairs, "text_reuse"), (figure_pairs, "figure_reuse"))
        if t is not None
    ]
    for t, _ in pair_tables:
        flagged |= set(t["work_a"].astype(str)) | set(t["work_b"].astype(str))
    edges: dict[tuple[str, str, str], float] = {}

    def add(a: str, b: str, kind: str) -> None:
        if a != b:
            x, y = sorted((a, b))
            edges[(x, y, kind)] = edges.get((x, y, kind), 0) + 1

    sub = works[works[id_column].astype(str).isin(flagged)]
    if "author_ids" in sub:
        by_author: dict[str, list[str]] = {}
        for w, team in _teams(sub, id_column).items():
            for a in team:
                by_author.setdefault(a, []).append(w)
        for ws in by_author.values():
            for i in range(len(ws)):
                for j in range(i + 1, len(ws)):
                    add(ws[i], ws[j], "shared_author")
    if "referenced_works" in sub:
        for c, d in _citations(sub, id_column).itertuples(index=False, name=None):
            if d in flagged:
                add(c, d, "citation")
    for t, kind in pair_tables:
        for a, b in zip(t["work_a"].astype(str), t["work_b"].astype(str), strict=True):
            add(a, b, kind)
    out = pd.DataFrame(
        [(x, y, w, k) for (x, y, k), w in edges.items()],
        columns=["source", "target", "weight", "kind"],
    )
    out = out.sort_values(["kind", "weight"], ascending=[True, False], kind="stable").reset_index(
        drop=True
    )
    return inherit(out, works, f"integrity_network(min_signals={min_signals})")
