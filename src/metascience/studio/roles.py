"""The columns metascience studio asks for when someone brings their own spreadsheet of publications."""

from __future__ import annotations

from ..columns import Role

__all__ = ["ROLES"]

ROLES: list[Role] = [
    Role("title", ("título", "titulo", "ti", "article title", "nombre"), "text", True,
         ("Título de la obra.", "Title of the work.")),
    Role("doi", ("di", "identificador doi", "digital object identifier"), "text", False,
         ("DOI (con o sin https://doi.org/). Hace falta para completar con OpenAlex.",
          "DOI (with or without https://doi.org/). Needed to complete with OpenAlex.")),
    Role("year", ("año", "ano", "py", "publication year", "pubyear", "fecha", "date"), "number", False,
         ("Año de publicación.", "Year of publication.")),
    Role("source", ("revista", "fuente", "journal", "so", "source title", "publicación", "venue"), "text", False,
         ("Revista, libro o congreso.", "Journal, book or conference.")),
    Role("authors", ("autores", "autor", "autoras", "author", "au", "author names"), "list", False,
         ("Autores, separados por punto y coma.", "Authors, separated by semicolons.")),
    Role("type", ("tipo", "document type", "dt", "tipo de documento"), "text", False,
         ("Tipo de documento.", "Type of document.")),
    Role("cited_by_count", ("citas", "citations", "times cited", "tc", "cited by", "veces citado"), "number", False,
         ("Citas según tu fuente.", "Citations according to your source.")),
    Role("record_id", ("id", "identificador", "eid", "ut", "accession number"), "text", False,
         ("Identificador del registro en tu fuente.", "Identifier of the record in your source.")),
]  # fmt: skip
