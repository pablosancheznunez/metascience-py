import io
import zipfile

import pytest

import metascience as ms
from metascience.studio.methods import METHODS, REFERENCES, methods_text
from metascience.studio.recipes import RECIPES, results_pack, run_recipe


def test_every_method_cites_known_references() -> None:
    for name, (es, en, refs) in METHODS.items():
        assert hasattr(ms, name), name
        assert es and en and set(refs) <= set(REFERENCES), name


def test_methods_text() -> None:
    code = [
        "works = ms.example_works()",
        "b = ms.bradford(works)",
        "x = ms.oa_rate(works, ci=True)",
    ]
    en = methods_text(code, n=500, lang="en")
    assert en.startswith("## Methods") and "500 records" in en
    assert "Bradford, S. C. (1934)" in en and "Wilson, E. B. (1927)" in en and ms.__version__ in en
    assert methods_text(code, lang="es").startswith("## Métodos")


@pytest.mark.parametrize("recipe", list(RECIPES.values()), ids=list(RECIPES))
def test_recipes_answer_on_the_example(recipe) -> None:  # noqa: ANN001
    works = ms.example_works()
    results, skipped = run_recipe(recipe, works)
    assert not skipped and set(results) == {s.name for s in recipe.steps}
    for step in recipe.steps:
        assert step.code.split("(", 1)[0].split(".")[-1] in METHODS, step.code
    code = ["works = ms.example_works()"] + [s.code for s in recipe.steps]
    pytest.importorskip("openpyxl")
    pack = zipfile.ZipFile(
        io.BytesIO(results_pack(recipe, works, results, code, lang="es", paper=False))
    )
    assert set(pack.namelist()) == {
        "report.html",
        "tables.xlsx",
        "analysis.py",
        "methods.md",
        "README.txt",
    }
    assert recipe.title[0] in pack.read("report.html").decode()
    space: dict = {}
    exec(pack.read("analysis.py").decode(), space)  # the code repeats the analysis
    for name, value in results.items():
        assert space[name].equals(value), name


def test_recipe_skips_what_the_data_lack() -> None:
    works = ms.example_works().drop(columns=["referenced_works"])
    results, skipped = run_recipe(RECIPES["field_map"], works)
    assert {s.name for s in skipped} == {"cocitation", "cocitation_clusters"}
    assert "bradford" in results


def test_pack_carries_the_paper_draft() -> None:
    pytest.importorskip("docx")
    pytest.importorskip("matplotlib")
    pytest.importorskip("openpyxl")
    recipe = RECIPES["open_access"] if "open_access" in RECIPES else next(iter(RECIPES.values()))
    works = ms.example_works()
    results, _ = run_recipe(recipe, works)
    code = ["works = ms.example_works()"] + [s.code for s in recipe.steps]
    pack = zipfile.ZipFile(io.BytesIO(results_pack(recipe, works, results, code)))
    names = pack.namelist()
    assert "paper.docx" in names and any(
        n.startswith("figures/") and n.endswith(".png") for n in names
    )
