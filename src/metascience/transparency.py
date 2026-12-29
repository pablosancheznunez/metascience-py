"""Transparency: data and code availability, and registration of studies.

:func:`availability` reads availability statements and full texts with
transparent rules, in the spirit of ODDPub (Riedel, Kip & Bobrov, 2020): data
or code in a repository or with an identifier counts as open; "available on
request" does not. :func:`registrations` finds trial and study registrations
(ClinicalTrials.gov, ISRCTN, EU CTR, PROSPERO, OSF, AsPredicted). The rules
are deliberately simple: validate them on a sample read by people (with
:func:`metascience.evaluate_detector`) before reporting prevalence.
"""

from __future__ import annotations

import re
from collections.abc import Sequence

import pandas as pd

__all__ = ["CODE_REPOSITORIES", "DATA_REPOSITORIES", "availability", "registrations"]

#: Names and domains of data repositories.
DATA_REPOSITORIES = [
    "zenodo",
    "figshare",
    "dryad",
    "datadryad",
    "osf.io",
    "open science framework",
    "dataverse",
    "pangaea",
    "mendeley data",
    "data.mendeley",
    "gene expression omnibus",
    "geo accession",
    "ncbi geo",
    "sra",
    "sequence read archive",
    "arrayexpress",
    "pride archive",
    "pride database",
    "pride partner",
    "proteomexchange",
    "dbgap",
    "ega",
    "genbank",
    "ena",
    "european nucleotide archive",
    "protein data bank",
    "pdb",
    "icpsr",
    "uk data service",
    "openneuro",
    "neurovault",
    "kaggle",
    "harvard dataverse",
    "4tu",
    "edatos",
    "e-cienciadatos",
    "repositorio",
    "consorcio madroño",
    "openicpsr",
    "synapse.org",
    "flowrepository",
    "metabolights",
]
#: Names and domains of code repositories.
CODE_REPOSITORIES = [
    "github.com",
    "gitlab",
    "bitbucket",
    "code ocean",
    "codeocean",
    "software heritage",
    "zenodo",
    "osf.io",
    "cran.r-project.org",
    "pypi.org",
    "huggingface.co",
]

_DATA_CUE = re.compile(
    r"\b(data|dataset|datasets|raw data|datos|source data|supplementary data)\b[^.]{0,120}"
    r"\b(available|deposited|accessible|shared|archived|disponibles?|depositad[oa]s?)\b",
    re.IGNORECASE,
)
_CODE_CUE = re.compile(
    r"\b(code|scripts?|software|analysis code|código)\b[^.]{0,120}"
    r"\b(available|deposited|accessible|shared|archived|disponibles?)\b",
    re.IGNORECASE,
)
_REQUEST = re.compile(
    r"(upon|on|by)\s+(reasonable\s+)?request|from the corresponding author|contact the authors|"
    r"previa solicitud|bajo petición|a petición|solicitud razonable",
    re.IGNORECASE,
)
_NOT_SHARED = re.compile(
    r"not (publicly )?available|cannot be (publicly )?shared|are not shared|"
    r"no (están|son) públicos|"
    r"data sharing (is )?not applicable|not applicable",
    re.IGNORECASE,
)
_ACCESSION = re.compile(r"\b(GSE\d{3,}|PRJ[END][A-Z]\d+|SR[APRX]\d{5,}|PXD\d{5,}|E-[A-Z]{4}-\d+)\b")
_DATA_DOI = re.compile(
    r"10\.(5061|5281|6084|7910|17632|18150|5281|15468|7488|17605|21950|34810)/\S+", re.I
)

_REGISTRY = {
    "clinicaltrials_gov": re.compile(r"\bNCT\d{8}\b"),
    "isrctn": re.compile(r"\bISRCTN\d{8}\b"),
    "eu_ctr": re.compile(r"\b\d{4}-\d{6}-\d{2}\b"),
    "prospero": re.compile(r"\bCRD\d{8,11}\b"),
    "osf_registration": re.compile(
        r"osf\.io/(?:registries/)?[a-z0-9]{5}\b|\bpre-?regist", re.IGNORECASE
    ),
    "aspredicted": re.compile(r"aspredicted\.org", re.IGNORECASE),
}


def _find(low: str, items: Sequence[str]) -> str | None:
    """Return the first name that is in a text as a whole word ("ega" is not in "negative")."""
    return next((i for i in items if re.search(rf"(?<!\w){re.escape(i)}(?!\w)", low)), None)


def availability(x: pd.DataFrame | Sequence[str], *, text: str = "text") -> pd.DataFrame:
    """Classify statements of data and code availability.

    Parameters
    ----------
    x
        A table with ``unit_id`` (or ``openalex_id``) and ``text`` (an availability
        statement, methods section or full text), or texts.
    text
        Column with the text.

    Returns
    -------
    pandas.DataFrame
        ``unit_id``, ``data`` and ``code``, each ``open`` (repository,
        accession number or dataset DOI), ``on_request``, ``not_shared``,
        ``supplementary`` (only in supplementary material),
        ``statement_only`` (a statement without a location) or ``none``,
        with ``data_evidence`` (the repository or identifier found) and
        ``registered`` (a registry found).

    """
    if isinstance(x, pd.DataFrame):
        idcol = "unit_id" if "unit_id" in x else "openalex_id"
        texts = x[text].astype(object).fillna("").astype(str)
        items = list(zip(x[idcol].astype(str), texts, strict=True))
    else:
        items = [(str(i + 1), str(t or "")) for i, t in enumerate(x)]
    rows = []
    for uid, t in items:
        low = t.lower()
        repo = _find(low, DATA_REPOSITORIES)
        acc = _ACCESSION.search(t)
        ddoi = _DATA_DOI.search(t)
        evidence = repo or (acc.group(0) if acc else None) or (ddoi.group(0) if ddoi else None)
        data_stmt = (
            bool(_DATA_CUE.search(t))
            or "data availability" in low
            or "disponibilidad de datos" in low
        )
        if evidence and (data_stmt or acc or ddoi):
            data = "open"
        elif _REQUEST.search(t) and data_stmt:
            data = "on_request"
        elif _NOT_SHARED.search(t) and data_stmt:
            data = "not_shared"
        elif data_stmt and (
            "supplementary" in low
            or "supporting information" in low
            or "material suplementario" in low
        ):
            data = "supplementary"
        elif data_stmt:
            data = "statement_only"
        else:
            data = "none"
        code_stmt = bool(_CODE_CUE.search(t))
        code_repo = _find(low, CODE_REPOSITORIES)
        if code_repo and (code_stmt or "github.com" in low or "gitlab" in low):
            code = "open"
        elif code_stmt and _REQUEST.search(t):
            code = "on_request"
        elif code_stmt:
            code = "statement_only"
        else:
            code = "none"
        regs = [k for k, rx in _REGISTRY.items() if rx.search(t)]
        rows.append(
            {
                "unit_id": uid,
                "data": data,
                "data_evidence": evidence,
                "code": code,
                "code_evidence": code_repo,
                "registered": " ".join(regs) or None,
            }
        )
    if not rows:
        cols = ["unit_id", "data", "data_evidence", "code", "code_evidence", "registered"]
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows)


def registrations(x: pd.DataFrame | Sequence[str], *, text: str = "text") -> pd.DataFrame:
    """Return registration identifiers in texts: one row per unit and identifier.

    Columns: ``unit_id``, ``registry`` and ``id``.

    ``x`` is a table with ``unit_id`` (or ``openalex_id``) and ``text``, or a list of texts.
    """
    if isinstance(x, pd.DataFrame):
        idcol = "unit_id" if "unit_id" in x else "openalex_id"
        texts = x[text].astype(object).fillna("").astype(str)
        items = list(zip(x[idcol].astype(str), texts, strict=True))
    else:
        items = [(str(i + 1), str(t or "")) for i, t in enumerate(x)]
    rows = []
    for uid, t in items:
        for reg, rx in _REGISTRY.items():
            for m in dict.fromkeys(
                rx.findall(t) if rx.groups == 0 else [mm.group(0) for mm in rx.finditer(t)]
            ):
                rows.append({"unit_id": uid, "registry": reg, "id": m})
    return pd.DataFrame(rows, columns=["unit_id", "registry", "id"])
