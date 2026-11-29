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
python -m venv .venv
```

Activate it with `source .venv/bin/activate` on Linux/macOS, or
`.venv\Scripts\Activate.ps1` in Windows PowerShell. Then:

```bash
python -m pip install -e ".[dev]"
```

## 2. Checks

```bash
python -m ruff check .
python -m mypy
python -m pytest -q
```

`ruff` covers style, `mypy` covers types (the package ships `py.typed`), `pytest` covers behaviour.
The public test suite checks the exported names, immutable answer types, conversions,
month-boundary behaviour, range validation, and the Bön facade's opt-in policy. It is not
the full development verification suite: in particular, the multi-time-zone subprocess
checks and historical cross-engine datasets are not shipped here. External-oracle data
is excluded from this public distribution; that is a distribution boundary, not a claim
that every external engine has a restrictive license.

CI (`.github/workflows/ci.yml`) runs these checks on Ubuntu, Windows and macOS with
Python 3.10, 3.13, 3.14 and 3.15; Ubuntu additionally covers 3.11 and 3.12.
A local result applies to the local interpreter and platform; the individual CI jobs record the other environments.
The archive checks below use temporary environments and work without shell-specific paths.

`tests/test_public_documentation.py` executes the Python snippets and CLI examples in
both READMEs and both user guides. Every Python snippet requires a following `console`
block with its complete output. Line endings are normalized; output text and spacing
are compared. Installation and development shell blocks are instructions, not executed
examples. CLI snippets without displayed output are smoke checks only.

## 3. Building and preparing a release

With the development environment active:

```bash
python -m build
python tools/release.py check dist
```

The second command inspects both archives, compares packaged source bytes and attribution,
checks runtime dependencies, and installs the wheel and sdist in separate temporary virtual
environments outside the checkout. It checks the installed version, typing marker, both
traditions, round trips, Bön behaviour, Shen refusal and `attested_range()`. The sdist
includes the public documentation, tests and maintainer tools needed to run this source loop.

CI also downloads the **original v1.0.0** wheel and sdist and checks their pinned SHA-256
hashes before installing either format. To repeat that network-dependent compatibility check:

```bash
python tools/release.py check-published
```

This command checks the original release rather than a newly built candidate or a mutable
`latest` release. A download, checksum or installation failure fails the check.

To prepare a complete candidate in one command, start from a **clean committed checkout**
of this public repository:

```bash
python tools/release.py prepare --output ../boncal-candidate
```

This uses a Git archive of the pinned commit, runs lint/types/tests, builds and verifies
both formats, then writes the wheel, sdist, `release-manifest.json` and `SHA256SUMS`.
The manifest records the commit, tree and source-file hashes. Choose a new output directory;
an existing directory is refused. Repeating the procedure is supported; byte-identical
archives across different build environments are not promised.

For a future version, commit its version and changelog first, wait for its CI, and push
the matching version tag. To also create a **draft** release:

```bash
python tools/release.py prepare --output ../boncal-candidate --draft
```

The draft mode requires GitHub CLI authentication, push permission and a remote
`v<version>` tag pointing to that exact commit. It refuses every existing release,
including a draft, so it cannot replace the published `v1.0.0`. It creates an unpublished
draft for review; publishing is a separate maintainer action. The build-only mode does
not require GitHub CLI authentication. These tools are available from a current source
checkout; the original `v1.0.0` tag retains its original contents.

## 4. Changes and documents

- **The version** is declared once — `boncal.__version__`; in `pyproject.toml` it is wired in as
  `dynamic`, and there is no copy. [Version policy](./docs/release-policy.md).
- **The public contract** is `boncal.__all__` and the types. What counts as a breaking change is in
  the same document; a change to a calculation answer is breaking as well.
- **Documents** — the [user guide](./docs/user-guide.md) (usage scenarios), the
  [API reference](./docs/api.md) (names and types), the
  [calendar model](./docs/calendar-model.md),
  [sources and limitations](./docs/sources-and-limitations.md) (what the calculation is
  cross-checked against), the [version policy](./docs/release-policy.md). The Python/CLI examples
  in both READMEs and both user guides are executed by the public test suite; update the
  code and complete output together.
- **Licenses.** Third-party components and attribution are in `NOTICE`; the rules for using
  external Bön material are there too (§10). Data from proprietary Bön applications is not used as
  a source of a rule.

## 5. Reporting a problem

Use [GitHub Issues](https://github.com/midnight000spark/boncal/issues) for bugs and suggestions.
Include a minimal runnable example, Python and boncal versions, the computational tradition,
and actual versus expected output. For calendar disagreements, include the published source
and explain its date convention. For security-sensitive reports, follow [SECURITY.md](SECURITY.md).
