"""Ready questions: one click runs a whole study and returns its results pack.

A recipe is a research question and the analyses that answer it. Each step
is one line of Python, and that line is what runs: the code the studio
records and exports is the analysis itself. Steps whose columns the data
lack, or that fail on them, are skipped and said so. :func:`results_pack`
puts the answer in one zip: a report, every table in Excel, the code and a
draft of the methods section.
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from html import escape
from typing import Any

import pandas as pd

import metascience as ms

from .exports import flat, script, to_excel
from .methods import methods_text

__all__ = ["RECIPES", "Recipe", "Step", "results_pack", "run_recipe"]


@dataclass(frozen=True)
class Step:
    """One analysis: its line of code, the columns it needs and the heading of its table."""

    code: str
    needs: tuple[str, ...]
    heading: tuple[str, str]

    @property
    def name(self) -> str:
        """Return the variable the step assigns."""
        return self.code.split("=", 1)[0].strip()


@dataclass(frozen=True)
class Recipe:
    """A research question and the analyses that answer it."""

    id: str
    title: tuple[str, str]
    question: tuple[str, str]
    steps: tuple[Step, ...]


RECIPES: dict[str, Recipe] = {
    r.id: r
    for r in (
        Recipe(
            "field_map",
            ("Mapa de un campo", "Map of a field"),
            (
                "¿Quién publica, dónde, sobre qué y sobre qué bases intelectuales?",
                "Who publishes, where, on what, and on which intellectual bases?",
            ),
            (
                Step('top_sources = ms.frequencies(works, "source", top=20)', ("source",), ("Fuentes", "Sources")),
                Step('top_authors = ms.frequencies(works, "author_names", top=20)', ("author_names",), ("Autores", "Authors")),
                Step('top_countries = ms.frequencies(works, "countries", top=20)', ("countries",), ("Países", "Countries")),
                Step("bradford = ms.bradford(works)", ("source",), ("Núcleo de fuentes (Bradford)", "Core sources (Bradford)")),
                Step("lotka = ms.lotka(works)", ("author_ids",), ("Productividad de autores (Lotka)", "Author productivity (Lotka)")),
                Step('oa_by_year = ms.oa_breakdown(works, by="year")', ("oa_status", "year"), ("Acceso abierto por año", "Open access per year")),
                Step('thematic_map = ms.thematic_map(works, "keywords")', ("keywords",), ("Mapa temático", "Thematic map")),
                Step('coword = ms.cooccurrence(works, "keywords", top=60, normalise="association")', ("keywords",), ("Red de co-palabras", "Co-word network")),
                Step("coword_clusters = ms.clusters(coword)", ("keywords",), ("Grupos de co-palabras", "Co-word clusters")),
                Step('cocitation = ms.cocitation(works, top=60, normalise="association")', ("referenced_works",), ("Base intelectual (cocitación)", "Intellectual base (co-citation)")),
                Step("cocitation_clusters = ms.clusters(cocitation)", ("referenced_works",), ("Escuelas de la base intelectual", "Schools of the intellectual base")),
            ),
        ),
        Recipe(
            "paper_mills",
            ("Señales de fábricas de artículos", "Paper mill signals"),
            (
                "¿Hay señales de fábricas de artículos, manipulación de citas o retractaciones en este conjunto?",
                "Are there signs of paper mills, citation manipulation or retractions in this set?",
            ),
            (
                Step('integrity = ms.integrity_summary(works, by="year")', ("year",), ("Integridad por año", "Integrity per year")),
                Step("forensic_screen = ms.forensic_screen(works)", (), ("Obras con señales", "Works with signals")),
                Step("self_citation = ms.self_citation(works)", ("referenced_works", "author_ids"), ("Autocitas", "Self-citation")),
                Step("journal_reciprocity = ms.journal_reciprocity(works)", ("referenced_works", "source"), ("Revistas que se citan entre sí", "Journals citing each other")),
                Step("productivity_spikes = ms.productivity_spikes(works)", ("source", "year"), ("Saltos de producción", "Output spikes")),
            ),
        ),
        Recipe(
            "impact_profile",
            ("Perfil de impacto", "Impact profile"),
            (
                "¿Cuánto y cómo se cita la producción de estos autores, instituciones o países?",
                "How much, and how, is the output of these authors, institutions or countries cited?",
            ),
            (
                Step('impact = ms.impact_summary(works, by="year")', ("year",), ("Impacto normalizado por año", "Normalised impact per year")),
                Step('impact_institutions = ms.unit_impact(works, by="institution", min_works=3)', ("cited_by_count",), ("Impacto por institución", "Impact per institution")),
                Step('impact_countries = ms.unit_impact(works, by="country", min_works=3)', ("cited_by_count",), ("Impacto por país", "Impact per country")),
                Step('impact_authors = ms.unit_impact(works, by="author", min_works=3)', ("cited_by_count",), ("Impacto por autor", "Impact per author")),
                Step('oa_rate = ms.oa_rate(works, by="year", ci=True)', ("oa_status", "year"), ("Acceso abierto por año", "Open access per year")),
                Step('collaboration = ms.collaboration_summary(works, by="year")', ("year",), ("Colaboración por año", "Collaboration per year")),
            ),
        ),
    )
}  # fmt: skip


def run_recipe(recipe: Recipe, works: pd.DataFrame) -> tuple[dict[str, Any], list[Step]]:
    """Run the steps of ``recipe`` that the data allow; return their results and the steps skipped."""
    space: dict[str, Any] = {"ms": ms, "works": works}
    results: dict[str, Any] = {}
    skipped: list[Step] = []
    for step in recipe.steps:
        if not all(c in works.columns for c in step.needs):
            skipped.append(step)
            continue
        try:
            exec(step.code, space)  # the recipe's own constant code, never text from the user
        except Exception:  # a step that fails on these data is skipped, not fatal
            skipped.append(step)
            continue
        results[step.name] = space[step.name]
    return results, skipped


_CSS = """
body{font-family:Georgia,serif;color:#16324A;background:#F5F8F7;max-width:960px;margin:2rem auto;padding:0 1rem;line-height:1.55}
h1{font-size:2rem;margin-bottom:.2rem}h2{border-bottom:1px solid #C9D9D3;padding-bottom:.2rem;margin-top:2.2rem}
table{border-collapse:collapse;font-size:.85rem;background:#fff;margin:.6rem 0}td,th{border:1px solid #DCE7E3;padding:.25rem .5rem;text-align:left}
th{background:#E6EEEA}.q{font-size:1.15rem;font-style:italic}.note{color:#5B6B78;font-size:.9rem}
"""


def _md_to_html(text: str) -> str:
    out = []
    for block in text.strip().split("\n\n"):
        if block.startswith("## "):
            out.append(f"<h2>{escape(block[3:])}</h2>")
        elif block.startswith("- "):
            items = "".join(f"<li>{escape(x[2:])}</li>" for x in block.splitlines())
            out.append(f"<ul>{items}</ul>")
        else:
            out.append(f"<p>{escape(block)}</p>")
    return "\n".join(out)


def _number(x: float) -> str:
    return f"{x:,.3g}"


def results_pack(
    recipe: Recipe,
    works: pd.DataFrame,
    results: dict[str, Any],
    code: Sequence[str],
    *,
    lang: str = "en",
    skipped: Sequence[Step] = (),
    paper: bool = True,
) -> bytes:
    """Return the answer to a recipe as a zip: report (HTML), tables (Excel), code, methods and paper draft.

    With ``paper`` (and python-docx and matplotlib installed), the zip also
    holds ``paper.docx``, a Word draft of the paper, and its figures.

    ``code`` is the whole analysis as recorded (loading the data included), so
    that ``analysis.py`` runs on its own.
    """
    es = lang == "es"
    i = 0 if es else 1
    tables = {k: v for k, v in results.items() if isinstance(v, pd.DataFrame | pd.Series)}
    methods = methods_text(code, n=len(works), lang=lang)
    head = recipe.title[i]
    parts = [
        f"<h1>{escape(head)}</h1>",
        f'<p class="q">{escape(recipe.question[i])}</p>',
        f'<p class="note">{len(works):,} {"registros" if es else "records"}, '
        f"{datetime.now(timezone.utc):%Y-%m-%d}</p>",
    ]
    headings = {s.name: s.heading[i] for s in recipe.steps}
    for name, value in tables.items():
        parts.append(f"<h2>{escape(headings.get(name, name))}</h2>")
        if len(value) == 0:
            nothing = "Nada que señalar con estos datos." if es else "Nothing to report with these data."
            parts.append(f'<p class="note">{nothing}</p>')
            continue
        shown = flat(value).head(30)
        parts.append(shown.to_html(index=False, border=0, float_format=_number, na_rep=""))
    if skipped:
        names = ", ".join(s.heading[i] for s in skipped)
        lead = (
            "No se pudo calcular con estos datos" if es else "Could not be computed with these data"
        )
        parts.append(f'<p class="note">{lead}: {escape(names)}.</p>')
    parts.append(_md_to_html(methods))
    html = (
        f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8"><title>{escape(head)}</title>'
        f"<style>{_CSS}</style></head><body>{''.join(parts)}</body></html>"
    )
    readme = (
        "report.html: el informe. tables.xlsx: todas las tablas. analysis.py: el código que lo repite.\n"
        "methods.md: un borrador de la sección de métodos, con sus referencias.\n"
        if es
        else "report.html: the report. tables.xlsx: every table. analysis.py: the code that repeats it.\n"
        "methods.md: a draft of the methods section, with its references.\n"
    )
    draft = _paper(tables, code, len(works), lang, recipe, headings) if paper else None
    if draft:
        readme += (
            "paper.docx: un borrador del artículo en Word, con tablas APA y figuras. figures/: las figuras (PNG y SVG).\n"
            if es
            else "paper.docx: a Word draft of the paper, with APA tables and figures. figures/: the figures (PNG and SVG).\n"
        )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("report.html", html)
        zf.writestr("tables.xlsx", to_excel(tables or {"works": works}))
        zf.writestr("analysis.py", script(code))
        zf.writestr("methods.md", methods)
        if draft:
            zf.writestr("paper.docx", draft[0])
            for fname, data in draft[1].items():
                zf.writestr(f"figures/{fname}", data)
        zf.writestr("README.txt", readme)
    return buffer.getvalue()


def _paper(
    tables: dict[str, Any], code: Sequence[str], n: int, lang: str, recipe: Recipe, headings: dict[str, str]
) -> tuple[bytes, dict[str, bytes]] | None:
    """The Word draft and its figures, or None when python-docx or matplotlib is missing."""
    try:
        import docx  # noqa: F401
        import matplotlib  # noqa: F401
    except ImportError:
        return None
    from .draft import figures, paper_draft

    i = 0 if lang == "es" else 1
    doc = paper_draft(tables, code, n=n, lang=lang, title=recipe.title[i], question=recipe.question[i], headings=headings)
    return doc, figures(tables, code, lang, headings)
