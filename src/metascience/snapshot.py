"""Work offline from the OpenAlex snapshot.

OpenAlex publishes its whole database as compressed JSON Lines files
(https://docs.openalex.org/download-all-data/openalex-snapshot). Reading a
local copy avoids API limits and costs, and a dated snapshot makes a study
exactly reproducible: anyone with the same snapshot gets the same numbers.

Download the ``data/works`` folder (or some ``updated_date=...`` partitions)
and point :func:`works_from_snapshot` at it.
"""

from __future__ import annotations

import gzip
import json
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd

from .openalex import normalize_ror, works_to_frame
from .provenance import stamp


def iter_snapshot(paths: str | Path | Iterable[str | Path]) -> Iterator[dict[str, Any]]:
    """Yield raw work records from snapshot files (``.gz`` or plain JSON Lines).

    ``paths`` may be files or folders; folders are searched recursively.
    """
    if isinstance(paths, (str, Path)):
        paths = [paths]
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files.extend(sorted(f for f in p.rglob("*") if f.is_file()
                                and (f.suffix in (".gz", ".jsonl", ".json"))))
        else:
            files.append(p)
    for f in files:
        opener = gzip.open if f.suffix == ".gz" else open
        with opener(f, "rt", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if line:
                    yield json.loads(line)


def works_from_snapshot(
    paths: str | Path | Iterable[str | Path],
    ror: str | list[str] | None = None,
    years: int | tuple[int, int] | None = None,
    *,
    types: str | list[str] | None = None,
    exclude_paratext: bool = True,
    include_references: bool = False,
    include_abstracts: bool = False,
    snapshot_date: str | None = None,
) -> pd.DataFrame:
    """Build the usual works table from a local OpenAlex snapshot.

    Filters work like :func:`metascience.fetch_works`. Record
    ``snapshot_date`` (the release you downloaded) for the provenance.
    """
    rors = None if ror is None else {normalize_ror(r) for r in ([ror] if isinstance(ror, str)
                                                                else ror)}
    if isinstance(years, int):
        years = (years, years)
    wanted_types = None if types is None else set([types] if isinstance(types, str) else types)

    def keep(w: dict[str, Any]) -> bool:
        if exclude_paratext and w.get("is_paratext"):
            return False
        if years and not (years[0] <= (w.get("publication_year") or 0) <= years[1]):
            return False
        if wanted_types and w.get("type") not in wanted_types:
            return False
        if rors:
            found = {i.get("ror") for a in w.get("authorships") or []
                     for i in a.get("institutions") or []}
            if not rors & found:
                return False
        return True

    works = works_to_frame((w for w in iter_snapshot(paths) if keep(w)),
                           include_references, include_abstracts)
    return stamp(works, source="OpenAlex snapshot",
                 query={"ror": sorted(rors) if rors else None, "years": years,
                        "types": sorted(wanted_types) if wanted_types else None,
                        "exclude_paratext": exclude_paratext},
                 snapshot_date=snapshot_date)
