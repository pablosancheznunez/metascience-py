---
hide: [navigation, toc]
---

<div class="home" markdown="0">
<div class="opening">
<div>
<h1>Measure how research works, with data that anyone can check</h1>
<p class="lead">metascience is for people who study science, or have to answer for it: researchers, libraries, evaluation offices. It measures open access, integrity, impact and collaboration, and every table says where it comes from.</p>
<p class="ways"><a class="main" href="studio/">Open the studio, without code</a> <a href="tutorial/">Follow the tutorial in Python</a></p>
</div>
<figure>
<svg viewBox="0 0 560 330" role="img" aria-label="Open access share per year with 95% intervals: 39% in 2015, 62% in 2025."><line class="ax" x1="46" x2="554" y1="296.0" y2="296.0"/><text x="38" y="300.0" text-anchor="end">0%</text><line class="ax" x1="46" x2="554" y1="226.0" y2="226.0"/><text x="38" y="230.0" text-anchor="end">25%</text><line class="ax" x1="46" x2="554" y1="156.0" y2="156.0"/><text x="38" y="160.0" text-anchor="end">50%</text><line class="ax" x1="46" x2="554" y1="86.0" y2="86.0"/><text x="38" y="90.0" text-anchor="end">75%</text><line class="ax" x1="46" x2="554" y1="16.0" y2="16.0"/><text x="38" y="20.0" text-anchor="end">100%</text><line class="ci" x1="68.0" x2="68.0" y1="216.2" y2="151.9"/><circle cx="68.0" cy="185.7" r="5"/><text x="68.0" y="320" text-anchor="middle">2015</text><line class="ci" x1="115.4" x2="115.4" y1="229.4" y2="152.8"/><circle cx="115.4" cy="194.2" r="5"/><line class="ci" x1="162.8" x2="162.8" y1="206.0" y2="137.2"/><circle cx="162.8" cy="172.6" r="5"/><text x="162.8" y="320" text-anchor="middle">2017</text><line class="ci" x1="210.2" x2="210.2" y1="202.6" y2="129.4"/><circle cx="210.2" cy="166.8" r="5"/><line class="ci" x1="257.6" x2="257.6" y1="209.1" y2="123.5"/><circle cx="257.6" cy="167.4" r="5"/><text x="257.6" y="320" text-anchor="middle">2019</text><line class="ci" x1="305.0" x2="305.0" y1="196.5" y2="115.5"/><circle cx="305.0" cy="156.0" r="5"/><line class="ci" x1="352.4" x2="352.4" y1="187.7" y2="114.3"/><circle cx="352.4" cy="150.6" r="5"/><text x="352.4" y="320" text-anchor="middle">2021</text><line class="ci" x1="399.8" x2="399.8" y1="148.9" y2="76.7"/><circle cx="399.8" cy="109.3" r="5"/><line class="ci" x1="447.2" x2="447.2" y1="160.4" y2="79.7"/><circle cx="447.2" cy="116.5" r="5"/><text x="447.2" y="320" text-anchor="middle">2023</text><line class="ci" x1="494.6" x2="494.6" y1="133.9" y2="53.1"/><circle cx="494.6" cy="86.0" r="5"/><line class="ci" x1="542.0" x2="542.0" y1="172.8" y2="79.5"/><circle cx="542.0" cy="122.2" r="5"/><text x="542.0" y="320" text-anchor="middle">2025</text></svg>
<figcaption>Open access of 500 articles about paper mills, by year. Dots are shares and bars, 95% intervals: with so few works a year, most neighbouring years cannot be told apart.<br><code>ms.oa_rate(ms.example_works(), by="year", ci=True)</code></figcaption>
</figure>
</div>

<h2>What do you want to know?</h2>
<dl class="ledger">
<div><dt>How open is my institution, compared with my country and the world?</dt><dd><a href="tutorial/">Three requests to OpenAlex are enough</a></dd></div>
<div class="signal"><dt><span>Do we cite retracted work, and did we cite it after the retraction?</span></dt><dd><a href="tutorial/#3-citations-to-retracted-work">References checked against Retraction Watch</a></dd></div>
<div class="signal"><dt><span>Is there anything in these works that a person should look at?</span></dt><dd><a href="forensics/">Signals to review, never verdicts</a></dd></div>
<div><dt>What is this field about, and who works with whom?</dt><dd><a href="mapping/">Maps of themes, authors and citations</a></dd></div>
<div><dt>Can I use what I exported from Web of Science or Scopus?</dt><dd><a href="sources/">Yes, also from Dimensions, Lens and PubMed</a></dd></div>
</dl>
</div>

## Start

```bash
pip install metascience
```

```python
import metascience as ms

works = ms.example_works()                    # 500 articles, nothing to download
ms.oa_rate(works, by="year", ci=True)         # the figure above
ms.integrity_summary(works, by="year")        # retractions, ORCID, funders
ms.save(works, "works.csv")                   # and how it was made, in works.provenance.json
```

With your own data, change the first line for `ms.fetch_works(ror=..., years=(2020, 2024))`
or `ms.read_export("savedrecs.txt")`. OpenAlex gives few requests per day without
a key: [get a free one](sources.md) to have your own quota.

It also works from the [command line](cli.md) and with [AI assistants](assistants.md).
Before publishing a figure, read [methods and caveats](methods.md).

## Citing

Sánchez-Núñez, P. (2026). *metascience: metascience indicators from open scholarly data*
[Computer software]. Zenodo. <https://doi.org/10.5281/zenodo.25287026>
