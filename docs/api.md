# boncal public API

> **Role.** A reference for the public surface: names, types, methods, exceptions and their
> contracts. Workflows are in the [user guide](user-guide.md); the calendar model is in the
> [calendar model](calendar-model.md).
>
> The surface is frozen: `boncal.__all__` is a contract, not a consequence of the
> implementation. Adding a name to `__all__` is a deliberate edit, not a side effect.

## 1. Package top level

```python
import boncal
boncal.__version__            # '1.1.0'
boncal.__all__                # the list below
```

`__all__` (16 names): `Calendar`, `BonCalendar`, `BonConfig`, `BonDay`, `BON_DEFAULT`,
`RuleStatus`, `UnconfirmedRuleError`, `bon`, `TibetanDate`, `TibetanMonth`, `TibetanTradition`,
`TibetanYear`, `gregorian_to_tibetan`, `tibetan_calendar_for_year`, `tibetan_to_gregorian`,
`__version__`.

Command line: `python -m boncal YYYY-MM-DD` (or `--losar YYYY`, `--month YYYY-MM`,
`--year YYYY`) and the console script `boncal` (flags `--observances-only`,
`--tradition {phugpa,tsurphu}`, `--shen`, `--json`, `--version`).

## 2. Core

### `TibetanTradition`

An enumeration of computational traditions: `PHUGPA` and `TSURPHU`. A value of any other type is a
`TypeError` refusal at the boundary, not a silent conversion to Tsurphu.

### `TibetanDate`

An immutable (`frozen=True`) named answer about a day:

| field | type | meaning |
|---|---|---|
| `year` | `int` | year in the Horda count |
| `month` | `int` | month number (1–12) |
| `is_leap_month` | `bool` | the month is a leap month |
| `day` | `int` | lunar day (1–30) |
| `is_leap_day` | `bool` | the first member of a duplicated pair |
| `is_skipped` | `bool` | a skipped lunar date (there is no Gregorian date) |
| `gregorian` | `date \| None` | civil date; `None` only for a skipped day |
| `julian_day` | `int` | the JDN on which the arithmetic rests |

Assigning to any field raises `FrozenInstanceError`.

### `TibetanMonth`

| field | type | meaning |
|---|---|---|
| `number` | `int` | month number |
| `is_leap_month` | `bool` | the month is a leap month |
| `days` | `tuple[TibetanDate, ...]` | the days of the month in order, including skipped ones |

### `TibetanYear`

| field | type | meaning |
|---|---|---|
| `western_year` | `int` | the Gregorian year the calendar was built for |
| `tradition` | `TibetanTradition` | computational tradition |
| `months` | `tuple[TibetanMonth, ...]` | the months of the year (a variable number: every month with at least one civil date in the year; 2026 — 13, 2024 — 14) |

The containers are **tuples**: a saved reference to a returned month or year cannot corrupt the
calendar's index. This is part of the contract, and it is tested.

### `Calendar`

```python
Calendar(tradition: TibetanTradition = TibetanTradition.PHUGPA)
```

| member | contract |
|---|---|
| `from_gregorian(g: date) -> TibetanDate` | date → day; never skipped |
| `to_gregorian(t: TibetanDate) -> date` | day → date; `ValueError` if the label does not exist or the day is skipped |
| `find_gregorian(year: int, month: int, day: int, *, leap_month: bool = False) -> tuple[date, ...]` | label → 0 (skipped), 1 (normal) or 2 (duplicated) civil dates; `ValueError` on missing leap month or out-of-range coordinates; `TypeError` on non-`int`/`bool` |
| `month(year: int, month: int, leap: bool = False) -> TibetanMonth` | a month with its skips and duplications |
| `year_calendar(western_year: int) -> TibetanYear` | every month around the year (a **variable** number: 13 for 2026, 14 for 2024); years `3…9997`, otherwise `ValueError` |
| `attested_range() -> list[int]` | years with an external cross-check (§5) |
| `tradition` | property: readable and writable; writing resets the cache, the value is validated |
| `built_years` | years already built by this instance (the instance cache) |

**Concurrency.** A shared `Calendar` instance is not generally thread-safe; the contract is
sequential use, separate instances, or external synchronization.

### Low-level core functions

```python
gregorian_to_tibetan(g: date, tradition=TibetanTradition.PHUGPA) -> TibetanDate
tibetan_to_gregorian(t: TibetanDate, tradition=TibetanTradition.PHUGPA) -> date
tibetan_calendar_for_year(western_year: int, tradition=TibetanTradition.PHUGPA) -> TibetanYear
```

They use the same arithmetic as the façade; the façade adds indexing, caching, input bounds
and explicit refusals. It is not a second arithmetic implementation, but edge-case policies
need not be identical. Use `Calendar` for the documented high-level contract.

## 3. Bön layer

```python
BonCalendar(
    config: BonConfig | None = None,
    tradition: TibetanTradition | None = None,
    calendar: Calendar | None = None,
)
```

`None` selects `BON_DEFAULT` for `config` and `TibetanTradition.PHUGPA` for `tradition` when
`calendar` is omitted. If `calendar` is supplied, its tradition is used; passing both `calendar`
and a conflicting explicit `tradition` raises `ValueError`, and any non-`TibetanTradition` value
raises `TypeError`.

| member | contract |
|---|---|
| `day(g: date) -> BonDay` | the Bön day on top of the core's answers |
| `days(start: date, end: date, *, observances_only: bool = False) -> tuple[BonDay, ...]` | inclusive range `[start, end]`, optionally filtered to observance days (`is_losar`, `monthly`, `annual`); fail-closed on unmapped dates and `start > end` (`ValueError`) or `datetime` (`TypeError`) |
| `losar(bon_year_number: int) -> date` | the first calendar day of the Bön year |
| `published_losar_dates() -> Mapping[int, date]` | the published New Year dates |
| `shen_month(horda_month: int, *, accept_unconfirmed: bool = False) -> int` | Shen numbering; without opt-in — `UnconfirmedRuleError` |

The opted-in Shen result is an ordinary `int`, not a record carrying a status. The
hypothesis label is available separately as `bon.SHEN_NUMBERING_STATUS`; callers must
preserve that distinction when presenting the result.

`BonDay` is an immutable answer: `gregorian`, `horda` (`TibetanDate`), `bon_year`, `is_losar`,
`month_names`, `month_naming` (`RuleStatus`), `monthly` and `annual` (tuples of observance entries).

The `boncal.bon` module is the preset's data and functions without the façade: `zhang_zhung_losar`,
`bon_year`, `year_name`, `month_name`, `observances`, `annual_cycle`, `anniversary`,
`anchor_position`, `month_naming_status`, `shen_month`. Every observance entry carries `source` and
`status`.

### `RuleStatus`

`CONFIRMED` / `HYPOTHESIS` / `DISPUTED` — whether the rule is source-attested.

### `UnconfirmedRuleError`

A subclass of `RuntimeError`. Raised when a rule that is not attested by an open source is
requested without an explicit `accept_unconfirmed=True`.

### `BonConfig` and `BON_DEFAULT`

The preset configuration: the starting month of the year, the "animal → month" correspondence, the
Shen numbering offset, the published and derived New Year dates, and the source. `BON_DEFAULT` is
the default configuration; a custom `BonConfig` is passed to `BonCalendar` and the `bon` functions.

**Immutability boundary.** `BonConfig` is a frozen dataclass, and its mapping fields are read-only
views (`MappingProxyType`) over the module-level source dicts in `boncal.bon`
(`MONTH_ANIMAL_FIRST`, `PUBLISHED_ZZ_LOSAR_DATES`, `DERIVED_ZZ_LOSAR_DATES`). The views reject
writes through themselves but **reflect later mutations of those source dicts**: mutating
`boncal.bon.MONTH_ANIMAL_FIRST` at runtime changes what an existing default config reads. This is a
deliberate single-source design, not snapshot immutability. Treat the `boncal.bon` source dicts as
internal configuration and do not mutate them; true snapshot immutability would require copying the
mappings and is a compatibility decision for the maintainers (the semantics are unchanged).

## 4. What replaces an empty answer

Where "nothing" would read as a false statement, the API refuses instead of answering empty:

| situation | answer |
|---|---|
| no Tibetan label for a civil date / skipped lunar day passed to `to_gregorian()` (`find_gregorian()` returns `()`) | `ValueError` |
| year outside `3…9997` | `ValueError` naming the range |
| unconfirmed rule without opt-in | `UnconfirmedRuleError` |
| wrong tradition type | `TypeError` |
| neither cross-check artifacts nor a manifest | `FileNotFoundError` |

## 5. `attested_range()`: where the answer comes from

- in the project tree the list is squeezed out of the passports of the cross-check artifacts — it
  changes together with them rather than being written into the code;
- a built package contains no artifacts, so the answer comes from a compact manifest that travels
  with the wheel;
- if neither is present — `FileNotFoundError`, not an empty list.

A year in the list means "at least something was cross-checked for that year", not "the year is
covered in full". More in [sources and limitations](sources-and-limitations.md).
