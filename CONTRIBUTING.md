# Contributing

Issues and pull requests are welcome.

## Set up

```bash
git clone https://github.com/pablosancheznunez/metascience-py
cd metascience-py
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,docs]"
```

## Before opening a pull request

```bash
ruff check .
pytest -m "not live"      # offline tests, with recorded API answers
pytest -m live            # a few small calls to the real APIs
mkdocs build --strict     # documentation
```

- Tests must not need network access unless they are marked `live`.
- New indicators need a docstring, a test, an entry in `docs/api.md`, and a
  note on their caveats in `docs/methods.md`.
- Never write API keys or e-mail addresses to the cache or to provenance.

## Releasing

1. Update `__version__` in `src/metascience/__init__.py`, the version in
   `CITATION.cff`, and `CHANGELOG.md`.
2. Commit and push.
3. Publish a GitHub release named `vX.Y.Z`. The `publish` workflow uploads it
   to PyPI with Trusted Publishing.
