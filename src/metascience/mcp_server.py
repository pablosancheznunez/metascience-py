"""metascience as an MCP server, so that an AI assistant can run studies with it.

Start it with ``metascience mcp`` (needs ``pip install "metascience[mcp]"``)
and add it to an assistant that speaks the Model Context Protocol, such as
Claude Desktop or Claude Code::

    {"mcpServers": {"metascience": {"command": "metascience", "args": ["mcp"]}}}

The server keeps one set of works in memory. The assistant loads it (the
example, an OpenAlex search, export files or a list of DOIs), asks one of the
ready questions of the studio, and saves the answer as a results pack. Every
step is recorded as Python code, so what the assistant did can be checked
and run again without it.

The tools are plain methods of :class:`Assistant`, usable and testable
without the MCP library.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from . import __version__
from .studio.exports import flat, script
from .studio.methods import methods_text
from .studio.recipes import RECIPES, Step, results_pack, run_recipe

__all__ = ["Assistant", "build_server", "main"]

INSTRUCTIONS = (
    "metascience studies scholarly literature with open data (OpenAlex): production, open access, "
    "impact, collaboration, themes, citation networks and research integrity. Load works first "
    "(load_example, search_openalex, read_files or load_dois), then call questions and answer. "
    "Every step is recorded as Python code (script). Tables are summaries: say so when you report them, "
    "and cite the package with the reference in the methods text."
)


def _markdown(df: pd.DataFrame | pd.Series, rows: int = 10) -> str:
    table = flat(df).head(rows)
    floats = table.select_dtypes("float").columns
    table[floats] = table[floats].round(3)
    try:
        return str(table.to_markdown(index=False))
    except ImportError:  # tabulate is optional
        return table.to_csv(index=False)


class Assistant:
    """The state of one conversation: the works, the code that produced them and the last answer."""

    def __init__(self) -> None:
        self.works: pd.DataFrame | None = None
        self.code: list[str] = []
        self.label = ""
        self.answer: tuple[str, dict[str, Any], list[Step]] | None = None

    def _load(self, works: pd.DataFrame, label: str, code: list[str]) -> str:
        self.works, self.label, self.code, self.answer = (
            works.reset_index(drop=True),
            label,
            code,
            None,
        )
        return self.summary()

    def _need(self) -> pd.DataFrame:
        if self.works is None:
            raise ValueError(
                "No works loaded: call load_example, search_openalex, read_files or load_dois first."
            )
        return self.works

    # loading --------------------------------------------------------------------------------------

    def load_example(self) -> str:
        """Load the example: 500 articles on paper mills and tortured phrases (OpenAlex, 2015-2025)."""
        from .examples import example_works

        return self._load(example_works(), "Example: paper mills", ["works = ms.example_works()"])

    def search_openalex(
        self,
        search: str,
        year_from: int = 2015,
        year_to: int = 2025,
        max_works: int = 1000,
        work_type: str = "article",
    ) -> str:
        """Download works from OpenAlex whose title or abstract match ``search`` (Boolean: AND, OR, NOT, quotes).

        The most cited ``max_works`` are kept, with their references.
        """
        from .openalex import fetch_works

        args: dict[str, Any] = {"search": search, "years": (int(year_from), int(year_to)), "max_works": int(max_works),
                                "include_references": True}  # fmt: skip
        if work_type and work_type != "any":
            args["types"] = work_type
        works = fetch_works(**args)
        call = ", ".join(f"{k}={v!r}" for k, v in args.items())
        return self._load(works, search, [f"works = ms.fetch_works({call})"])

    def read_files(self, paths: list[str], complete_with_openalex: bool = True) -> str:
        """Read export files: Web of Science, Scopus, Dimensions, Lens, PubMed or bibliometrix.

        With ``complete_with_openalex`` the records are looked up in OpenAlex by
        DOI, which every analysis needs.
        """
        from .importers import enrich, read_exports

        exported = read_exports([Path(p) for p in paths])
        code = [f"exported = ms.read_exports({[str(p) for p in paths]!r})"]
        works = exported
        if complete_with_openalex:
            works = enrich(exported, include_references=True)
            works = works[works["matched"]]
            code += ["works = ms.enrich(exported, include_references=True)",
                     'works = works[works["matched"]].reset_index(drop=True)']  # fmt: skip
        else:
            code.append("works = exported")
        return self._load(works, ", ".join(Path(p).name for p in paths), code)

    def load_dois(self, dois: list[str]) -> str:
        """Look a list of DOIs up in OpenAlex (for example the studies cited in a scicomm corpus)."""
        from .importers import enrich

        works = enrich(pd.DataFrame({"doi": dois}), include_references=True)
        works = works[works["matched"]]
        code = [f"works = ms.enrich(pd.DataFrame({{'doi': {list(dois)!r}}}), include_references=True)",
                'works = works[works["matched"]].reset_index(drop=True)']  # fmt: skip
        return self._load(works, f"{len(works)} DOIs", code)

    # looking ---------------------------------------------------------------------------------------

    def summary(self) -> str:
        """Describe the works loaded: how many, which years, the main sources and countries."""
        works = self._need()
        lines = [f"{len(works):,} works loaded ({self.label})."]
        if "year" in works and works["year"].notna().any():
            lines.append(f"Years: {int(works['year'].min())}-{int(works['year'].max())}.")
        if "source" in works:
            top = works["source"].value_counts().head(5)
            lines.append("Main sources: " + "; ".join(f"{k} ({v})" for k, v in top.items()) + ".")
        if "countries" in works:
            top = works["countries"].explode().value_counts().head(5)
            lines.append("Main countries: " + "; ".join(f"{k} ({v})" for k, v in top.items()) + ".")
        lines.append("Ready questions: " + ", ".join(RECIPES) + " (see questions).")
        return "\n".join(lines)

    def questions(self) -> str:
        """List the ready research questions that ``answer`` can run."""
        return "\n".join(f"- {r.id}: {r.question[1]}" for r in RECIPES.values())

    def answer_question(self, question: str) -> str:
        """Run every analysis that answers a ready question and return its tables and methods text."""
        works = self._need()
        if question not in RECIPES:
            raise ValueError(f"Unknown question {question!r}; choose one of {', '.join(RECIPES)}.")
        recipe = RECIPES[question]
        results, skipped = run_recipe(recipe, works)
        for step in recipe.steps:
            if step.name in results and step.code not in self.code:
                self.code.append(step.code)
        self.answer = (question, results, skipped)
        parts = [f"# {recipe.title[1]}", recipe.question[1], ""]
        for step in recipe.steps:
            if step.name in results:
                value = results[step.name]
                parts += [
                    f"## {step.heading[1]}",
                    _markdown(value) if len(value) else "Nothing to report.",
                    "",
                ]
        if skipped:
            parts.append(
                "Not computed with these data: " + ", ".join(s.heading[1] for s in skipped) + "."
            )
        parts.append(methods_text(self.code, n=len(works), lang="en"))
        return "\n".join(parts)

    def save_answer(self, path: str, language: str = "en") -> str:
        """Save the last answer as a zip: report (HTML), tables (Excel), code and methods."""
        if self.answer is None:
            raise ValueError("No answer yet: call answer first.")
        question, results, skipped = self.answer
        data = results_pack(
            RECIPES[question], self._need(), results, self.code, lang=language, skipped=skipped
        )
        out = Path(path).expanduser()
        if out.suffix != ".zip":
            out = out.with_suffix(".zip")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        return f"Saved {out.resolve()} ({len(data):,} bytes)."

    def methods(self, language: str = "en") -> str:
        """Draft the methods section of what was done, with its references."""
        return methods_text(
            self.code, n=None if self.works is None else len(self.works), lang=language
        )

    def script(self) -> str:
        """Return the Python code of everything done so far; it repeats the analysis without the assistant."""
        return script(self.code, title=f"Analysis made with metascience {__version__} through MCP")


def build_server(assistant: Assistant | None = None) -> Any:
    """Return the MCP server, with one tool per method of :class:`Assistant`."""
    try:  # mcp 2
        from mcp.server.mcpserver import MCPServer as Server
    except ImportError:  # mcp 1
        from mcp.server.fastmcp import FastMCP as Server  # type: ignore[no-redef,attr-defined,unused-ignore]

    helper = assistant or Assistant()
    server = Server("metascience", instructions=INSTRUCTIONS)
    for name in ("load_example", "search_openalex", "read_files", "load_dois", "summary", "questions",
                 "answer_question", "save_answer", "methods", "script"):  # fmt: skip
        server.tool(name=name.replace("answer_question", "answer"))(getattr(helper, name))
    return server


def main() -> int:
    """Run the server on standard input and output."""
    try:
        server = build_server()
    except ImportError:
        import sys

        print(
            'The MCP server needs the mcp library: pip install "metascience[mcp]"', file=sys.stderr
        )
        return 1
    server.run()
    return 0
