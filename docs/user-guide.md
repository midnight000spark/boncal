# boncal user guide

> **Who this is for.** For someone who wants to compute a date, not to study the project's
> methodology.
> **What this guide is not.** [README](../README.md) — about status and guarantees;
> [sources and limitations](sources-and-limitations.md) — what the calculation was cross-checked
> against and where external support ends; [API](api.md) — the names and types of the public
> surface. What is here: working practices and the applicability boundary.
>
> **The `console` blocks below are the real output** of this build (python 3.12): `<console>` means
> "this is how it came out", not "this is how it should be". When the package is rebuilt, the blocks
> must be re-run and re-pasted: output from a previous build is a second source of truth that goes
> stale silently.

## 1. Installation and "is this the right build"

```bash
python3 -m venv .venv
.venv/bin/python -m pip install "boncal @ git+https://github.com/midnight000spark/boncal.git@v1.1.0"
.venv/bin/python -m boncal --version          # boncal 1.1.0
```

The tagged source and wheel are distributed through GitHub, not PyPI. See the
[README](../README.md) for platform-specific activation and wheel installation, or
[Contributing](../CONTRIBUTING.md) for a development checkout.

The library computes from a `date`, not from "today": the time of day takes no part in the
calculation, and the time zone cannot shift the answer. This is tested, not declared — the answer is
compared across several time zones, including a zone west of Greenwich, where a shift of the civil
day would be visible.

## 2. The "day → answer" scenario

The most common question: "what day is this". The CLI answers with human-readable text; `--json`
gives the same fields to a machine.

```console
$ python -m boncal 2026-02-18
2026-02-18 · phugpa
  Хор-позиция: год 2026, месяц 1, день 1
  Бонский год: 2026
  Месяц: mchu / Māgha / rabbit [подтверждённость: hypothesis]
  Отметка 1-го дня: очищение жадности и привязанности; щедрость [confirmed] https://ravencypresswood.com/2019-03-09/yungdrung-bon-auspicious-days-for-spiritual-practice/
  Годовой цикл: Хорда-лосар [confirmed] https://yungdrungbon.co.uk/shen-calendar-key/
  Нумерация Shen: не выводится - правило нумерации не подтверждено источником; флаг --shen
```

`--json` gives the same fields to a machine (here — the second computational line,
`--tradition tsurphu`):

```console
$ python -m boncal --tradition tsurphu --json 2026-02-18
{"annual": [{"source": "https://yungdrungbon.co.uk/shen-calendar-key/", "status": "confirmed", "title": "Хорда-лосар"}], "bon_year": 2026, "gregorian": "2026-02-18", "horda": {"day": 1, "duplicated": false, "leap_month": false, "month": 1, "year": 2026}, "is_losar": false, "month_names": ["mchu", "Māgha", "rabbit"], "month_naming": "hypothesis", "monthly": [{"lunar_day": 1, "practice": "очищение жадности и привязанности; щедрость", "source": "https://ravencypresswood.com/2019-03-09/yungdrung-bon-auspicious-days-for-spiritual-practice/", "status": "confirmed"}], "shen": null, "tradition": "tsurphu"}
```

The CLI computes a historical date the same way as a modern one; the difference is that the external
check behind it is continuous rather than spot-checked:

```console
$ python -m boncal 1700-08-15 --tradition tsurphu
1700-08-15 · tsurphu
  Хор-позиция: год 1700, месяц 7, день 1
  Бонский год: 1700
  Месяц: gro bzhin / Śrāvaṇa / bird [подтверждённость: hypothesis]
  Отметка 1-го дня: очищение жадности и привязанности; щедрость [confirmed] https://ravencypresswood.com/2019-03-09/yungdrung-bon-auspicious-days-for-spiritual-practice/
  Нумерация Shen: не выводится - правило нумерации не подтверждено источником; флаг --shen
```

What is here:

- **Horda position** — the Tibetan (Horda/Phugpa) label of the day: year, month, lunar date. The
  `duplicated day` and `leap month` flags appear when the day or the month is intercalary.
- **Bön year** — the year in the Bön count, where the year begins in the 12th Horda month; it
  differs from the Horda year exactly at that boundary, not across the whole window.
- **`is_losar`** (`--json`) — the first calendar day of the Bön year, the Zhangzhung Losar.
- **The day's observance and the annual cycle** — what published Bön practice says about the day;
  every entry carries a confirmation status and a source.
- **Shen numbering** is not output by default: it is a hypothesis and an open question of the
  project (§5). `--shen` enables it explicitly.

The same answers from Python, without formatting:

```python
from datetime import date
from boncal import Calendar

cal = Calendar()                      # Phugpa; pass TibetanTradition.TSURPHU as the first argument
print(cal.from_gregorian(date(2026, 2, 18)))
print(cal.to_gregorian(cal.from_gregorian(date(2026, 2, 18))))
```
```console
TibetanDate(year=2026, month=1, is_leap_month=False, day=1, is_leap_day=False, is_skipped=False, gregorian=datetime.date(2026, 2, 18), julian_day=2461090)
2026-02-18
```

`TibetanDate` is a named result: `is_skipped` on a skipped lunar date, `is_leap_day` on a duplicated
one, `julian_day` on the very JDN the arithmetic rests on.

**What the API does with an ambiguous label (the declared policy).** One Tibetan label
`(year, month, day, leap_month)` may correspond to **0**, **1** or **2** civil dates: 0 — the day is
skipped (there is no civil date), 1 — an ordinary day, 2 — a duplicated pair. The pair is
distinguished by `is_leap_day`: the first member of the pair (intercalary) comes with `True`, the
second with `False`. `from_gregorian` returns exactly the day the date belongs to; `to_gregorian`
reads `is_leap_day` and refuses with `ValueError` if no such label exists in the calendar or the day
is skipped — the API does not make a silent "guess":

```python
from datetime import date
from boncal import Calendar

cal = Calendar()
first = cal.from_gregorian(date(2023, 1, 10))    # the first member of the duplicated pair
second = cal.from_gregorian(date(2023, 1, 11))   # the second; the label is the same
print(first.day, first.is_leap_day, first.gregorian)
print(second.day, second.is_leap_day, second.gregorian)
print(cal.to_gregorian(first), cal.to_gregorian(second))
```
```console
19 True 2023-01-10
19 False 2023-01-11
2023-01-10 2023-01-11
```

To look up the civil date(s) directly from a Tibetan label without building a `TibetanDate`,
use `find_gregorian(year, month, day, *, leap_month=False)` — it returns a tuple of `0`, `1`,
or `2` dates:

```python
from boncal import Calendar

cal = Calendar()
print("normal:", cal.find_gregorian(2026, 1, 1))
print("skipped:", cal.find_gregorian(2026, 1, 7))
print("duplicated:", cal.find_gregorian(2022, 11, 19))
print("leap month 2024-6-1:", cal.find_gregorian(2024, 6, 1, leap_month=True))
```
```console
normal: (datetime.date(2026, 2, 18),)
skipped: ()
duplicated: (datetime.date(2023, 1, 10), datetime.date(2023, 1, 11))
leap month 2024-6-1: (datetime.date(2024, 7, 6),)
```

## 3. The "year → table" scenario

`year_calendar` builds the calendar of a whole Gregorian year — **together with a month that began
in the previous December and ended in this January**. The number of months is **variable**: 2026
yields 13, while 2024 yields 14 (a leap month). The numbers then run 11, 12, 1, 2, …:

```python
from boncal import Calendar

cal = Calendar()
year = cal.year_calendar(2026)
for month in year.months:
    days = [d for d in month.days if not d.is_skipped]
    leap = " вставной" if month.is_leap_month else ""
    print(f"месяц {month.number:2d}{leap:9s} {days[0].gregorian} .. {days[-1].gregorian}"
          f"  лунных дат: {len(set(d.day for d in days))}"
          f"  удвоено: {sum(1 for d in days if d.is_leap_day)}")
```
```console
месяц 11          2025-12-20 .. 2026-01-18  лунных дат: 29  удвоено: 1
месяц 12          2026-01-19 .. 2026-02-17  лунных дат: 29  удвоено: 1
месяц  1          2026-02-18 .. 2026-03-18  лунных дат: 29  удвоено: 0
месяц  2          2026-03-19 .. 2026-04-17  лунных дат: 29  удвоено: 1
месяц  3          2026-04-18 .. 2026-05-16  лунных дат: 28  удвоено: 1
месяц  4          2026-05-17 .. 2026-06-15  лунных дат: 30  удвоено: 0
месяц  5          2026-06-16 .. 2026-07-14  лунных дат: 28  удвоено: 1
месяц  6          2026-07-15 .. 2026-08-12  лунных дат: 29  удвоено: 0
месяц  7          2026-08-13 .. 2026-09-11  лунных дат: 29  удвоено: 1
месяц  8          2026-09-12 .. 2026-10-10  лунных дат: 29  удвоено: 0
месяц  9          2026-10-11 .. 2026-11-09  лунных дат: 29  удвоено: 1
месяц 10          2026-11-10 .. 2026-12-08  лунных дат: 29  удвоено: 0
месяц 11          2026-12-09 .. 2027-01-07  лунных дат: 29  удвоено: 1
```

**Speed over long ranges.** The calculation is pure Python with exact rational arithmetic, and over
long ranges it is slow by construction: `year_calendar` computes a whole year and recomputes the
months around it. Inside the engine there is a memoization layer, enabled by default; it needs no
tuning, and **the answers do not depend on it**: the monthly roll-up with the cache and without it
matched byte for byte. If you are computing hundreds of consecutive years, keep one `Calendar`
object and reuse it — it caches the years it has built itself (this is a separate, per-instance
cache, not a global one).

All the "non-standardness" of the lunar month is in duplicated days and skips. To see them one by
one, take the month as a whole (`cal.month(year, number, leap=False)`): a skipped lunar date stands
in the sequence in its own place and without a Gregorian date; a duplicated one is marked by
`is_leap_day`:

```python
from boncal import Calendar

cal = Calendar()
month = cal.month(2026, 1)
for day in month.days:
    mark = " ПРОПУЩЕНА" if day.is_skipped else (" + удвоен" if day.is_leap_day else "")
    print(f"{day.gregorian}  {day.day:>2}{mark}")
```
```console
2026-02-18   1
2026-02-19   2
2026-02-20   3
2026-02-21   4
2026-02-22   5
2026-02-23   6
None   7 ПРОПУЩЕНА
2026-02-24   8
2026-02-25   9
2026-02-26  10
2026-02-27  11
2026-02-28  12
2026-03-01  13
2026-03-02  14
2026-03-03  15
2026-03-04  16
2026-03-05  17
2026-03-06  18
2026-03-07  19
2026-03-08  20
2026-03-09  21
2026-03-10  22
2026-03-11  23
2026-03-12  24
2026-03-13  25
2026-03-14  26
2026-03-15  27
2026-03-16  28
2026-03-17  29
2026-03-18  30
```

## 4. The "Bön practice" scenario

`BonCalendar` builds on the same answers and adds what the tradition says about the day. Every entry
carries a status (`CONFIRMED` / `DISPUTED` / `HYPOTHESIS`) and a source:

```python
from datetime import date
from boncal import BonCalendar

bon = BonCalendar()
day = bon.day(date(2026, 2, 18))
print("бонский год:", day.bon_year, "| лосар:", day.is_losar)
for annual in day.annual:
    print(f"  годовой цикл: {annual.title} [{annual.status.name}]")
for monthly in day.monthly:
    print(f"  {monthly.lunar_day}-й день: {monthly.practice} [{monthly.status.name}]")
```
```console
бонский год: 2026 | лосар: False
  годовой цикл: Хорда-лосар [CONFIRMED]
  1-й день: очищение жадности и привязанности; щедрость [CONFIRMED]
```

For a whole range (or only the observance days inside it), use `BonCalendar.days()`, or the
`--losar` / `--month` / `--year` modes of the CLI:

```python
from datetime import date
from boncal import BonCalendar

bon = BonCalendar()
obs = bon.days(date(2026, 1, 18), date(2026, 1, 21), observances_only=True)
for d in obs:
    tags = [a.title for a in d.annual] + [f"{m.lunar_day}-й день" for m in d.monthly]
    print(d.gregorian, f"Хор {d.horda.month}/{d.horda.day}", "|", "; ".join(tags))
```
```console
2026-01-18 Хор 11/30 | 30-й день
2026-01-19 Хор 12/1 | новолуние Чжанчжун-лосара, сходина общины; 1-й день
2026-01-21 Хор 12/3 | паринирвана Мугьял Шенсе Норбу Вангьяла Ринпоче
```

```console
$ python -m boncal --losar 2027
2027-01-08 · phugpa · Чжанчжун-лосар (бонский год 2027)
  Хор-позиция: год 2026, месяц 12, день 1
```

The annual cycle of practices is defined by a **position in the month**, not by a Gregorian date:
several practices may stand at one position, and this is visible at once:

```python
from boncal import bon

for position in (1, 12):
    for entry in bon.annual_cycle(position):
        print(f"позиция {position:2d}: {entry.title} [{entry.status.name}]")
print("годовая отметчина 2026:", bon.anniversary(2026))
```
```console
позиция  1: Хорда-лосар [CONFIRMED]
позиция  1: праздник Ньямме Шераб Гьялцена [CONFIRMED]
позиция  1: Шен чам [CONFIRMED]
позиция  1: праздник месяца чудес [CONFIRMED]
позиция  1: подготовка к общим практикам Маваи Сенге и Дренпа Намка [CONFIRMED]
позиция  1: общая практика Маваи Сенге и Дренпа Намка [CONFIRMED]
позиция 12: новолуние Чжанчжун-лосара, сходина общины [CONFIRMED]
позиция 12: паринирвана Мугьял Шенсе Норбу Вангьяла Ринпоче [CONFIRMED]
позиция 12: праздник рождения Тонпа Шенраба Миво [CONFIRMED]
позиция 12: экзамены по чаму и чтениям [CONFIRMED]
позиция 12: подготовка к Гутор [CONFIRMED]
позиция 12: праздник Шен Гутор [CONFIRMED]
годовая отметчина 2026: 18043
```

`anniversary` counts years from the published anniversaries, not from an "epoch" as a computational
point: Bön chronology is not tied to the day count.

## 5. What the library does not promise

This is not a list of bugs but the applicability boundary. Beyond it the calculation continues and
remains deterministic — but it stops resting on an external check, and it must be read as
"not checked" rather than "correct".

**An unconfirmed rule requires an explicit opt-in.** Without it the method refuses with
`UnconfirmedRuleError` and explains in the message itself why the rule is unconfirmed; with
`accept_unconfirmed=True` it returns an ordinary `int`. The separate
`bon.SHEN_NUMBERING_STATUS` remains `HYPOTHESIS`; the example adds that label when printing:

```python
from boncal import bon

try:
    bon.shen_month(8)
except Exception as exc:
    print(f"без opt-in: {type(exc).__name__}")
print("после opt-in:", bon.shen_month(8, accept_unconfirmed=True), "[ГИПОТЕЗА]")
```
```console
без opt-in: UnconfirmedRuleError
после opt-in: 9 [ГИПОТЕЗА]
```

**The year range is stated in the library's own words** (the numbers are the
`MIN/MAX_GREGORIAN_YEAR` constants, not the standard library's message):

```python
from boncal import Calendar

cal = Calendar()
for year in (2, 3, 9997, 9998):
    try:
        cal.year_calendar(year)
        print(f"{year}: построен")
    except ValueError as exc:
        print(f"{year}: ValueError: {exc}")
```
```console
2: ValueError: год 2 вне диапазона boncal: 3..9997
3: построен
9997: построен
9998: ValueError: год 9998 вне диапазона boncal: 3..9997
```

**One day can belong to two months.** A month boundary falls in the middle of the civil day, and
two ways of asking about a day give two answers: `from_gregorian` names one month, while the month
itself counts that day as its own. The behaviour is fixed as it is: the API does not guess the
"right" month — this is not a call error but a contract:

```python
from datetime import date
from boncal import Calendar, TibetanTradition

cal = Calendar(TibetanTradition.TSURPHU)
stamp = date(1700, 9, 13)
print(cal.from_gregorian(stamp))
for month in cal.year_calendar(1700).months:
    for day in month.days:
        if day.gregorian == stamp:
            start = next(d.gregorian for d in month.days
                         if d.gregorian and not d.is_skipped)
            print(f"день {stamp} носит месяц {month.number}: лунная дата {day.day},"
                  f" старт месяца {start}")
```
```console
TibetanDate(year=1700, month=7, is_leap_month=False, day=30, is_leap_day=False, is_skipped=False, gregorian=datetime.date(1700, 9, 13), julian_day=2342228)
день 1700-09-13 носит месяц 7: лунная дата 30, старт месяца 1700-08-15
день 1700-09-13 носит месяц 8: лунная дата 1, старт месяца 1700-09-13
```

**At the day boundary, decisions diverge.** If the boundary of a lunar date stands less than a
minute from midnight, two independent exact arithmetics may decide skipping/duplication differently.
This is not "noise" but a class with its own cases; the analysis is in
[sources and limitations](sources-and-limitations.md).

**Outside 1200–2350 there is no external support.** Inside this window the calculation is
cross-checked continuously; beyond its edges, only by the library's own tests and the primary
source. The API itself answers the same question: `Calendar.attested_range()` returns the list of
Gregorian years for which there is an external cross-check, and it must be read as "at least
something was cross-checked", not as "the year is covered in full" (the method does not distinguish
density by year):

```python
from boncal import Calendar

years = Calendar().attested_range()
print(len(years), years[0], years[-1], 1650 in years, 1100 in years)
```
```console
1151 1200 2350 True False
```

**What the method does not promise.** A year in the list means that at least one external line was
cross-checked against us on at least one month or day of that Gregorian year. The method does
not distinguish continuous monthly bands from sampled grids or attest every output. Outside the list the
calculation still answers deterministically, and such an answer reads as "not cross-checked". And
one more thing: the list is a fact about **this project's cross-check artefacts**, so in a built
package it comes from a compact manifest that ships with the wheel; if a copy has neither the
artefacts nor the manifest, the method refuses (`FileNotFoundError`) rather than returning an empty
list — an empty list would read as "nothing was cross-checked".

**A civil date can have no label in the selected model.** On rare month seams,
`from_gregorian()` raises `ValueError` rather than inventing a label or returning a
neighbouring day. For example:

```python
from datetime import date
from boncal import Calendar, TibetanTradition

try:
    Calendar(TibetanTradition.TSURPHU).from_gregorian(date(1769, 12, 28))
except ValueError as exc:
    print(exc)
```

```console
no Tibetan calendar day maps to 1769-12-28
```

This refusal is separate from the supported-year bounds. Applications should handle
`ValueError` at the conversion boundary; see [sources and limitations](sources-and-limitations.md).

## 6. How to read the cross-check labels

The external cross-check gives every month a verdict; the labels are in the language of the
three-way interlock:

| label | what it means |
|---|---|
| `AGREE3` | all three lines give one sequence of lunar dates and one month start |
| `US_CAL` | we and `caltib` together, Henning's tables differently |
| `US_HEN` | we and Henning together, `caltib` differently |
| `ORACLES_AGAINST_US` | two external engines agree **against** us — candidates for a defect of ours live here |
| `ALL_DIFFER` | three different answers |
| `NO_COUNTERPART` | one side has no month at that position at all |

The cross-check artefacts themselves are not shipped with the library. Open-license reference
engines and restricted proprietary datasets are distinct; neither is included in this distribution.
Aggregate volumes of the cross-check, the list of cross-checked years and the
divergence classes are in [sources and limitations](sources-and-limitations.md).

## 7. Where to look next

- [README](../README.md) — the project's guarantees and status;
- [API](api.md) — the public surface and types;
- [calendar model](calendar-model.md) — what Bön shares with Phugpa and what it does not;
- [sources and limitations](sources-and-limitations.md) — what the calculation was cross-checked
  against and where the support ends;
- [release policy](release-policy.md) — versions and breaking changes.
