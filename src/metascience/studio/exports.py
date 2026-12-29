"""Files the studio writes: spreadsheets, references, networks, projects and code.

These functions do not need Streamlit, so they can be tested and used on
their own.
"""

from __future__ import annotations

import io
import json
import re
import tempfile
import zipfile
from collections.abc import Iterable, Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .. import __version__
from ..mapping import _items, export_network

__all__ = [
    "PROJECT_VERSION",
    "flat",
    "load_project",
    "network_zip",
    "save_project",
    "script",
    "to_bibtex",
    "to_excel",
    "to_ris",
]

PROJECT_VERSION = 1

#: Control characters that some abstracts carry and Excel does not accept.
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _cell(value: Any) -> Any:
    if isinstance(value, (list, tuple, set, np.ndarray)):
        return "; ".join(str(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, default=str)
    return value


def flat(table: pd.DataFrame | pd.Series) -> pd.DataFrame:
    """Return a copy with list and dict cells as text, as spreadsheets need."""
    df = table.to_frame() if isinstance(table, pd.Series) else table
    df = df.reset_index() if not isinstance(df.index, pd.RangeIndex) else df
    out = df.copy()
    out.attrs = {}
    for col in out.columns:
        if out[col].dtype == object:
            out[col] = out[col].map(_cell)
    return out


def to_excel(sheets: Mapping[str, pd.DataFrame | pd.Series]) -> bytes:
    """Return an Excel workbook with one sheet per table (needs openpyxl)."""
    buffer = io.BytesIO()
    used: set[str] = set()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for name, table in sheets.items():
            sheet = re.sub(r"[\[\]:*?/\\]", " ", str(name))[:31] or "Sheet"
            base, n = sheet, 2
            while sheet.lower() in used:
                sheet = f"{base[:28]} {n}"
                n += 1
            used.add(sheet.lower())
            clean = flat(table).map(lambda v: _CONTROL.sub(" ", v) if isinstance(v, str) else v)
            clean.to_excel(writer, sheet_name=sheet, index=False)
    return buffer.getvalue()


def _value(row: pd.Series, column: str) -> Any:
    value = row.get(column)
    if value is None or (pd.api.types.is_scalar(value) and pd.isna(value)):
        return None
    return value


def _line(value: Any) -> str:
    """Return a text in one line, as a RIS field needs."""
    return " ".join(str(value).split())


def to_ris(works: pd.DataFrame) -> str:
    """Return the works as RIS, for Zotero, Mendeley, EndNote and reviewing tools."""
    lines: list[str] = []
    for _, row in works.iterrows():
        kind = "JOUR" if _value(row, "type") in (None, "article", "review", "letter") else "GEN"
        lines.append(f"TY  - {kind}")
        if _value(row, "title"):
            lines.append(f"TI  - {_line(row['title'])}")
        for name in _items(_value(row, "author_names")):
            lines.append(f"AU  - {name}")
        if _value(row, "year") is not None:
            lines.append(f"PY  - {int(row['year'])}")
        if _value(row, "source"):
            lines.append(f"JO  - {row['source']}")
        if _value(row, "doi"):
            lines.append(f"DO  - {row['doi']}")
        for kw in _items(_value(row, "keywords")):
            lines.append(f"KW  - {kw}")
        if _value(row, "abstract"):
            lines.append(f"AB  - {_line(row['abstract'])}")
        if _value(row, "openalex_id"):
            lines.append(f"UR  - https://openalex.org/{row['openalex_id']}")
        lines.append("ER  - ")
        lines.append("")
    return "\n".join(lines)


def _bib(text: Any) -> str:
    return str(text).replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def to_bibtex(works: pd.DataFrame) -> str:
    """Return the works as BibTeX, keyed by OpenAlex id."""
    entries = []
    for i, (_, row) in enumerate(works.iterrows()):
        key = _value(row, "openalex_id") or f"work{i + 1}"
        fields = {
            "title": _value(row, "title"),
            "author": " and ".join(_items(_value(row, "author_names"))) or None,
            "journal": _value(row, "source"),
            "year": int(row["year"]) if _value(row, "year") is not None else None,
            "doi": _value(row, "doi"),
            "keywords": ", ".join(_items(_value(row, "keywords"))) or None,
        }
        body = ",\n".join(f"  {k} = {{{_bib(v)}}}" for k, v in fields.items() if v is not None)
        entries.append(f"@article{{{key},\n{body}\n}}")
    return "\n\n".join(entries) + "\n"


def network_zip(
    edges: pd.DataFrame, format: str = "vosviewer", labels: Mapping[str, str] | None = None
) -> bytes:
    """Return a zip with the files of a network for VOSviewer, Pajek or Gephi."""
    buffer = io.BytesIO()
    with tempfile.TemporaryDirectory() as tmp:
        paths = export_network(
            edges, Path(tmp) / "network", format=format, labels=dict(labels or {})
        )
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in paths:
                zf.write(p, arcname=Path(p).name)
    return buffer.getvalue()


def script(code: Iterable[str], *, title: str = "Analysis made with metascience studio") -> str:
    """Return a Python script that repeats, step by step, what was done in the studio."""
    created = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    head = [
        f"# {title}",
        f"# Written by metascience {__version__} on {created}.",
        "# Run it with Python after: pip install metascience",
        "",
        "import pandas as pd",
        "",
        "import metascience as ms",
        "",
    ]
    return "\n".join(head + list(code)) + "\n"


def save_project(
    works: pd.DataFrame, code: Iterable[str], *, settings: Mapping[str, Any] | None = None
) -> bytes:
    """Return a project file (zip): the works, the code that made them and the settings."""
    buffer = io.BytesIO()
    meta = {
        "project_version": PROJECT_VERSION,
        "metascience_version": __version__,
        "saved": datetime.now(timezone.utc).isoformat(),
        "provenance": works.attrs.get("provenance"),
        "dtypes": {str(c): str(t) for c, t in works.dtypes.items()},
        "settings": dict(settings or {}),
    }
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("works.json", works.to_json(orient="records", force_ascii=False))
        zf.writestr("analysis.py", script(code))
        zf.writestr("code.json", json.dumps(list(code), ensure_ascii=False))
        zf.writestr("project.json", json.dumps(meta, ensure_ascii=False, indent=2, default=str))
    return buffer.getvalue()


def load_project(data: bytes) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    """Read a project file written by :func:`save_project`: works, code and metadata."""
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        meta = json.loads(zf.read("project.json"))
        works = pd.read_json(io.StringIO(zf.read("works.json").decode("utf-8")), orient="records")
        code = json.loads(zf.read("code.json"))
    dtypes = meta.get("dtypes") or {}  # not in projects saved before 0.9.2
    if dtypes:
        works = works.reindex(columns=list(dtypes))
        nullable = ("Int64", "Float64", "boolean")
        works = works.astype({c: t for c, t in dtypes.items() if t in nullable})
    if meta.get("provenance"):
        works.attrs["provenance"] = meta["provenance"]
    return works, list(code), meta
