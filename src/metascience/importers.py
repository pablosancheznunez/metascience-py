"""Read exports from Web of Science, Scopus, Dimensions and The Lens, and
complete them with OpenAlex.

Many studies start from a set of records exported from a bibliographic
database. :func:`read_export` turns those files into one common table.
:func:`enrich` then looks the DOIs up in OpenAlex, so that every indicator in
this package can be computed for the exported set.

Export formats change little over time, but column names differ between
versions and languages. The readers look for several known names per field
and ignore what they do not recognise.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import pandas as pd

from ._http import batched, normalize_doi
from .openalex import SELECT_FIELDS, OpenAlexClient, works_to_frame
from .provenance import stamp

#: Columns of the table returned by the readers.
EXPORT_COLUMNS = ("doi", "title", "year", "source", "type", "n_authors", "cited_by_count",
                  "record_id", "database")

# Field -> candidate column names (case-insensitive), per database.
ALIASES: dict[str, dict[str, tuple[str, ...]]] = {
    "scopus": {
        "doi": ("doi",),
        "title": ("title",),
        "year": ("year",),
        "source": ("source title",),
        "type": ("document type",),
        "authors": ("authors", "author full names"),
        "cited_by_count": ("cited by",),
        "record_id": ("eid",),
    },
    "dimensions": {
        "doi": ("doi",),
        "title": ("title",),
        "year": ("pubyear", "publication year"),
        "source": ("source title",),
        "type": ("publication type",),
        "authors": ("authors",),
        "cited_by_count": ("times cited",),
        "record_id": ("publication id",),
    },
    "lens": {
        "doi": ("doi",),
        "title": ("title",),
        "year": ("publication year",),
        "source": ("source title",),
        "type": ("publication type",),
        "authors": ("author/s", "authors"),
        "cited_by_count": ("citing works count", "scholarly citation count"),
        "record_id": ("lens id",),
    },
    "wos": {
        "doi": ("di",),
        "title": ("ti",),
        "year": ("py",),
        "source": ("so",),
        "type": ("dt", "pt"),
        "authors": ("au", "af"),
        "cited_by_count": ("tc", "z9"),
        "record_id": ("ut",),
    },
}


def read_export(path: str | Path, database: str | None = None) -> pd.DataFrame:
    """Read an export file into the common table (:data:`EXPORT_COLUMNS`).

    Parameters
    ----------
    path:
        The exported file: Web of Science plain text or tab-delimited,
        Scopus CSV, Dimensions CSV or Lens CSV.
    database:
        ``"wos"``, ``"scopus"``, ``"dimensions"`` or ``"lens"``. Detected
        from the file when omitted.
    """
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    database = database or detect_database(text)
    if database == "wos" and _is_wos_plaintext(text):
        raw = _read_wos_plaintext(text)
    elif database == "wos":
        raw = pd.read_csv(io.StringIO(text), sep="\t", dtype=str, quoting=csv.QUOTE_NONE,
                          index_col=False)
    else:
        if text.lower().startswith(("about the data", '"about the data')):
            text = text.split("\n", 1)[1]  # Dimensions puts a note above the header
        raw = pd.read_csv(io.StringIO(text), dtype=str)
    out = _normalise(raw, database)
    return stamp(out, source=f"{database} export", query={"file": path.name},
                 n_records=len(out))


def read_exports(paths: list[str | Path], database: str | None = None) -> pd.DataFrame:
    """Read several export files and remove duplicate records (by DOI, then title)."""
    frames = [read_export(p, database) for p in paths]
    out = pd.concat(frames, ignore_index=True)
    with_doi = out[out["doi"].notna()].drop_duplicates("doi")
    without = out[out["doi"].isna()]
    without = without.assign(_t=without["title"].str.lower().str.strip()).drop_duplicates(
        "_t").drop(columns="_t")
    out = pd.concat([with_doi, without], ignore_index=True)
    return stamp(out, source="exports", query={"files": [Path(p).name for p in paths]},
                 n_records=len(out))


def detect_database(text: str) -> str:
    """Guess which database produced an export from its first lines."""
    head = text[:3000].lower()
    first = head.splitlines()[0] if head else ""
    if _is_wos_plaintext(text) or first.startswith("pt\t") or "\tut\t" in first:
        return "wos"
    if "eid" in first and "source title" in first:
        return "scopus"
    if "lens id" in first:
        return "lens"
    if head.startswith(("about the data", '"about the data')) or "publication id" in first:
        return "dimensions"
    raise ValueError("Could not detect the database; pass database='wos', 'scopus', "
                     "'dimensions' or 'lens'.")


def enrich(
    exported: pd.DataFrame,
    *,
    batch_size: int = 100,
    include_references: bool = False,
    include_abstracts: bool = False,
    client: OpenAlexClient | None = None,
) -> pd.DataFrame:
    """Look up exported records in OpenAlex by DOI.

    Returns the OpenAlex works table (all the usual columns) for the records
    found, plus the export's own columns prefixed with ``export_``, and a
    ``matched`` column. Records without a DOI, or not found, are kept with
    ``matched = False`` so that coverage can be reported.
    """
    if not 1 <= batch_size <= 100:
        raise ValueError("batch_size must be between 1 and 100 (OpenAlex limit).")
    client = client or OpenAlexClient()
    dois = sorted(set(exported["doi"].dropna()))
    raw: list[dict[str, Any]] = []
    select = (SELECT_FIELDS + (("referenced_works",) if include_references else ())
              + (("abstract_inverted_index",) if include_abstracts else ()))
    for batch in batched(dois, batch_size):
        raw.extend(client.iter_works({"doi": batch}, per_page=batch_size, select=select))
    found = works_to_frame(raw, include_references, include_abstracts)
    left = exported.add_prefix("export_").rename(columns={"export_doi": "doi"})
    merged = left.merge(found, on="doi", how="left")
    merged["matched"] = merged["openalex_id"].notna()
    return stamp(merged, source="OpenAlex (by DOI)",
                 query={"dois": len(dois), "matched": int(merged["matched"].sum())},
                 retrieved=client.last_retrieved, n_records=len(exported))


# -- internals ---------------------------------------------------------------


def _is_wos_plaintext(text: str) -> bool:
    head = text.lstrip()[:200]
    return head.startswith("FN ") or (head.startswith("PT ") and "\nER" in text)


def _read_wos_plaintext(text: str) -> pd.DataFrame:
    records, current, tag = [], {}, None
    for line in text.splitlines():
        if not line.strip():
            continue
        if line.startswith("ER"):
            records.append(current)
            current, tag = {}, None
            continue
        if line.startswith(("FN ", "VR ", "EF")):
            continue
        if line[:2].strip() and (len(line) == 2 or line[2] == " "):
            tag, value = line[:2], line[3:]
            current[tag] = value if tag not in current else current[tag] + "; " + value
        elif tag:
            sep = "; " if tag in ("AU", "AF") else " "
            current[tag] = current[tag] + sep + line.strip()
    return pd.DataFrame(records, dtype=str)


def _pick(raw: pd.DataFrame, names: tuple[str, ...]) -> pd.Series | None:
    lower = {c.lower().strip(): c for c in raw.columns}
    for name in names:
        if name in lower:
            return raw[lower[name]]
    return None


def _normalise(raw: pd.DataFrame, database: str) -> pd.DataFrame:
    aliases = ALIASES[database]
    out = pd.DataFrame(index=raw.index)
    for field in ("doi", "title", "year", "source", "type", "cited_by_count", "record_id"):
        col = _pick(raw, aliases[field])
        out[field] = col if col is not None else None
    authors = _pick(raw, aliases["authors"])
    out["n_authors"] = (authors.fillna("").map(
        lambda s: len([a for a in str(s).split(";") if a.strip()])) if authors is not None
        else None)
    out["doi"] = out["doi"].map(normalize_doi)
    out["year"] = pd.to_numeric(out["year"], errors="coerce").astype("Int64")
    out["cited_by_count"] = pd.to_numeric(out["cited_by_count"], errors="coerce").astype("Int64")
    out["n_authors"] = pd.to_numeric(out["n_authors"], errors="coerce").astype("Int64")
    out["database"] = database
    return out[list(EXPORT_COLUMNS)].reset_index(drop=True)
