# Methods and caveats

## Open access status

The status comes from OpenAlex (`open_access.oa_status`), which builds on
Unpaywall:

| Status | Meaning |
|---|---|
| `diamond` | In a fully open access journal that charges no fee to authors |
| `gold` | In a fully open access journal |
| `hybrid` | Open, with an open licence, in a subscription journal |
| `green` | Free copy in a repository only |
| `bronze` | Free to read on the publisher site, but without an open licence |
| `closed` | No free copy found |

`oa_rate` counts every status except `closed` and `unknown`. Use
`oa_agreement` to see how far OpenAlex and Unpaywall agree for your works.

## Confidence intervals

Rates come with a **Wilson score interval** (95% by default). It is reliable for
small groups and for rates near 0 or 1, such as retraction rates, where the
usual normal approximation gives impossible or misleading bounds. The interval
treats the works as a sample from a process. With a complete census it shows
how much the rate would vary for a group of that size.

## Retractions

- `is_retracted` comes from OpenAlex, which takes it mainly from Crossref and
  the Retraction Watch database. OpenAlex leaves retracted works out of its
  lists and counts by default; metascience asks for them (`include_pulled=true`).
- `update_notices` asks Crossref directly. It returns every retraction,
  correction, expression of concern or withdrawal notice for a DOI, with its
  date and source.
- `cited_after_retraction` compares publication **years**. Citations from the
  year of the retraction are left as unknown.

A retraction is a signal about a publication, not a verdict about its authors.
Many retractions come from honest error.

## Normalized impact

`fwci` (Field-Weighted Citation Impact) and the citation percentiles come from
OpenAlex. They compare each work with works of the same field, year and type:
an FWCI of 1 is the world average. FWCI is very skewed, so report the median
and the share in the top 10% together with the mean.

## APCs

`apc_list_usd` is the journal's list price. `apc_paid_usd` is OpenAlex's
estimate of what was paid. Waivers, discounts and transformative agreements
are invisible, so totals are upper-bound **estimates** of spending.

## AI disclosure

`has_ai_disclosure` comes from OpenAlex's analysis of full texts. Works
without full text in OpenAlex can never be flagged, so the rate is a lower
bound.

## Sampling

OpenAlex returns the most cited works first, so a capped download
(`max_works`) is biased towards highly cited work. Use `sample=` and `seed=`
for a reproducible random sample.

## Known limitations

- **Coverage and metadata.** Affiliations, languages and open access status in
  OpenAlex have known gaps, so run `quality_report` first.
- **Institution filter.** `ror=` matches works where *any* author is affiliated
  with the institution. It is not a fractional count.
- **Moving data.** OpenAlex and Crossref change over time. Keep the provenance,
  and use a cache folder (`cache_dir=`) or `save` to freeze the data behind a result.
