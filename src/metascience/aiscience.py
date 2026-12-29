"""Artificial intelligence in science: as a method, and as a writer.

* :func:`ai_methods` finds works that use or study AI (machine learning,
  deep learning, large language models...) from their titles and abstracts.
* :func:`llm_vocabulary` estimates how much of a body of writing bears the
  marks of large language models, following the *excess vocabulary* approach
  of Kobak et al. (2024): words such as *delve*, *intricate* or *showcasing*
  became far more frequent after 2022 than their earlier trend predicts.
  The estimate is for a population of texts (a field, a journal, a year),
  never evidence that a particular paper was written with a model: many
  people use these words, and models change.

Titles and abstracts come from ``fetch_works(..., include_abstracts=True)``.
For declared use of AI see :func:`metascience.ai_disclosure_rate`.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import numpy as np
import pandas as pd

from .provenance import inherit

__all__ = ["AI_TERMS", "LLM_MARKERS", "ai_methods", "llm_vocabulary"]

#: Terms that mark each family of AI methods (English and Spanish).
AI_TERMS: dict[str, list[str]] = {
    "machine_learning": [
        "machine learning",
        "random forest",
        "support vector",
        "gradient boosting",
        "xgboost",
        "aprendizaje automático",
    ],
    "deep_learning": [
        "deep learning",
        "neural network",
        "convolutional",
        "recurrent neural",
        "lstm",
        "transformer model",
        "aprendizaje profundo",
        "red neuronal",
        "redes neuronales",
    ],
    "llm": [
        "large language model",
        "language model",
        "llm",
        "llms",
        "chatgpt",
        "gpt-3",
        "gpt-4",
        "gpt-5",
        "claude",
        "gemini",
        "llama",
        "generative ai",
        "generative artificial intelligence",
        "modelo de lenguaje",
        "modelos de lenguaje",
        "inteligencia artificial generativa",
    ],
    "ai_general": [
        "artificial intelligence",
        "inteligencia artificial",
        "computer vision",
        "natural language processing",
        "reinforcement learning",
    ],
}

#: Words whose frequency rose after 2022 (Kobak et al., 2024, and later lists).
LLM_MARKERS: list[str] = [
    "delve",
    "delves",
    "delving",
    "showcasing",
    "showcases",
    "underscores",
    "underscore",
    "intricate",
    "intricacies",
    "meticulous",
    "meticulously",
    "commendable",
    "pivotal",
    "notably",
    "realm",
    "garnered",
    "unparalleled",
    "invaluable",
    "noteworthy",
    "boasts",
    "elucidate",
    "nuanced",
    "tapestry",
    "multifaceted",
    "groundbreaking",
    "comprehensive",
    "crucial",
    "enhancing",
    "exhibited",
    "insights",
    "potential",
    "particularly",
    "additionally",
    "highlighting",
    "valuable",
    "seamlessly",
    "fostering",
]


def _text(works: pd.DataFrame, columns: Sequence[str]) -> pd.Series:
    parts = [works[c].astype(object).fillna("").astype(str) for c in columns if c in works]
    if not parts:
        raise KeyError(f"No text column among {list(columns)}.")
    out = parts[0]
    for p in parts[1:]:
        out = out + " " + p
    return out.str.lower()


def ai_methods(
    works: pd.DataFrame,
    *,
    columns: Sequence[str] = ("title", "abstract"),
    id_column: str = "openalex_id",
) -> pd.DataFrame:
    """Flag works that mention AI methods, by family.

    Returns ``openalex_id``, one boolean column per family of
    :data:`AI_TERMS` (``machine_learning``, ``deep_learning``, ``llm``,
    ``ai_general``), ``any_ai`` and ``terms`` (the terms found). Mentions are
    not use: check a sample by hand before reporting prevalence.
    """
    txt = _text(works, columns)
    out = pd.DataFrame({id_column: works[id_column].to_numpy()})
    found: list[set[str]] = [set() for _ in range(len(works))]
    for fam, terms in AI_TERMS.items():
        rx = re.compile(r"\b(" + "|".join(re.escape(t) for t in terms) + r")(?:s|es)?\b")
        hits = txt.str.findall(rx)
        out[fam] = hits.map(bool).to_numpy()
        for i, h in enumerate(hits):
            found[i] |= set(h)
    out["any_ai"] = out[list(AI_TERMS)].any(axis=1)
    out["terms"] = [" | ".join(sorted(f)) or None for f in found]
    return inherit(out, works, "ai_methods")


def llm_vocabulary(
    works: pd.DataFrame,
    *,
    baseline: tuple[int, int] = (2018, 2022),
    markers: Sequence[str] = LLM_MARKERS,
    column: str = "abstract",
    by: str | None = None,
    min_texts: int = 50,
) -> pd.DataFrame:
    """Return the excess frequency of LLM-style words by year, against the trend of baseline years.

    For each marker word and year, the share of texts that contain it is
    compared with the share expected from a linear trend fitted to the
    baseline years. ``excess_gap`` (observed - expected) estimates a lower
    bound of the share of texts written with help from a model: Kobak et al.
    (2024) take the largest gap among marker words for each year.

    Parameters
    ----------
    works
        Works with ``year`` and the text column.
    baseline
        First and last year before models were common.
    markers
        Marker words.
    column
        Text column.
    by
        Optional grouping (``field``, ``source``...).
    min_texts
        Years (or groups) with fewer texts are left out.

    Returns
    -------
    pandas.DataFrame
        One row per (group,) year and word: ``texts``, ``observed``,
        ``expected``, ``excess_gap`` and ``excess_ratio``; plus, per year
        after the baseline, ``lower_bound``, the largest gap of the year (in
        rows with ``word`` = ``"(max)"``).

    """
    # joined tables repeat their row labels, and each label would bring several rows
    d = works.dropna(subset=["year"]).reset_index(drop=True)
    d["year"] = d["year"].astype(int)
    words_in = _text(d, [column]).str.findall(r"[a-z]+").map(set)
    groups = [(None, d.index)] if by is None else list(d.groupby(by).groups.items())
    rows = []
    for gname, idx in groups:
        sub = d.loc[idx]
        yrs = sub.groupby("year").size()
        yrs = yrs[yrs >= min_texts]
        if yrs.empty:
            continue
        for w in markers:
            has = words_in.loc[idx].map(lambda s, w=w: w in s)
            share = has.groupby(sub["year"]).mean().reindex(yrs.index)
            base = share[(share.index >= baseline[0]) & (share.index <= baseline[1])]
            if len(base) >= 2:
                slope, inter = np.polyfit(base.index.to_numpy(float), base.to_numpy(float), 1)
            elif len(base) == 1:
                slope, inter = 0.0, float(base.iloc[0])
            else:
                continue
            for y, obs in share.items():
                exp = max(0.0, inter + slope * float(y)) if len(base) >= 2 else inter
                rows.append(
                    {
                        "group": gname,
                        "year": int(y),
                        "word": w,
                        "texts": int(yrs[y]),
                        "observed": round(float(obs), 5),
                        "expected": round(float(exp), 5),
                        "excess_gap": round(float(obs - exp), 5),
                        "excess_ratio": round(float(obs / exp), 3) if exp > 0 else None,
                    }
                )
    out = pd.DataFrame(rows)
    if out.empty:
        cols = ["year", "word", "texts", "observed", "expected", "excess_gap", "excess_ratio"]
        out = pd.DataFrame(columns=[*([by] if by else []), *cols, "lower_bound"])
        return inherit(out, works, "llm_vocabulary")
    mx = (
        out[out["year"] > baseline[1]]
        .groupby(["group", "year"], dropna=False)["excess_gap"]
        .max()
        .clip(lower=0)
        .rename("lower_bound")
        .reset_index()
        .assign(word="(max)")
    )
    out = pd.concat([out, mx], ignore_index=True)
    out = out.drop(columns="group") if by is None else out.rename(columns={"group": by})
    return inherit(out, works, f"llm_vocabulary(baseline={baseline})")
