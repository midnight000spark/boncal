# How to build and test boncal

> **Purpose.** A short entry point for whoever is going to change the code: environment, checks,
> build. The public repository is standalone — there are no oracles here, no closed infrastructure
> and no internal cross-check artifacts, so the whole loop reproduces on a clean machine.

## 1. Environment

The library has no runtime dependencies (standard library only). Development tools live under the
`dev` extra:

```bash
git clone https://github.com/midnight000spark/boncal.git
cd boncal
python3 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -e ".[dev]"
```

## 2. Checks

```bash
.venv/bin/ruff check .
.venv/bin/mypy
.venv/bin/python -m pytest -q
```

`ruff` covers style, `mypy` covers types (the package ships `py.typed`), `pytest` covers behaviour.
The public test suite checks the exported names, immutable answer types, conversions,
month-boundary behaviour, range validation, and the Bön facade's opt-in policy. It is not
the full development verification suite: in particular, the multi-time-zone subprocess
checks and historical cross-engine datasets are not shipped here. External-oracle data
is excluded from this public distribution; that is a distribution boundary, not a claim
that every external engine has a restrictive license.

CI (`.github/workflows/ci.yml`) runs exactly the same set of steps on a clean machine. Locally, a
green run and a green CI mean the same thing — CI does nothing that cannot be repeated by hand.

## 3. Building the distribution

```bash
.venv/bin/python -m build
```

This produces a wheel and an sdist in `dist/`. To check the installed wheel:

Run this from the repository root. Separate environments and `-I` keep the source tree
and user site-packages out of the imports:

```bash
python3 -m venv .venv-wheel
.venv-wheel/bin/python -m pip install dist/boncal-*.whl
.venv-wheel/bin/python -I -m boncal --version         # boncal 1.0.0
.venv-wheel/bin/python -I -c "import boncal; print(boncal.Calendar().attested_range()[:3])"

python3 -m venv .venv-sdist
.venv-sdist/bin/python -m pip install dist/boncal-*.tar.gz
.venv-sdist/bin/python -I -m boncal --version
```

The wheel has to answer without the project tree: `Calendar.attested_range()` takes the list of
cross-checked years from a compact manifest that travels with the package. The installed package
pulls in no dependencies — there are no unconditional runtime dependencies (`Requires-Dist`
contains only the `dev` extra).

## 4. Changes and documents

- **The version** is declared once — `boncal.__version__`; in `pyproject.toml` it is wired in as
  `dynamic`, and there is no copy. [Version policy](./docs/release-policy.md).
- **The public contract** is `boncal.__all__` and the types. What counts as a breaking change is in
  the same document; a change to a calculation answer is breaking as well.
- **Documents** — the [user guide](./docs/user-guide.md) (usage scenarios), the
  [API reference](./docs/api.md) (names and types), the
  [calendar model](./docs/calendar-model.md),
  [sources and limitations](./docs/sources-and-limitations.md) (what the calculation is
  cross-checked against), the [version policy](./docs/release-policy.md). The `console` blocks in
  the user guide are real output: if you rebuild the package, regenerate them, otherwise the pasted
  output becomes a second source of truth that silently ages.
- **Licenses.** Third-party components and attribution are in `NOTICE`; the rules for using
  external Bön material are there too (§10). Data from proprietary Bön applications is not used as
  a source of a rule.

## 5. Reporting a problem

Use [GitHub Issues](https://github.com/midnight000spark/boncal/issues) for bugs and suggestions.
Include a minimal runnable example, Python and boncal versions, the computational tradition,
and actual versus expected output. For calendar disagreements, include the published source
and explain its date convention. For security-sensitive reports, follow [SECURITY.md](SECURITY.md).
