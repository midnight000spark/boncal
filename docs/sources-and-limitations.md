# Sources, cross-checking and limits of applicability

> **Role.** An answer to two questions: "what exactly has the calculation been cross-checked
> against" and "where does it stop resting on external verification". The numbers here are
> aggregates of cross-check runs; the artifacts themselves and the oracle data are not shipped with
> the library (licenses of the external sources are in [NOTICE](../NOTICE)).

## 1. Three external lines

The calculation is cross-checked against independent engines, not only against its own tests:

| Line | License | What it is | Cross-check window |
|---|---|---|---|
| `caltib` | MIT | exact rational arithmetic, Phugpa and Tsurphu | 1200–2350 continuous, monthly |
| Henning's tables (`lscalendars/tibcalendar`) | BSD path | Henning and Ruh code, exact arithmetic | 1600–2350 continuous, monthly |
| `@hnw/date-tibetan` | MIT | an independent JS engine (`double`) | 2001, 2006, 2024–2028 |

Plus the primary source of the formulas — Janson's tables (`arXiv:1401.6285`) — as vectors, and a
three-way comparison of Boncal, `caltib` and Henning's implementation, with a search for cases
where both external engines disagree with Boncal. `@hnw/date-tibetan` is an additional check.
These are separate implementations with shared mathematical sources, not three independent
historical attestations of the Bön tradition.

**An oracle is not truth.** An external engine can **disprove** our behaviour, but it does not by
itself establish a Bön rule. This distinction (you may check, you may not adopt as a rule) is drawn
along the license boundary: the code and datasets of sources without an open license are not
transferred into the repository, and data from proprietary Bön applications, if read at all, are
read as a single oracle value with a citation and a date — not as a rule.

## 2. Cross-check volumes

Aggregates for the longest continuous band of each exact line:

- `caltib`, continuously 1200–2350, both traditions: **28,472 months, 840,802 cross-checked lunar
  days, 14 divergences (0.05%)**;
- Henning's tables, continuously 1600–2350: **18,580 months, 548,623 cross-checked lunar days,
  127 divergences (0.68%)**.

All divergences in both bands are **one class** (see §3): what diverges is the fate of the 30th
lunar date when the lunar-day boundary sits less than a minute from midnight; the month start and
the first 29 lunar dates of such months agree.

## 3. The boundary class — why divergences are expected

The lunar-day boundary can fall in the middle of a day, so that a single civil day belongs to two
Tibetan months at once. When the boundary sits within about a minute of midnight, exact engines
that differ by a **documented convention** make different decisions about skipping/duplication.
The difference is not random: it is the lunar-anomaly convention at the month seam (Janson,
**Remark 14**, eqs. (7.13)/(7.24)). Boncal uses the standard `a2 = 1/28` and evaluates the seam as
the 30th lunar day of the closing month; Henning's tables use `a2 = 1/28 + 1/105840` (which makes
the anomaly continuous at the seam); `caltib` keeps `a2 = 1/28` but evaluates the same instant as
the start of the next month. The resulting offset in `true_date` is at most `1/1512` of a day
(≈57 s, Janson's own bound), so a flip happens only when the new moon falls within that window of
civil midnight.

- **Double membership of the seam day.** `from_gregorian(d)` and the full month built around `d`
  may name different months. The behaviour is recorded as it is: `from_gregorian` names one month,
  and the month itself counts the seam day as its own. This is a contract, not a call error.
- **Nine months where both external engines agree against us.** These are the seam-convention
  difference above, **not a demonstrated arithmetic defect**: all nine diverge only in the fate of
  the 30th lunar date, each within ≈57 s of midnight, and switching Boncal to the alternative `a2`
  (diagnostically, without changing the library) reproduces the oracle sequences exactly. No month
  with three different answers was found. Traditional arbitration remains open: the convention can
  be settled only by a rule from tradition bearers, not by picking a side in sub-minute uncertainty,
  and the library does not change its core to match external engines.
- **Live cross-checking of divergences.** Every month where Henning's tables diverge from us was run
  through `caltib`: the overwhelming majority are "we and `caltib` against Henning".
- **Annual observances in doubled (intercalary) months.** When a Horda month is doubled
  (both a leap and a regular instance share the same month number), lunar-day annual
  observances match both instances because no open Bön source states a general suppression rule.
  Only the New Year record (`anchor="new_year"`) is restricted to the single year-opening day.
- **Civil dates without a label.** The same seam convention can leave a civil date without a
  Tibetan label in the selected model. `Calendar.from_gregorian()` then raises
  `ValueError: no Tibetan calendar day maps to ...`; it does not substitute a neighbour.
  The recorded Tsurphu cases are 1287-05-21, 1315-08-09, 1769-12-28 and 2252-06-08.
  These cases are exercised by the public tests. Handle `ValueError` in applications that
  convert arbitrary civil dates.

## 4. Where external support ends

Inside 1200–2350 both traditions have continuous monthly cross-checking. Outside that window,
within the supported input range, calculations remain deterministic but have no recorded
external support. Such an answer reads as "not cross-checked", not as "correct". This is
not a guarantee that every date has a label; the seam refusals above and input bounds still apply.

The API itself answers the same question: `Calendar.attested_range()` returns the list of Gregorian
years for which at least one external cross-check exists. The list is a fact about the **project's
cross-check artifacts**: in the project tree it is squeezed out of their passports, and in a built
package it comes from a compact manifest that travels with the wheel.

**What this list does not promise:**

- a year in the list means that at least one line was cross-checked against us for at least one
  month or day of that year — the method itself does not report completeness or density.
  Development evidence includes both continuous monthly bands and sparser sampled grids;
- the method does not distinguish density across years;
- outside 1927–2046 `caltib` has no calibration of its own — there it is a third voice, not an
  arbiter.

As a guide: the year 1650 is confirmed by two exact lines independently; the year 1300 — by `caltib`
only; for 1100 or 2400 there are no externally cross-checked months at all.

## 5. Limits of the computable part

`Calendar.year_calendar` computes years **3…9997**; beyond those edges comes a `ValueError` naming
the year and the range, not a standard-library message. The bounds are measured, not chosen: the
engine builds whole months around the request, and beyond the edges it would have to ask
`datetime.date` for a day outside the proleptic Gregorian calendar. This is the limit of the
*computable* part; where external support ends is a separate question (§4).

## 6. License boundary

Data from proprietary Bön applications (Shen Calendar, Gyalshen Bön Calendar) are not used as a
source of rules; dumping their datasets into the repository is forbidden. External engines whose
code is not vendored are wired in as an external process — neither their code, nor their binaries,
nor their datasets end up in the tree. Exactly one component is vendored: the `dorjeduck/tibcal`
core (MIT). It has five changes outside the canonical mathematical subset — memoization, immutable
result types (`frozen` + `tuple`), tradition-type validation, plain-`date` validation and
month-endpoint pruning in `tibetan_calendar_for_year` and `gregorian_to_tibetan`; the canonical subset (the body of
the calculation function, the tables and the constants) is byte-for-byte identical to the vendored
upstream. Attribution of the changes is in [NOTICE](../NOTICE). The full list of components,
versions, commits and licenses is there too.
