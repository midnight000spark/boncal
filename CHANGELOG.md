# CHANGELOG

> Format: one section per release; the levels and what counts as a breaking change are in the
> [version policy](./docs/release-policy.md). Measurement numbers live next to the measurements,
> not in this file.
>
> The `0.x` sections record internal builds that predate the public repository; none of them is a
> published release.

## 1.1.1 — 2026-12-11

Patch release tightening type validation on `Calendar`, fixing legacy `cp1252` CLI stdout
encoding on Windows Python 3.10–3.14, and applying month-endpoint pruning to
`gregorian_to_tibetan()`. The export surface (`boncal.__all__`), calendar answers, canonical
mathematical core (`_true_jdn`), and Shen opt-in policy are unchanged.

- **Version.** `1.1.0` → `1.1.1`.
- **Consistent `Calendar` input validation.** `Calendar.year_calendar()` and `Calendar.month()`
  now reject `bool`/`float`/non-`int` coordinates and non-`bool` `leap` with `TypeError`, matching
  `Calendar.find_gregorian()`.
- **Windows CLI encoding fix.** `boncal` now reconfigures default `sys.stdout`/`sys.stderr` streams
  to UTF-8 when their encoding cannot represent Russian CLI text (fixing `UnicodeEncodeError` under
  `cp1252` / `python -I` on Windows Python 3.10–3.14).
- **Module-level conversion speedup.** `gregorian_to_tibetan()` skips non-overlapping months by
  their `[jdn(0)+1..jdn(30)]` endpoints before building full months, producing identical results.

## 1.1.0 — 2026-12-08

Minor release adding direct reverse Tibetan-date lookup, Bön date-range queries, and multi-mode
CLI queries (`--losar`, `--month`, `--year`, `--observances-only`). Fully backward compatible with
`1.0.x`: the top-level export surface (`boncal.__all__`), Phugpa/Tsurphu date conversions,
canonical mathematical core (`_true_jdn`), and explicit Shen opt-in policy are unchanged.

- **Version.** `1.0.1` → `1.1.0`.
- **Reverse lookup (`Calendar.find_gregorian`).** `Calendar.find_gregorian(year, month, day, *,
  leap_month=False)` returns a `tuple[date, ...]` of 0 (skipped), 1 (ordinary), or 2 (duplicated,
  chronological order) Gregorian dates without constructing a dummy `TibetanDate`; validates plain
  `int`/`bool` types (`TypeError`), supported ranges, and missing leap months (`ValueError`).
- **Bön range queries (`BonCalendar.days`).** `BonCalendar.days(start, end, *,
  observances_only=False)` returns a `tuple[BonDay, ...]` across the inclusive range `[start, end]`,
  optionally filtering to days carrying `is_losar`, monthly observances, or annual-cycle entries,
  while remaining strictly fail-closed on unmapped seam dates (`ValueError`).
- **Practical CLI modes.** Added mutually exclusive `--losar YYYY`, `--month YYYY-MM`, and
  `--year YYYY` modes plus `--observances-only` (valid with `--month` and `--year`), supporting
  `--tradition`, `--shen`, and `--json` while preserving the single-date `boncal YYYY-MM-DD`
  interface and explicit Shen opt-in gate.
- **Validation & docs polish.** `BonConfig` now raises `TypeError` on non-mapping
  `month_animal_first`, `bon.year_name()` enforces plain `int`, docstrings document
  `year_start_horda_month == 1`, and EN/RU `api.md` match the `BonCalendar` constructor contract.

## 1.0.1 — 2026-12-08

Patch release addressing boundary-year bugs, strict input contracts, CLI error handling,
performance and packaging hygiene. The public export surface (`boncal.__all__`), Phugpa/Tsurphu
date conversions and canonical mathematical core (`_true_jdn`) are unchanged; invalid-input
validation is tightened and anachronistic/typo entries in Bön observance data are corrected.

- **Version.** `1.0.0` → `1.0.1`.
- **Boundary years `3..9997`.** `Calendar.from_gregorian`, `to_gregorian`, `month`,
  `zhang_zhung_losar` and `BonCalendar.day` clip candidate lookups to `3..9997` and no longer
  crash on boundary years `3` and `9997`.
- **Strict input contracts.** Passing a `datetime` instead of a plain `date` now raises
  `TypeError` consistently in `gregorian_to_tibetan`, `Calendar.from_gregorian`, `bon_year`
  and `BonCalendar.day`. Non-`int` (`bool`/`float`) inputs in `BonConfig` and Bön module
  functions raise `TypeError`; out-of-range values and conflicting `(calendar, tradition)`
  arguments raise `ValueError`. For `BonConfig(year_start_horda_month=1)`, year numbering now
  aligns with the Tibetan year label without a `+1` shift.
- **CLI hardening.** Syntax errors (strict `YYYY-MM-DD` across Python 3.10–3.15) and calendar or
  range refusals (`ValueError`) are written to `stderr` with non-zero exit codes, no raw
  traceback and clean `stdout` for `--json`.
- **Attestation fallback.** An empty comparison-artifacts directory now falls back to the packaged
  manifest (or raises `FileNotFoundError`) instead of returning `[]`.
- **Performance.** `BonCalendar.day` no longer triggers a three-year Losar build outside the
  year-opening month and caches `losar()` per `(tradition, year_start_horda_month, bon_year)` without scanning private
  caches. `tibetan_calendar_for_year` prunes non-overlapping months by their endpoints before
  building full months, producing identical output.
- **Bön data & documentation.** Clarified in `bon.py` module documentation that the Bön layer
  is implemented as a preset over the Phugpa core while universal tradition-wide equivalence
  remains a secondary-source claim; set `effective_from_year=2018` for the 33rd Menri Trizin
  parinirvana anniversary (passing 2017-09-14 = Horda 7/24), fixed minor Russian typos in
  observance labels, and documented doubled-month behavior for annual observances.
- **Build & CI.** Relaxed `[build-system]` requirement to `setuptools>=77.0.0`, updated GitHub
  Actions to Node 24 `@v7` releases, and added standalone `tests/test_bon.py` and
  `tests/test_cli.py` to the public repository.

## 1.0.0 — 2026-11-29

First public release, distributed as tagged source, a wheel and an sdist through GitHub,
not through PyPI. The stable version was prepared internally in November; this date records
the public release. Both milestones named in the [version policy](./docs/release-policy.md) are complete — the
applicability boundary is declared in the API, and the Shen numbering question is closed by
rejecting the hypothesis as a guaranteed rule. The public surface and the answers did not change
for a single date.

- **Version.** `0.4.0` → `1.0.0`.
- **Shen rule.** Remains a scientifically unconfirmed hypothesis and is available **only** through
  an explicit `accept_unconfirmed=True`, with the status `HYPOTHESIS`; without the opt-in it is
  `UnconfirmedRuleError`. This is a permanent contract policy, not a temporary workaround: enabling
  the hypothesis by default takes a new decision with a compatibility analysis and a corresponding
  version change.
- **Compatibility.** No breaking changes: names, types, signatures and answers are the same as in
  `0.4.0`.
- **Distribution.** Standalone English and Russian documentation, public API tests, and CI
  that builds and installs both distribution formats. Internal development history,
  research reports and external-oracle datasets are not distributed.
- **Known limitations.** Rare month-boundary disagreements and civil dates without a label
  are documented in [sources and limitations](./docs/sources-and-limitations.md).

## 0.4.0 — 2026-11-06 (release candidate)

No new public names; the state and distribution contracts changed. **No publication has taken
place** — the number denotes a prepared release, not a published package. MINOR level: contract
change. The core and Bön preset arithmetic did not change for a single date.

- **State contracts.** `TibetanDate`/`TibetanMonth`/`TibetanYear` are immutable, containers
  included: the month and the year return tuples of days/months, so a saved reference to a returned
  object cannot corrupt the calendar index. `Calendar.tradition` is a property with value
  validation and cache reset: an answer does not mix Phugpa and Tsurphu. The year becomes visible
  in the built index only after all days have been merged. A missing civil-day label remains a
  `ValueError` rather than a substitution of a neighbouring date; on a day carried by two months (a
  junction day), the first attribution answers.
- **Wheel.** `Calendar.attested_range()` answers with a compact attestation manifest that travels
  with the package — an installed wheel carries no cross-check artifacts and still names the list
  of cross-checked years.
- **Public tree export.** The contents of the public repository are declared as a list and checked
  mechanically: nothing extra, nothing lost, no internal history and no names of closed corpora.
  The public documents are self-contained — they link only to what exists in the public tree.
- **Version.** `0.3.0` → `0.4.0`, still in one place (`boncal.__version__`).

## 0.3.0 — 2026-10-06

Closes the last open readiness criterion: the applicability boundary is visible from the API, not
from the README. **No publication has taken place.** MINOR level: new public surface. Arithmetic
did not change for a single date.

- **Added:** `Calendar.attested_range()` — Gregorian years for which external cross-checking
  exists. A year in the list means "at least something was cross-checked for that year", not "the
  year is covered in full": the method does not distinguish density by year. The list does not
  depend on the tradition.
- **Added:** `boncal/attestation.py` and `boncal/attested_manifest.json` — one copy of the coverage
  read: the public answer and the printed report cannot diverge. The manifest is a derivative of
  the artifacts' provenance and is updated by a generator, not by hand.

## 0.2.0 — 2026-09-23

From a single disagreement case to a command that can reproduce the cross-check. The public
contract did not change for a single answer.

- **Added:** the [user guide](./docs/user-guide.md) — a guide for whoever computes dates: three
  scenarios, a "what the library does not promise" section, a table of cross-check labels. Every
  example in it is executed by a test: pasted output that nobody has checked is a second source of
  truth that silently ages.
- **Added:** external control stopped being a set of windows: the month-by-month cross-check with
  `caltib` covers 1200–2350 continuously, and over those years the borderline-tithi class accounts
  for every disagreement between the two exact arithmetics.
- **Added:** two safeguards stopped being promises — the independence of the answer from the time
  zone is compared in subprocesses, and going outside the year range answers in its own words
  instead of the standard library's text.
- **The core behaviour did not change for a single date.**

## 0.1.0 — 2026-09-21

The first release with a face of its own: the package installs, ships types and answers the
question about a day from the command line.

- **Added:** `py.typed` (PEP 561); public export of `BonCalendar`, `BonConfig`, `BonDay`,
  `BON_DEFAULT`, `RuleStatus`, `UnconfirmedRuleError`; `python -m boncal YYYY-MM-DD` and the console
  script `boncal` with the `--tradition`, `--shen`, `--json` flags.
- **Added:** this file and the [version policy](./docs/release-policy.md); a test of the public
  surface contract.
- **Changed:** the version lives in one place — `boncal.__version__`; `pyproject` reads it as
  `dynamic`, so that the copy does not silently go stale.
- **Verified by building:** the wheel is installed into a clean environment; a consumer's mypy
  fails without `py.typed` and passes with it; the installed package pulls no unconditional runtime
  dependencies (`Requires-Dist` contains only the `dev` extra).

## 0.0.1 — 2026-09-17…20 (recorded retroactively on 21.09)

A state that was not marked by a number (there was no policy then):

- the vendored Phugpa/Tsurphu core on exact arithmetic (MIT; attribution in `NOTICE`);
- the `Calendar` facade with year indexing; `from_gregorian`/`month`;
- the Bön layer `boncal.bon`: the starting month of the year, month names, special days in two sets
  (Nine Ways / Shen), the annual cycle of practices, eras and anniversaries, year names — published
  ones only; the Shen rule as an opt-in hypothesis;
- external control: Janson's tables as primary-source vectors, `@hnw/date-tibetan` (MIT), `caltib`
  (MIT), `lscalendars/tibcalendar` (BSD path), three-way coupling with automatic search for cases
  where "we are in the minority".
