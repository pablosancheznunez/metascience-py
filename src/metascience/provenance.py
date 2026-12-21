"""Record how each table was made, so that analyses can be repeated.

Every table returned by this package carries a ``provenance`` entry in
``df.attrs``: data source, exact query, retrieval time, total number of
results reported by the source and the version of ``metascience`` used.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

import pandas as pd

from . import __version__

T = TypeVar("T", pd.DataFrame, pd.Series)


def stamp(obj: T, *, source: str, query: dict[str, Any], **extra: Any) -> T:
    """Attach provenance to a DataFrame or Series (in ``obj.attrs``) and return it."""
    info: dict[str, Any] = {
        "source": source,
        "query": query,
        "retrieved": extra.pop("retrieved", None),
        "created": datetime.now(timezone.utc).isoformat(),
        "metascience_version": __version__,
    }
    info.update(extra)
    if isinstance(obj, pd.DataFrame):
        info["n_rows"] = len(obj)
    obj.attrs["provenance"] = info
    return obj


def inherit(out: T, src: pd.DataFrame | pd.Series, step: str) -> T:
    """Copy the provenance of ``src`` to a derived table, noting the step applied."""
    info: dict[str, Any] = provenance(src)
    if info:
        info["derived_by"] = [*info.get("derived_by", []), step]
        out.attrs["provenance"] = info
    return out


def provenance(obj: pd.DataFrame | pd.Series) -> dict[str, Any]:
    """Return the provenance record of a table (empty if it has none)."""
    return dict(obj.attrs.get("provenance", {}))


def save(obj: pd.DataFrame | pd.Series, path: str | Path, **to_csv_kwargs: Any) -> Path:
    """Save a table as CSV plus a ``<name>.provenance.json`` file next to it.

    Returns the path of the provenance file.
    """
    path = Path(path)
    obj.to_csv(path, **to_csv_kwargs)
    meta_path = path.with_name(path.stem + ".provenance.json")
    record = provenance(obj) or {"note": "no provenance recorded"}
    meta_path.write_text(json.dumps(record, indent=2, default=str), encoding="utf-8")
    return meta_path
