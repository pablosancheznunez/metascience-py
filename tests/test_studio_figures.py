import pytest
from conftest import FakeSession

import metascience as ms

pytest.importorskip("matplotlib")


def test_three_field_figure() -> None:
    from metascience.studio.figures import three_field_figure

    links = ms.three_fields(ms.example_works(), top=8)
    figure = three_field_figure(links, title="Three fields")
    assert figure is not None and figure.png[:4] == b"\x89PNG" and b"<svg" in figure.svg
    assert three_field_figure(links.iloc[0:0]) is None


def test_suggest() -> None:
    def handler(url, params):
        assert url.endswith("/autocomplete/sources") and params["q"] == "scientometr"
        row = {"id": "https://openalex.org/S148561398", "display_name": "Scientometrics",
               "hint": "Springer", "works_count": 8573}
        return {"results": [row]}

    client = ms.OpenAlexClient(cache_dir=None, session=FakeSession(handler), api_key="")
    found = ms.suggest("sources", "scientometr", client=client)
    assert found.iloc[0].to_dict() == {
        "id": "S148561398", "name": "Scientometrics", "hint": "Springer",
        "works": 8573, "filter": "primary_location.source.id",
    }
    assert ms.suggest("sources", "s", client=client).empty
    with pytest.raises(ValueError):
        ms.suggest("journals", "abc", client=client)
