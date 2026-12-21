"""One-call HTML report on a set of works."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, cast

import pandas as pd

from . import __version__
from .cite import cite
from .forensics import forensic_screen
from .integrity import integrity_summary
from .openaccess import license_breakdown, oa_breakdown, oa_rate
from .openalex import OpenAlexClient, fetch_works
from .practices import (
    ai_disclosure_rate,
    apc_summary,
    collaboration_summary,
    impact_summary,
    list_breakdown,
    topic_breakdown,
)
from .provenance import provenance
from .quality import quality_report

CSS = """
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:1100px;
margin:2rem auto;padding:0 1rem;color:#1d1d1f;line-height:1.5}
h1{font-size:1.8rem;margin-bottom:.2rem}h2{margin-top:2.2rem;border-bottom:1px solid #ddd;
padding-bottom:.3rem}.meta{color:#666;font-size:.9rem}
table{border-collapse:collapse;font-size:.85rem;margin:.6rem 0;overflow-x:auto;display:block}
th,td{padding:.3rem .6rem;border-bottom:1px solid #eee;text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}thead th{background:#f6f6f8}
.note{background:#fff8e6;border-left:4px solid #f0b400;padding:.6rem .9rem;font-size:.9rem}
.cite{background:#f4f8ff;border-left:4px solid #3b6fd8;padding:.6rem .9rem;font-size:.9rem}
code,pre{font-size:.8rem}pre{background:#f6f6f8;padding:.8rem;overflow-x:auto}
"""


def _table(obj: pd.DataFrame | pd.Series, pct: list[str] | None = None) -> str:
    frame = obj.to_frame() if isinstance(obj, pd.Series) else obj.copy()
    pct = pct or []
    formatters: dict[str, Any] = {}
    for col in frame.columns:
        if col in pct or str(col).endswith(("_ci_low", "_ci_high")) or col in (
                "ci_low", "ci_high", "share"):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{v:.1%}"
        elif pd.api.types.is_float_dtype(frame[col]):
            formatters[col] = lambda v: "" if pd.isna(v) else f"{v:,.2f}"
    return frame.to_html(formatters=formatters, border=0, na_rep="", escape=True)


def _section(title: str, body: str, note: str | None = None) -> str:
    out = f"<h2>{html.escape(title)}</h2>\n{body}"
    if note:
        out += f'\n<p class="note">{html.escape(note)}</p>'
    return out


def build_report(works: pd.DataFrame, title: str = "Metascience report",
                 by: str = "year") -> str:
    """Build a self-contained HTML report from a works table."""
    oa_status = oa_breakdown(works, by=by)
    oa_ci = cast(pd.DataFrame, oa_rate(works, by=by, ci=True))
    oa_table = oa_status.join(oa_ci[["oa_rate", "ci_low", "ci_high"]])
    statuses = [c for c in oa_status.columns if c != "n"]
    sections = [
        _section("Data quality", _table(quality_report(works), pct=["share"]),
                 "Check this first: indicators are only as good as the metadata."),
        _section("Open access", _table(oa_table, pct=[*statuses, "oa_rate"])
                 + "<h3>Licences</h3>" + _table(license_breakdown(works).head(10))),
        _section("Citation impact (field-normalized)",
                 _table(impact_summary(works, by=by), pct=["top_10", "top_1"]),
                 "FWCI = 1 is the world average for works of the same field, year and type."),
        _section("Collaboration", _table(collaboration_summary(works, by=by),
                                         pct=["international", "multi_institution",
                                              "single_author"])),
        _section("Research integrity", _table(integrity_summary(works, by=by),
                                              pct=["retraction_rate", "orcid_coverage",
                                                   "funder_declared"]),
                 "A retraction is a signal about a publication, not a verdict about authors."),
        _section("Article processing charges (estimates)", _table(apc_summary(works, by=by),
                                                                  pct=["share_with_apc"]),
                 "List prices from OpenAlex; waivers and agreements are not visible."),
        _section("Declared use of AI", _table(ai_disclosure_rate(works, by=by),
                                              pct=["ai_disclosure_rate"]),
                 "Detected only where OpenAlex has full text: a lower bound."),
        _section("Fields", _table(topic_breakdown(works, "field").head(15))),
        _section("Study designs", _table(list_breakdown(works, "study_designs", top=15))),
        _section("Sustainable Development Goals", _table(list_breakdown(works, "sdgs",
                                                                        top=17))),
    ]
    screen = forensic_screen(works)
    sections.append(_section(
        "Forensic screening",
        f"<p>{len(screen)} of {len(works)} works have at least one signal.</p>"
        + _table(screen.assign(signals=screen["signals"].str.join("; ")).head(50)
                 .set_index("openalex_id")),
        "Signals for human review, not findings of misconduct. Every signal has "
        "innocent explanations; check the records before drawing conclusions."))

    prov = json.dumps(provenance(works), indent=2, default=str)
    created = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>{CSS}</style></head><body>
<h1>{html.escape(title)}</h1>
<p class="meta">{len(works):,} works · generated {created} with metascience {__version__}</p>
{''.join(sections)}
<h2>Provenance</h2><pre>{html.escape(prov)}</pre>
<h2>How to cite</h2><p class="cite">{html.escape(cite())}</p>
</body></html>"""


def report(
    works: pd.DataFrame | None = None,
    path: str | Path = "metascience_report.html",
    *,
    title: str = "Metascience report",
    by: str = "year",
    client: OpenAlexClient | None = None,
    **fetch_kwargs: Any,
) -> Path:
    """Write an HTML report and return its path.

    Pass a works table, or the arguments of :func:`metascience.fetch_works`
    (``ror=``, ``years=``, ``types=``...) to download one first. Abstracts are
    downloaded too, so that the forensic screen can look for tortured phrases.
    """
    if works is None:
        fetch_kwargs.setdefault("include_abstracts", True)
        works = fetch_works(client=client, **fetch_kwargs)
    path = Path(path)
    path.write_text(build_report(works, title=title, by=by), encoding="utf-8")
    return path
