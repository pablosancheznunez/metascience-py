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

import pandas as pd

from .openaccess import _require
from .openalex import OpenAlexClient, short_id
from .provenance import inherit, stamp
from .stats import wilson_ci

#: A small, documented sample of "tortured phrases" (Cabanac et al., 2021):
#: nonsensical paraphrases of established terms produced by paraphrasing
#: tools, typical of paper-mill output. Extend it with :func:`load_phrases`.
TORTURED_PHRASES: dict[str, str] = {
    "counterfeit consciousness": "artificial intelligence",
    "profound learning": "deep learning",
    "colossal information": "big data",
    "irregular woodland": "random forest",
    "bosom peril": "breast cancer",
    "bosom malignant growth": "breast cancer",
    "flag to commotion": "signal to noise",
    "mean square blunder": "mean square error",
    "neural organization": "neural network",
    "cloud figuring": "cloud computing",
    "remote sensor organize": "wireless sensor network",
    "subterranean insect state": "ant colony",
    "straight relapse": "linear regression",
    "calculated relapse": "logistic regression",
    "help vector machine": "support vector machine",
}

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
                                                                 table["expected"].fillna(""),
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
    out = works[works["source_suspected_hijacked"].fillna(False).astype(bool)]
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
    norm = (works["title"].fillna("").str.lower()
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
    data = works.assign(_r=works["is_retracted"].fillna(False).astype(int))
    if data[by].map(lambda v: isinstance(v, list)).any():
        data = data.explode(by)
    overall = float(works["is_retracted"].fillna(False).astype(int).mean()) if len(works) else 0.0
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
                rows.append({"author_id": author_id, "year": int(year), "works": int(n),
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

    def add(ids, label):
        for i in ids:
            signals.setdefault(i, []).append(label)

    if "is_retracted" in works:
        add(works.loc[works["is_retracted"].fillna(False).astype(bool), "openalex_id"],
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

    meta = works.set_index("openalex_id")
    rows = [{"openalex_id": wid, "doi": meta.at[wid, "doi"] if "doi" in meta else None,
             "title": meta.at[wid, "title"] if "title" in meta else None,
             "n_signals": len(s), "signals": s} for wid, s in signals.items()]
    out = pd.DataFrame(rows, columns=["openalex_id", "doi", "title", "n_signals", "signals"])
    out = out.sort_values("n_signals", ascending=False).reset_index(drop=True)
    return inherit(out, works, "forensic_screen()")
