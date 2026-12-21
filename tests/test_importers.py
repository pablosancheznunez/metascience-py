"""Reading people's own spreadsheets of publications."""

import metascience as ms


def test_read_own_spreadsheet(tmp_path) -> None:
    from metascience.columns import guess_columns, read_spreadsheet
    from metascience.studio.roles import ROLES

    path = tmp_path / "mine.csv"
    path.write_text(
        "Título;Año;Revista;DOI;Autores\n"
        'Paper mills;2023;Nature;https://doi.org/10.1038/X;"Ana Pérez; Juan Gil"\n',
        encoding="cp1252",
    )
    guessed = guess_columns(read_spreadsheet(path), ROLES)
    assert (
        guessed["title"] == "Título" and guessed["doi"] == "DOI" and guessed["authors"] == "Autores"
    )
    columns = {v: k for k, v in guessed.items() if v}
    d = ms.read_spreadsheet(path, columns)
    assert (
        d.loc[0, "doi"] == "10.1038/x" and d.loc[0, "year"] == 2023 and d.loc[0, "n_authors"] == 2
    )
    assert d.loc[0, "database"] == "spreadsheet"
