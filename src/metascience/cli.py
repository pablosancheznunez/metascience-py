"""Command line interface: ``metascience <command> ...``.

Examples
--------
    metascience oa --ror 0xxxxxxxx --years 2020-2024 --by-year
    metascience benchmark --ror 0xxxxxxxx --country ES --years 2024
    metascience fetch --ror 0xxxxxxxx --years 2024 -o works.csv
    metascience integrity --ror 0xxxxxxxx --years 2020-2024 --by year
    metascience forensic --ror 0xxxxxxxx --years 2024
    metascience report --ror 0xxxxxxxx --years 2020-2024 -o report.html
    metascience import savedrecs.txt scopus.csv --report report.html -o works.csv
    metascience app
    metascience mcp
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import cast

import pandas as pd

from . import __version__
from ._http import APIError
from .cite import cite
from .forensics import forensic_screen
from .importers import enrich, read_exports
from .integrity import integrity_summary
from .openaccess import NOT_OPEN, benchmark_oa, oa_breakdown, oa_counts, oa_rate
from .openalex import OpenAlexClient, fetch_works
from .provenance import save
from .quality import quality_report
from .report import report
from .stats import proportion_table


def _run_app() -> int:
    import importlib.util
    import subprocess
    from pathlib import Path

    if importlib.util.find_spec("streamlit") is None:
        print('The app needs Streamlit: pip install "metascience[app]"', file=sys.stderr)
        return 1
    app = Path(__file__).with_name("app.py")
    from .studio.theme import STREAMLIT_FLAGS

    return subprocess.call([sys.executable, "-m", "streamlit", "run", str(app), *STREAMLIT_FLAGS])


def oa_counts_share(counts: pd.DataFrame) -> pd.DataFrame:
    """Turn an ``oa_counts`` table into shares, keeping ``n``."""
    statuses = [c for c in counts.columns if c != "n"]
    out = counts[statuses].div(counts["n"].where(counts["n"] > 0), axis=0)
    out["n"] = counts["n"]
    return out


def parse_years(text: str | None) -> int | tuple[int, int] | None:
    """``"2024"`` -> 2024, ``"2020-2024"`` -> (2020, 2024)."""
    if not text:
        return None
    if "-" in text:
        start, end = text.split("-", 1)
        start_i, end_i = int(start), int(end)
        if start_i > end_i:
            raise argparse.ArgumentTypeError(f"bad year range: {text}")
        return (start_i, end_i)
    return int(text)


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--ror", action="append", help="ROR id of an institution (repeatable)")
    p.add_argument("--years", type=parse_years, help="year or range, e.g. 2020-2024")
    p.add_argument("--type", dest="types", action="append",
                   help="OpenAlex work type, e.g. article (repeatable)")
    p.add_argument("--include-paratext", action="store_true",
                   help="keep paratext (covers, front matter); excluded by default")
    p.add_argument("-o", "--output", help="save the table as CSV (+ provenance JSON)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="metascience",
        description="Metascience indicators from open scholarly data (OpenAlex, Crossref).",
    )
    parser.add_argument("--version", action="version", version=f"metascience {__version__}")
    parser.add_argument("--api-key", help="OpenAlex API key (default: $OPENALEX_API_KEY)")
    parser.add_argument("--no-cache", action="store_true", help="do not read or write the cache")
    parser.add_argument("--cache-dir", default="memory", metavar="DIR",
                        help="keep the answers in this folder (default: nothing is written)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("fetch", help="download works as a table")
    _common(p)
    p.add_argument("--max", type=int, dest="max_works", help="stop after N works")

    p = sub.add_parser("oa", help="open access breakdown")
    _common(p)
    p.add_argument("--by-year", action="store_true", help="one row per year")
    p.add_argument("--download", action="store_true",
                   help="download works instead of using OpenAlex counts (slower)")
    p.add_argument("--counts", action="store_true", help="show counts instead of shares")

    p = sub.add_parser("benchmark", help="compare open access with reference groups")
    _common(p)
    p.add_argument("--country", action="append", default=[],
                   help="ISO country code of a reference group (repeatable)")
    p.add_argument("--world", action="store_true", help="add all of OpenAlex as a reference")
    p.add_argument("--by-year", action="store_true", help="one row per group and year")

    p = sub.add_parser("integrity", help="retractions, ORCID coverage, funders")
    _common(p)
    p.add_argument("--by", help="group by this column, e.g. year")
    p.add_argument("--max", type=int, dest="max_works", help="stop after N works")

    p = sub.add_parser("quality", help="data quality report")
    _common(p)
    p.add_argument("--max", type=int, dest="max_works", help="stop after N works")

    p = sub.add_parser("forensic", help="forensic screen (signals for review, not findings)")
    _common(p)
    p.add_argument("--max", type=int, dest="max_works", help="stop after N works")

    p = sub.add_parser("report", help="full HTML report")
    _common(p)
    p.add_argument("--max", type=int, dest="max_works", help="stop after N works")
    p.add_argument("--title", default="Metascience report")

    p = sub.add_parser("import", help="read WoS/Scopus/Dimensions/Lens exports + OpenAlex")
    p.add_argument("files", nargs="+", help="exported files")
    p.add_argument("--database", choices=[
                   "wos", "scopus", "dimensions", "lens", "pubmed", "bibliometrix"])
    p.add_argument("--report", help="also write an HTML report to this file")
    p.add_argument("-o", "--output", help="save the enriched table as CSV")

    sub.add_parser("app", help="open the web interface (needs metascience[app])")
    sub.add_parser("mcp", help="serve it to AI assistants over MCP (needs metascience[mcp])")
    sub.add_parser("cite", help="how to cite metascience")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return _run(args)
    except (APIError, ValueError, OSError) as e:
        print(f"metascience: error: {e}", file=sys.stderr)
        return 1


def _run(args: argparse.Namespace) -> int:
    if args.command == "cite":
        print(cite())
        print()
        print(cite("bibtex"))
        return 0
    if args.command == "app":
        return _run_app()
    if args.command == "mcp":
        from .mcp_server import main as serve

        return serve()
    client = OpenAlexClient(api_key=args.api_key,
                            cache_dir=None if args.no_cache else args.cache_dir)
    if args.command == "import":
        works = enrich(read_exports(args.files, args.database), client=client)
        print(f"{int(works['matched'].sum())} of {len(works)} records found in OpenAlex")
        if args.report:
            print(f"Report: {report(works[works['matched']], args.report)}")
        if args.output:
            print(f"Saved {args.output} and {save(works, args.output, index=False)}")
        return 0
    scope = {"ror": args.ror, "years": args.years, "types": args.types,
             "exclude_paratext": not args.include_paratext, "client": client}
    if not any([args.ror, args.years, args.types]):
        print("error: give at least one of --ror, --years or --type", file=sys.stderr)
        return 2

    if args.command == "fetch":
        table = fetch_works(max_works=args.max_works, **scope)
    elif args.command == "oa":
        if args.download:
            works = fetch_works(**scope)
            table = oa_breakdown(works, by="year" if args.by_year else None,
                                 share=not args.counts)
            rate = cast(pd.DataFrame, oa_rate(works, by="year" if args.by_year else None, ci=True))
            table = table.join(rate[["oa_rate", "ci_low", "ci_high"]])
        else:
            counts = oa_counts(by_year=args.by_year, **scope)
            statuses = [c for c in counts.columns if c != "n"]
            k = counts[[c for c in statuses if c not in NOT_OPEN]].sum(axis=1)
            rate = proportion_table(k, counts["n"], name="oa_rate")
            table = counts if args.counts else oa_counts_share(counts)
            table = table.join(rate[["oa_rate", "ci_low", "ci_high"]])
            table.attrs = counts.attrs
    elif args.command == "benchmark":
        groups: dict[str, dict] = {}
        if args.ror:
            groups["target"] = {"ror": args.ror}
        for code in args.country:
            groups[code.upper()] = {
                "filters": {"authorships.institutions.country_code": code.upper()}}
        if args.world:
            groups["world"] = {}
        if len(groups) < 2:
            print("error: give --ror and at least one of --country or --world", file=sys.stderr)
            return 2
        table = benchmark_oa(groups, years=args.years, types=args.types,
                             by_year=args.by_year, client=client)
    elif args.command == "integrity":
        works = fetch_works(max_works=args.max_works, **scope)
        table = integrity_summary(works, by=args.by)
    elif args.command == "quality":
        works = fetch_works(max_works=args.max_works, **scope)
        table = quality_report(works)
    elif args.command == "forensic":
        works = fetch_works(max_works=args.max_works, include_abstracts=True, **scope)
        table = forensic_screen(works)
        table = table.assign(signals=table["signals"].str.join("; "))
        print("Signals for human review, not findings of misconduct.", file=sys.stderr)
    else:  # report
        path = report(path=args.output or "metascience_report.html", title=args.title,
                      max_works=args.max_works, **scope)
        print(f"Report: {path}")
        return 0

    if args.output:
        meta = save(table, args.output, index=args.command != "fetch")
        print(f"Saved {args.output} and {meta}")
    else:
        with pd.option_context("display.max_columns", 30, "display.width", 160,
                               "display.float_format", "{:.3f}".format):
            print(table)
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
