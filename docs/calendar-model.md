# The boncal calendar model

> **Role.** What exactly the library computes: the computational core, the Bön layer on top of
> it, and the boundary between them. Every statement carries a source and a confidence level;
> anything unconfirmed is marked as a hypothesis rather than presented as fact.
>
> **In brief.** Boncal's Bön layer is **implemented as a preset over the Phugpa/Tsurphu core**
> (moon phases, skipping and duplication of lunar days, leap months): the library changes the
> **nomenclature, the New Year's day and the month numbering**, not the arithmetic. This is a
> fact about the library's construction. Whether *every* Yungdrung Bön calendar computes
> identically to Phugpa is a **secondary-source claim, not an established identity** (see §2).

## 1. The computational core

The core is the Phugpa/Tsurphu calendar after Svante Janson, "Tibetan Calendar Mathematics"
(`arXiv:1401.6285`), in the implementation of `dorjeduck/tibcal` (MIT), with three changes
outside the canonical mathematical subset: a memoization layer, immutable result types
(`frozen` + `tuple`), and tradition type validation. The canonical mathematical subset — the
body of the calculation function, the tables and the constants — is byte-for-byte identical to
the vendored upstream; the list of changes and their attribution are in [NOTICE](../NOTICE).

**Why exact arithmetic.** All intervals are rational numbers, and whether a lunar date is
skipped or duplicated is decided by an integer comparison (`cur == prev`, `cur - prev >= 2`),
not by rounding. Libraries based on `double` diverge at day boundaries; here that class of
error is impossible by construction.

Three quantities define the calendar:

- **mean date** (`mean_date`) — a linear function of the lunar day and the month number;
- **the equations of the Moon and the Sun** — tabular interpolation over the anomalies
  (antisymmetric tables);
- **true date** (`true_date`) — the mean date with corrections; the day number is taken from it.

The calculation is carried out in Julian day numbers (JDN); `datetime.date` appears only at the
boundary with the consumer.

### The two traditions

`TibetanTradition.PHUGPA` (epoch 806 CE) and `TibetanTradition.TSURPHU` (epoch 1852 CE). Their
mean motions and astronomical functions are shared; what differs is the epoch, the offsets, and
the **leap month rule**: in Phugpa a leap month is marked by the cycle indices 48 and 49, in
Tsurphu by 0 and 1.

### Constants

```
M1 = 167025/5656      M0 = 2015501 + 4783/5656
S1 = 65/804           S0 = 743/804
A1 = 253/3528         A0 = 475/3528
MOON_TAB = (0, 5, 10, 15, 19, 22, 24, 25)
SUN_TAB  = (0, 6, 10, 11)
```

Janson (**Remark 14**, eqs. (7.13)/(7.24)) gives an alternative for `A2`: the standard `1/28`
or `1/28 + 1/105840 = 3781/105840`. The alternative makes the lunar anomaly continuous at the
month seam (the standard value leaves a small jump there); Henning's computed calendars use it.
The resulting difference in `true_date` is at most `1/1512` of a day (≈57 s, Janson's own bound),
so the two variants give different Tibetan dates on average about **one day in 4100** — Janson's
recent examples are 2001-02-10, 2006-05-10 and 2025-11-19 (not an exhaustive list). The library
keeps the standard `1/28` (the value most almanacs use, vendored from `tibcal`); the independent
oracle `@hnw/date-tibetan` agrees with `1/28` on those three example dates. The nine seam months
where two external lines agree against Boncal are explained by this convention difference,
not a demonstrated arithmetic defect — see [sources and limitations](sources-and-limitations.md) §3.

## 2. What Bön adds to the core

Janson (Appendix A.1, citing Berzin 1986) states: *"The Bon calendar is the same as the Phugpa."*
This is a **secondary-source claim**, not an independently established algorithmic identity of
every Yungdrung Bön calendar: Ramble (2013) describes the cultural assimilation of astrology in
Bön but does not formalise its computation, and FPYB publishes a separately named Shen
calculation without an open specification. **Boncal's Bön layer uses the Phugpa core by
construction** (a project decision backed by specific published correspondences); the table
below describes what the preset changes relative to that core, not a proof of traditional
identity.

| Parameter | Boncal preset vs Phugpa core | Source |
|---|---|---|
| Moon phases, skipping/duplication of days and months (core) | **Same core by construction**; traditional identity not established | Janson A.1 → Berzin 1986 (secondary claim); library code |
| New Year's day | **Changed**: the Bön New Year is the 1st calendar day of the **12th** Horda month; the Tibetan one is the 1st | FPYB (the Zhangzhung Losar history) |
| Month numbering (Shen vs Horda) | **Optional hypothesis**: `shen = horda + 1`, with wraparound 12→1, requires explicit opt-in | FPYB (observation, not a directly attested rule) |
| Names of years and months | **Incomplete, source-backed nomenclature**; the API does not supply a full Zhangzhung naming table | Published names in the preset; historical context in Ramble |
| Special practice days | **Changed**: a set of its own; the Buddhist "dakini" days are not among them | Nine Ways, FPYB |

Why the New Year was shifted: according to tradition, in the 13th century the calendar was
changed, moving the New Year a month later — the present-day Tibetan (Horda) one. The Bön New
Year stayed in the 12th month; Ramble confirms it as an archaic "agrarian" New Year. The library
parameterizes these differences instead of hard-coding them: the year's reference point, the
starting month, the numbering offset and the names are all preset configuration.

### Shen numbering — a hypothesis, not a fact

An observation made in 2026 yields a "Shen ↔ Horda" pairing for all twelve months:
`shen = horda + 1` with the wraparound `12 → 1`. No direct source that formulates this rule has
been found, and it runs into an unresolved case: in a Shen year that has both a leap and an
ordinary Horda 2nd month, the rule would call both of them "Shen 3". The library therefore
treats Shen numbering as an **opt-in hypothesis**: without explicit consent the method refuses
with `UnconfirmedRuleError` rather than answering silently.

### Names of years and months

The preset does not invent a complete Zhangzhung naming table. `month_name()` returns
three strings: Tibetan name, Sanskrit name and animal; it does not return a Zhangzhung
name field. The alignment of those names is labelled separately by `month_naming_status()`.

`year_name()` returns a sourced record for five published years, or `None` for an unlisted
year. One recorded exception is 2021: FPYB publishes **Iron Elephant**, rather than the
Tibetan **Iron Ox**. That single observation does not establish a general ox-to-elephant
substitution rule. The Bön New Year boundary also differs from Tibetan Losar.

### Special days and practices

The monthly and yearly lists of Bön practices are published openly (the yearly cycle is the
practice schedule of Triten Norbutse monastery; the FPYB "Shen Calendar Key"). In the library
every entry carries a verbatim quotation, a source reference and a confirmation status. In
summary:

| Lunar day | What is observed |
|---|---|
| 1, 8, 14, 15, 16, 19, 22, 29, 30 | auspicious days of the month |
| 8, 15, 22, 30 | the "four principal" days of the month |
| 10 | the three sages (Drenpa Namkha and the twin sons) |
| 15, 30 | tsog days |
| 25 | not found in the Bön lists — in the Buddhist ones it is the dakini day, but it is not included in the Bön set |

The two sets of special days (Nine Ways and FPYB) are **not merged** into one: they disagree,
and the library shows the disagreement rather than choosing on the reader's behalf.

## 3. Boundaries and honest caveats

- **"There are no Buddhist special days in Bön"** is not established by absence from the
  consulted lists. The preset includes only sourced entries; absence is not a universal rule.
- **The rule `shen = horda + 1`** is suggested by observations, not confirmed as a general
  rule by a direct source; see §2.
- **Chronology.** In the traditional Bön chronology, Tonpa Shenrab was born in 16,017 BCE;
  within the tradition there are other versions too (1917 BCE and others) — different methods
  of counting, and this is not an error on the sources' part. `bon.anniversary()` counts years
  from the published anniversaries, not from an "epoch" as a computational point: Bön
  chronology is not tied to the day count.
- **Data from closed applications** (Shen Calendar, Gyalshen Bön Calendar) are not used as a
  source of a rule; only a single observed oracle value with a reference is permissible.

What the calculation was cross-checked against, and where external support ends, is covered in
[sources and limitations](sources-and-limitations.md).
