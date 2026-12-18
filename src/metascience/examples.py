"""A small real works table, to learn and teach without downloading anything."""

from __future__ import annotations

import gzip
import io
from importlib import resources

import pandas as pd

from .provenance import stamp

__all__ = ["example_works"]


def example_works() -> pd.DataFrame:
    """Return 500 articles on paper mills and tortured phrases (2015-2025) from OpenAlex.

    They are the 500 most cited works of the search
    ``"paper mill" OR "paper mills" OR "tortured phrases"`` in titles and
    abstracts, downloaded on 2026-12-18 with references (no abstracts). Being
    the most cited, they are not a representative sample: use them to learn
    the functions, not to draw conclusions.

    Examples
    --------
    >>> import metascience as ms
    >>> len(ms.example_works())
    500

    """
    raw = resources.files("metascience").joinpath("data/example_works.json.gz").read_bytes()
    works = pd.read_json(io.StringIO(gzip.decompress(raw).decode("utf-8")), orient="records")
    return stamp(
        works,
        source="OpenAlex (example shipped with metascience)",
        query={
            "search": '"paper mill" OR "paper mills" OR "tortured phrases"',
            "years": "2015-2025",
            "type": "article",
            "max_works": 500,
        },
        retrieved="2026-12-18",
    )
