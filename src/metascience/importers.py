"""Read exports from Web of Science, Scopus, Dimensions, The Lens, PubMed and
bibliometrix, complete them with OpenAlex, and hand data back to bibliometrix.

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
    "pubmed": {
        "doi": ("doi",),
        "title": ("ti",),
        "year": ("dp",),
        "source": ("jt", "ta"),
        "type": ("pt",),
        "authors": ("au", "fau"),
        "cited_by_count": (),
        "record_id": ("pmid",),
    },
    # The data frame M of bibliometrix (R), saved with write.csv or writexl.
    "bibliometrix": {
        "doi": ("di",),
        "title": ("ti",),
        "year": ("py",),
        "source": ("so",),
        "type": ("dt",),
        "authors": ("au",),
        "cited_by_count": ("tc",),
        "record_id": ("ut", "sr"),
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
        Scopus CSV, Dimensions CSV, Lens CSV, PubMed (MEDLINE format,
        ``.nbib`` or ``.txt``) or the bibliometrix data frame saved as CSV or
        Excel.
    database:
        ``"wos"``, ``"scopus"``, ``"dimensions"``, ``"lens"``, ``"pubmed"``
        or ``"bibliometrix"``. Detected from the file when omitted.
    """
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xls"):
        raw = pd.read_excel(path, dtype=str)
        is_m = {"au", "ti", "py"} <= _lower(raw.columns)
        database = database or ("bibliometrix" if is_m else "scopus")
        out = _normalise(raw, database)
        return stamp(out, source=f"{database} export", query={"file": path.name},
                     n_records=len(out))
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    database = database or detect_database(text)
    if database == "pubmed":
        raw = _read_medline(text)
    elif database == "wos" and _is_wos_plaintext(text):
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


def read_pubmed(path: str | Path) -> pd.DataFrame:
    """Read a PubMed export in MEDLINE format (*Save > Format: PubMed*, ``.nbib`` or ``.txt``)."""
    return read_export(path, "pubmed")


def read_bibliometrix(path: str | Path) -> pd.DataFrame:
    """Read the data frame ``M`` of bibliometrix, saved from R as CSV or Excel.

    In R: ``write.csv(M, "M.csv", row.names = FALSE)`` or
    ``writexl::write_xlsx(M, "M.xlsx")``. Then complete it with
    :func:`enrich` to compute every indicator of this package.
    """
    return read_export(path, "bibliometrix")


def to_bibliometrix(works: pd.DataFrame) -> pd.DataFrame:
    """Return OpenAlex works as a bibliometrix data frame (WoS field tags).

    Save it with ``to_csv(..., index=False)`` and, in R,
    ``M <- read.csv("M.csv")`` gives a table that ``biblioAnalysis(M)``,
    ``conceptualStructure`` and biblioshiny's analyses accept. Lists are
    joined with ``";"``; references (``CR``) are OpenAlex ids.
    """

    def joined(column: str, upper: bool = False) -> pd.Series:
        if column not in works:
            return pd.Series("", index=works.index)
        values = works[column].map(lambda v: ";".join(str(x) for x in v) if isinstance(v, (list, tuple)) else ("" if v is None or v != v else str(v)))  # noqa: E501
        return values.str.upper() if upper else values

    def short(names: Any) -> str:
        out = []
        for name in names if isinstance(names, (list, tuple)) else []:
            parts = str(name).split()
            if parts:
                out.append((parts[-1] + " " + "".join(p[0] for p in parts[:-1])).strip().upper())
        return ";".join(out)

    def col(name: str) -> pd.Series:
        return works[name] if name in works else pd.Series(None, index=works.index)

    m = pd.DataFrame(index=works.index)
    m["AU"] = col("author_names").map(short)
    m["AF"] = joined("author_names", upper=True)
    m["TI"] = col("title").fillna("").astype(str).str.upper()
    m["SO"] = col("source").fillna("").astype(str).str.upper()
    m["PY"] = col("year")
    m["DI"] = col("doi").fillna("").astype(str).str.replace("https://doi.org/", "", regex=False)
    m["TC"] = col("cited_by_count")
    m["DE"] = joined("keywords", upper=True)
    m["ID"] = ""
    m["DT"] = col("type").fillna("").astype(str).str.upper()
    m["LA"] = col("language").fillna("").astype(str).str.upper()
    m["AU_CO"] = joined("countries")
    m["CR"] = joined("referenced_works")
    m["UT"] = col("openalex_id")
    m["DB"] = "OPENALEX"
    first = m["AU"].str.split(";").str[0].fillna("")
    m["SR"] = first + ", " + m["PY"].astype(str) + ", " + m["SO"]
    return m.reset_index(drop=True)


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
    if text.lstrip().startswith("PMID-"):
        return "pubmed"
    header = {c.strip().strip('"') for c in first.split(",")}
    if {"au", "ti", "py", "so"} <= header:
        return "bibliometrix"
    if _is_wos_plaintext(text) or first.startswith("pt\t") or "\tut\t" in first:
        return "wos"
    if "eid" in first and "source title" in first:
        return "scopus"
    if "lens id" in first:
        return "lens"
    if head.startswith(("about the data", '"about the data')) or "publication id" in first:
        return "dimensions"
    raise ValueError("Could not detect the database; pass database='wos', 'scopus', "
                     "'dimensions', 'lens', 'pubmed' or 'bibliometrix'.")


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


def _read_medline(text: str) -> pd.DataFrame:
    """Parse MEDLINE records: ``TAG - value`` lines, continuations indented, blank line between."""
    records: list[dict[str, str]] = []
    current: dict[str, str] = {}
    tag = None
    for line in text.splitlines():
        if not line.strip():
            if current:
                records.append(current)
            current, tag = {}, None
            continue
        if len(line) > 4 and line[4] == "-" and line[:4].strip():
            tag, value = line[:4].strip(), line[6:].strip()
            if tag in ("LID", "AID") and value.endswith("[doi]"):
                current.setdefault("DOI", value[:-5].strip())
            elif tag in ("AU", "FAU", "PT"):
                current[tag] = current[tag] + "; " + value if tag in current else value
            else:
                current.setdefault(tag, value)
        elif tag and tag in current:
            current[tag] += " " + line.strip()
    if current:
        records.append(current)
    raw = pd.DataFrame(records, dtype=str)
    if "DP" in raw:
        raw["DP"] = raw["DP"].str[:4]
    if "PT" in raw:
        raw["PT"] = raw["PT"].str.split("; ").str[0]
    return raw


def _lower(columns: Any) -> set[str]:
    return {str(c).lower().strip() for c in columns}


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
        col = _pick(raw, aliases[field]) if aliases[field] else None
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
