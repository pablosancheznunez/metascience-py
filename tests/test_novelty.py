import pandas as pd

import metascience as ms


def test_disruption() -> None:
    # F cites R1, R2. X cites F only (i). Y cites F and R1 (j). Z cites R2 only (k).
    works = pd.DataFrame(
        {
            "openalex_id": ["F", "X", "Y", "Z", "R1", "R2"],
            "referenced_works": [["R1", "R2"], ["F"], ["F", "R1"], ["R2"], [], []],
            "year": [2000, 2001, 2010, 2002, 1990, 1995],
        }
    )
    d = ms.disruption(works, ["F"]).iloc[0]
    assert (d["n_i"], d["n_j"], d["n_k"]) == (1, 1, 1) and d["cd"] == 0.0
    d5 = ms.disruption(works, ["F"], window=5).iloc[0]
    assert (d5["n_i"], d5["n_j"], d5["n_k"]) == (1, 0, 1) and d5["cd"] == 0.5
    assert ms.disruption(works).set_index("work_id").loc["R1", "n_k"] == 0


def test_combination_novelty() -> None:
    works = pd.DataFrame(
        {
            "openalex_id": ["R1", "R2", "R3", "P1", "P2"],
            "source_id": ["J1", "J2", "J3", None, None],
            "year": [1990, 1990, 1990, 2000, 2001],
            "referenced_works": ["", "", "", "R1; R2", "R1; R2; R3"],
        }
    )
    nov = ms.combination_novelty(works).set_index("work_id")
    assert nov.loc["P1", "novelty"] == 1.0
    assert nov.loc["P2", "new_pairs"] == 2 and nov.loc["P2", "pairs"] == 3
    assert len(ms.citation_links(works)) == 5
