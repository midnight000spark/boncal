# boncal

[![CI](https://github.com/midnight000spark/boncal/actions/workflows/ci.yml/badge.svg)](https://github.com/midnight000spark/boncal/actions/workflows/ci.yml)
[![Python 3.10–3.15](https://img.shields.io/badge/python-3.10%E2%80%933.15-blue)](https://github.com/midnight000spark/boncal/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

[English](README.md) · [Русский](README.ru.md)

**Exact rational calendar calculations for the Phugpa and Tsurphu traditions, with a source-aware Bön calendar layer.**

`boncal` is a Python library for converting between Gregorian civil dates and traditional
Tibetan lunisolar dates. It handles leap months, skipped lunar dates and duplicated lunar
dates, and it exposes a separate Bön layer for published observances and calendar
conventions. The computational core uses exact rational arithmetic, not a modern
astronomical ephemeris.

A mathematically precise calculation is **not** a claim that every traditional rule is
historically settled. What the library computes, what it merely reports, and what it
deliberately refuses to guess are separated throughout the documentation.

- Python 3.10+ (further versions are supported only after this repository's CI verifies them)
- No mandatory runtime dependencies (standard library only)
- Typed public API (`py.typed`)
- MIT license; includes attributed code derived from
  [dorjeduck/tibcal](https://github.com/dorjeduck/tibcal) — see `NOTICE`

> **Version 1.1.0.** Distributed through this repository and
> [GitHub Releases](https://github.com/midnight000spark/boncal/releases), **not PyPI**.
> Stability refers to the documented API, not to historical certification of every Bön rule.
> See the [release policy](./docs/release-policy.md).

## Installation

Install the tagged source into a virtual environment (requires Git):

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install "boncal @ git+https://github.com/midnight000spark/boncal.git@v1.1.0"
python -m boncal --version                  # boncal 1.1.0
```

On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell instead.
Alternatively, download the wheel from the release and run
`python -m pip install /path/to/boncal-1.1.0-py3-none-any.whl`.
For an editable checkout and development tools, see [Contributing](CONTRIBUTING.md).

## Quick start

### Command line

```bash
python -m boncal 2026-02-18
python -m boncal --tradition tsurphu --json 2026-02-18
python -m boncal --losar 2027
python -m boncal --month 2026-01 --observances-only
```

Always pass an explicit civil date, month, or year (never implicit "today"). Human-readable output and observance descriptions are
currently in Russian; `--json` uses English field names but retains the original text values.

### Gregorian date → Tibetan lunar date

```python
from datetime import date
from boncal import Calendar, TibetanTradition

calendar = Calendar(TibetanTradition.PHUGPA)
day = calendar.from_gregorian(date(2026, 2, 18))
print(day.year, day.month, day.day)
print(calendar.to_gregorian(day))

# The second computational tradition is available explicitly:
tsurphu = Calendar(TibetanTradition.TSURPHU)
```

```console
2026 1 1
2026-02-18
```

### Gregorian date → Bön calendar information

```python
from datetime import date
from boncal import BonCalendar

bon = BonCalendar()
day = bon.day(date(2026, 1, 19))
print(day.is_losar)  # the first calendar day of Horda 12
```

```console
True
```

### An unconfirmed rule requires explicit opt-in

The suggested Shen month-numbering offset is **not** a source-attested rule. It is disabled
by default and answered only under an explicit opt-in:

```python
from boncal import bon, UnconfirmedRuleError

try:
    bon.shen_month(8)
except UnconfirmedRuleError:
    print("Shen numbering requires an explicit opt-in")

proposed_number = bon.shen_month(8, accept_unconfirmed=True)
print(proposed_number)  # a hypothesis, not a source-confirmed result
```

```console
Shen numbering requires an explicit opt-in
9
```

## What the library does — and what it does not establish

| Area | Contract and limitation |
| --- | --- |
| Calendar arithmetic | Exact rational implementation of the documented Phugpa/Tsurphu computation. Not a contemporary astronomical ephemeris. |
| Gregorian ↔ Tibetan | One Tibetan label can map to zero, one or two civil dates. Skipped and duplicated lunar days are explicit. A civil date with no label raises `ValueError`; see the user guide. |
| Year view | `Calendar.year_calendar` includes every Tibetan month overlapping the requested Gregorian year. The number of months is **not fixed**: 2026 yields 13, 2024 yields 14. |
| Source coverage | `Calendar.attested_range()` reports Gregorian years with *some* recorded external cross-checking. A listed year is not a certification of every day in it. |
| Bön observances | Entries carry a published source and an evidence label; different published traditions are not silently merged. |
| Shen numbering | A hypothesis, available only with `accept_unconfirmed=True`; the source question remains open. |
| Concurrency | A shared `Calendar` instance is not generally thread-safe. Use sequential access, separate instances, or external synchronization. |

## Documentation

- [User guide](./docs/user-guide.md) — installation, date and year examples, handling irregularities
- [API reference](./docs/api.md) — types, functions, exceptions and stable contracts
- [Calendar model](./docs/calendar-model.md) — the computational core versus Bön conventions
- [Sources and limitations](./docs/sources-and-limitations.md) — cross-checks, disagreements and evidence boundaries
- [Release policy](./docs/release-policy.md) · [Changelog](CHANGELOG.md)
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

## Testing and reproducibility

The public repository ships standalone tests and CI on Ubuntu, Windows and macOS.
It lints, type-checks, runs API and documentation examples, builds the distribution,
and installs both the wheel and the sdist in clean environments. The full oracle-validation datasets and the project's private verification
harness are **not** included: passing this public CI does not independently reproduce the
project's historical external-oracle comparison. See the sources and limitations page for
what the published evidence does and does not cover.

```bash
python -m pytest -q
```

Install the development tools first as described in [Contributing](CONTRIBUTING.md).
That guide also describes the portable archive check and one-command release preparation.
The external engines share mathematical sources: agreement between implementations is not
independent historical confirmation of the Bön tradition.

## License and attribution

MIT. Derived code and this project's changes to it are documented in `NOTICE`, which
preserves the upstream author's copyright and the source licenses. External oracle engines
and proprietary Bön datasets are not part of this distribution.
