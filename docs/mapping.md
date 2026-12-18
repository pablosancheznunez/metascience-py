# Science mapping

`metascience.mapping` maps a literature: who works with whom, which themes it
has and how they change, what it builds on, and which sources and authors
form its core. Every network is an edge table (`source`, `target`, `weight`)
that you can analyse with pandas, cluster, or open in VOSviewer, Pajek or
Gephi.

## A literature to map

Start from a search in titles and abstracts, an institution, or your own Web
of Science and Scopus exports (`ms.enrich(ms.read_exports([...]))`).
`include_references=True` adds the reference lists that co-citation,
coupling and the historiograph need.

```python
import metascience as ms

works = ms.fetch_works(
    search='"paper mill" AND (retraction OR integrity OR fraud)',
    years=(2015, 2025),
    types="article",
    include_references=True,
)
```

A capped download (`max_works`) gives the most cited works first; for a
representative picture download everything or use `sample`.

## What is most frequent

```python
ms.frequencies(works, "keywords", top=20)   # also author_names, countries, source, topic...
ms.bradford(works)                          # core sources (zone 1) of the literature
ms.lotka(works)                             # authors with 1, 2, 3... works; attrs["beta"]
```

## Networks

```python
words = ms.cooccurrence(works, "keywords", top=100, normalise="association")
countries = ms.collaboration(works, "countries")          # fractional counting
base = ms.cocitation(works, top=200)                      # the intellectual base
front = ms.coupling(works)                                # the research front (cosine)

ms.clusters(words)                                        # Louvain communities
ms.export_network(words, "keywords")                      # keywords_map.txt, keywords_network.txt for VOSviewer
ms.export_network(words, "keywords", format="gephi")
```

`normalise` turns counts into similarities: `"association"` (association
strength, recommended for maps; 1 means as often as chance), `"cosine"`,
`"jaccard"`, `"inclusion"` or `"equivalence"`.

## Themes and their evolution

```python
themes = ms.thematic_map(works)              # one row per theme, with its quadrant
themes.attrs["members"]                      # which keyword is in which theme

maps, flows = ms.thematic_evolution(works, cuts=[2018, 2021])
flows                                        # how themes of one period flow into the next
```

Each theme gets Callon's **centrality** (how strongly it links to the other
themes) and **density** (how strongly its own keywords link to each other).
Split at the medians, they give four quadrants: *motor* themes (central and
developed), *niche* themes (developed but peripheral), *emerging or
declining* themes (neither) and *basic* themes (central, not yet developed).

## What the literature builds on

```python
ms.local_citations(works)        # cited by this literature, against citations by all of science
ms.historiograph(works, top=30)  # citations among the most locally cited works, with years
```

## Three fields

```python
links = ms.three_fields(works, ("author_names", "keywords", "source"), top=15)
```

`links` holds the flows between authors and keywords and between keywords
and sources, ready for a Sankey diagram (for example with plotly).

## Caveats

- OpenAlex keywords are assigned automatically; for a published map, read
  the themes and their keywords before naming them.
- Clusters depend on `resolution` and `seed`: report both, and check that
  the main themes survive small changes.
- Counts from a capped download describe the most cited part of a
  literature, not the whole of it.
