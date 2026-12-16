"""How to cite metascience."""

from __future__ import annotations

from . import __version__

DOI = "10.5281/zenodo.25287026"
URL = "https://pablosancheznunez.com/metascience-py/"


def cite(style: str = "text") -> str:
    """Return the citation for this package.

    ``style`` is ``"text"`` (APA-like) or ``"bibtex"``. The DOI always points
    to the latest version; the version number tells readers which one you used.
    """
    if style == "bibtex":
        return (
            "@software{metascience,\n"
            "  author  = {Sánchez-Núñez, Pablo},\n"
            "  title   = {metascience: metascience indicators from open scholarly data},\n"
            f"  version = {{{__version__}}},\n"
            "  year    = {2026},\n"
            "  publisher = {Zenodo},\n"
            f"  doi     = {{{DOI}}},\n"
            f"  url     = {{https://doi.org/{DOI}}}\n"
            "}"
        )
    if style != "text":
        raise ValueError("style must be 'text' or 'bibtex'")
    return (
        "Sánchez-Núñez, P. (2026). metascience: metascience indicators from open "
        f"scholarly data (Version {__version__}) [Computer software]. Zenodo. "
        f"https://doi.org/{DOI}"
    )
