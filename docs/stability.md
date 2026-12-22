# Stability and updates

metascience is meant to be used for years without being reinstalled for every
change in the world it reads. This page says what can change, how you will
hear about it, and what can be updated without a new release.

## Versions

The package follows [semantic versioning](https://semver.org/).

- **Before 1.0** (now), a minor version (0.x → 0.y) may change the public
  interface, but only after a deprecation period (below). Patch versions
  (0.x.y) only fix bugs.
- **From 1.0**, the functions, arguments and columns documented in the
  [reference](api.md) are stable: they change only in a major version.

The public interface is what `import metascience` exposes and the reference
documents. Names that start with an underscore, and the exact wording of
messages, are not part of it.

## Deprecations

A function, argument or column that is going to change keeps working for at
least two minor versions and six months, and raises a `DeprecationWarning`
that names its replacement. The [changelog](changelog.md) lists every
deprecation. To see them in your own code:

```python
import warnings
warnings.simplefilter("default", DeprecationWarning)
```

## Reference tables: updated without a new release

The list of tortured phrases (`forensics.TORTURED_PHRASES`) grows as new ones are
reported, faster than the package needs new code. It is a table that can be
updated on its own:

```python
import metascience as ms

ms.update_catalogs()     # download the latest tables from the repository
ms.catalog_info()        # which copy of each table is in use, with its date and checksum
ms.reset_catalogs()      # go back to the tables shipped with the package
```

The new tables are in use at once. In the studio, **Reference data** in the
sidebar does the same with a button, says from which day the tables are, and
goes back to the originals; the methods text names the updated tables, with
their date and checksum.

A downloaded table is kept only if it has exactly the columns (or fields) of
the shipped one, so an update can never break the code that reads it.
`update_catalogs(ref="v1.0.0")` takes the tables of a given release, for an
exact replication. Report `catalog_info()` in your methods or data package.
The tables are kept in your data folder (`METASCIENCE_DATA` sets another one).

## Dependencies: installed in the versions that were tested

The double-click installers use the versions of pandas, Streamlit and the rest
listed in
[`install/constraints.txt`](https://github.com/pablosancheznunez/metascience-py/blob/main/install/constraints.txt),
which the tests run against, so a new release of one of them cannot break a new
installation. If they do not suit the Python on the computer, the latest ones
are installed. With `pip` you can use the same list:

```
pip install -c https://raw.githubusercontent.com/pablosancheznunez/metascience-py/main/install/constraints.txt "metascience[app]"
```

## Sources that change

OpenAlex, Crossref and Unpaywall change their interfaces from time to time. Live
tests run against them every week on GitHub Actions and open an issue when
one breaks, so fixes come before most users notice.

A source is asked twice, and the issue is opened only when it fails two weeks in a
row and closed when it recovers. In the studio, a source that does not answer
leaves your data as they were, and the other sources and steps still work.
