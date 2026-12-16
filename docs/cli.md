# Command line

Installing the package adds a `metascience` command (also
`python -m metascience`).

```bash
# Open access, one row per year, from OpenAlex counts (cheap)
metascience oa --ror 0xxxxxxxx --years 2020-2024 --by-year

# Same, computed from downloaded works, with confidence intervals
metascience oa --ror 0xxxxxxxx --years 2024 --download

# Compare with a country and the world
metascience benchmark --ror 0xxxxxxxx --country ES --world --years 2024 --type article

# Retractions, ORCID coverage and funders by year
metascience integrity --ror 0xxxxxxxx --years 2020-2024 --by year

# Data quality report
metascience quality --ror 0xxxxxxxx --years 2024

# Download works and save them with their provenance
metascience fetch --ror 0xxxxxxxx --years 2024 -o works.csv
```

Options common to every command:

| Option | Meaning |
|---|---|
| `--ror ID` | Institution (repeatable) |
| `--years 2024` or `2020-2024` | Publication year(s) |
| `--type article` | OpenAlex work type (repeatable) |
| `--include-paratext` | Keep covers and front matter |
| `-o FILE.csv` | Save as CSV plus `FILE.provenance.json` |
| `--api-key KEY` | OpenAlex key (default `$OPENALEX_API_KEY`) |
| `--no-cache`, `--cache-dir DIR` | Cache control |
