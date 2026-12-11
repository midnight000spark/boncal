# SPDX-License-Identifier: MIT
#
# Derived from dorjeduck/tibcal, file public/tibetan_calendar.py:
#   Copyright (c) 2026 Martin Dudek (MIT License)
#   Source:   https://github.com/dorjeduck/tibcal
#   Git blob: 4e0b05fd90c6af8656ca0de3d99479824df873f6
#   Fetched:  2026-09-17
#   sha256:   05fa24260561fa626cb359f3741ae6cacf1ef44b1220f75f160ce3e017692745
#
# Modifications by boncal (all outside the canonical mathematical subset; see NOTICE items 1/1a):
#   1. an additive memoization layer (`_true_jdn_key` / `_true_jdn_cached`) with the matching
#      call-site swap inside `_build_month` (same arguments, same order);
#   2. immutable result types: `TibetanDate` / `TibetanMonth` / `TibetanYear` are frozen
#      dataclasses, and `days` / `months` are tuples built by explicit copying constructors;
#   3. tradition type validation: `_const` raises `TypeError` for anything but the two
#      `TibetanTradition` members (upstream silently fell through to Tsurphu);
#   4. plain `date` validation (1.0.1): `_check_date` refuses `datetime` and non-`date` values
#      with `TypeError` in `gregorian_to_tibetan` (D-7);
#   5. month-endpoint pruning (1.0.1 / 1.1.1): `tibetan_calendar_for_year` and
#      `gregorian_to_tibetan` skip months whose endpoints `[jdn(0)+1..jdn(30)]` cannot
#      overlap the requested year/date (identical output across 3..9997).
# The canonical mathematical subset (`_true_jdn`, `_moon_tab`, `_sun_tab`, `_interp`, the
# constant tables and epoch fields) is byte-for-byte the upstream file.
# Full license texts: see LICENSE and NOTICE at the repository root.

"""Tibetan calendar helper (Phugpa and Tsurphu traditions).

Pure-Python, stdlib only. Implements Svante Janson, "Tibetan Calendar
Mathematics" (arXiv:1401.6285): Phugpa at the E806 epoch and Tsurphu at the
E1852 epoch, for which the paper gives fully explicit rational constants. No
ephemeris or external dependency is needed: the algorithm is exact integer /
rational arithmetic.

The Tibetan calendar is lunisolar. A synodic month has 30 *lunar days*
(``tithi``), but a calendar day runs dawn-to-dawn, so lunar days are
periodically **skipped** (``chad``, a lunar day wholly inside one calendar day)
or **duplicated** (``lhag``, a lunar day spanning an extra calendar day; the
first instance is the *leap day*). **Leap months** are inserted by the
intercalation rule. This stutter/repeat versus the Gregorian calendar is the
asymmetry the module exposes.

Both the Phugpa (epoch E806) and Tsurphu (epoch E1852) traditions are
implemented; all constants are transcribed verbatim from Janson (§3-5 and
Appendix A.2 respectively).
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from fractions import Fraction
from functools import lru_cache
from typing import Optional

# Julian Day Number of proleptic-Gregorian 0001-01-01 minus 1
# (so jdn - _JDN_GREGORIAN_OFFSET == date.toordinal()).
# Verified via Gregorian 2000-01-01 == JDN 2451545, ordinal 730120.
_JDN_GREGORIAN_OFFSET = 1721425


class TibetanTradition(Enum):
    """Tibetan calendar tradition."""

    PHUGPA = "phugpa"
    TSURPHU = "tsurphu"


@dataclass(frozen=True)
class _Constants:
    """Janson's rational constants and intercalation rule for one tradition."""

    year0: int               # epoch Gregorian year (Y0)
    month0: int              # epoch month number (M0, always 3 — Remark 3)
    beta_star: int           # intercalation phase constant (beta*)
    m1: Fraction             # mean length of a lunar month (days)
    m2: Fraction             # mean length of a lunar day (= m1 / 30)
    m0: Fraction             # mean-date epoch constant (a Julian Day Number)
    s1: Fraction             # mean solar motion per month (circle fraction)
    s2: Fraction             # mean solar motion per lunar day (= s1 / 30)
    s0: Fraction             # mean-sun epoch constant
    a1: Fraction             # lunar-anomaly motion per month
    a2: Fraction             # lunar-anomaly motion per lunar day
    a0: Fraction             # lunar-anomaly epoch constant
    leap_ix: tuple[int, int]  # intercalation indices marking a leap month
    round_offset: int        # +17 for Phugpa (5.10); 0 for Tsurphu (A.9)


# Phugpa, epoch E806 (Y0 = 806, M0 = 3). Constants verbatim from Janson,
# "Tibetan Calendar Mathematics", §3-5; leap rule (5.8)/(5.10).
_PHUGPA = _Constants(
    year0=806,
    month0=3,
    beta_star=61,
    m1=Fraction(167025, 5656),
    m2=Fraction(167025, 5656) / 30,
    m0=2015501 + Fraction(4783, 5656),
    s1=Fraction(65, 804),
    s2=Fraction(65, 804) / 30,
    s0=Fraction(743, 804),
    a1=Fraction(253, 3528),
    a2=Fraction(1, 28),
    a0=Fraction(475, 3528),
    leap_ix=(48, 49),
    round_offset=17,
)

# Tsurphu, epoch E1852 (Y0 = 1852, M0 = 3). Same mean motions (m1/s1/a1) and
# astronomical functions as Phugpa; different epoch constants and the simpler
# leap rule (A.9): leap iff ix in {0, 1}, true month rounded down with no +17
# offset. Constants verbatim from Janson Appendix A.2, eqs (A.6)-(A.9).
_TSURPHU = _Constants(
    year0=1852,
    month0=3,
    beta_star=14,
    m1=Fraction(167025, 5656),
    m2=Fraction(167025, 5656) / 30,
    m0=2397598 + Fraction(1197103, 7635600),
    s1=Fraction(65, 804),
    s2=Fraction(65, 804) / 30,
    s0=Fraction(23, 27135),
    a1=Fraction(253, 3528),
    a2=Fraction(1, 28),
    a0=Fraction(1, 49),
    leap_ix=(0, 1),
    round_offset=0,
)

# moon equation table, base values for arguments 0..7 (Janson §4).
# Period 28, antisymmetric about 14: tab(14 - i) = tab(i), tab(14 + i) = -tab(i).
_MOON_TAB_BASE = (0, 5, 10, 15, 19, 22, 24, 25)

# sun equation table, base values for arguments 0..3 (Janson §4).
# Period 12, antisymmetric about 6: tab(6 - i) = tab(i), tab(6 + i) = -tab(i).
_SUN_TAB_BASE = (0, 6, 10, 11)


def _moon_tab(i: int) -> int:
    """Integer moon-equation table value at integer argument ``i`` (mod 28)."""
    i %= 28
    if i <= 7:
        return _MOON_TAB_BASE[i]
    if i <= 14:
        return _MOON_TAB_BASE[14 - i]
    if i <= 21:
        return -_MOON_TAB_BASE[i - 14]
    return -_MOON_TAB_BASE[28 - i]


def _sun_tab(i: int) -> int:
    """Integer sun-equation table value at integer argument ``i`` (mod 12)."""
    i %= 12
    if i <= 3:
        return _SUN_TAB_BASE[i]
    if i <= 6:
        return _SUN_TAB_BASE[6 - i]
    if i <= 9:
        return -_SUN_TAB_BASE[i - 6]
    return -_SUN_TAB_BASE[12 - i]


def _interp(arg: Fraction, table) -> Fraction:
    """Linear interpolation of an equation table at fractional ``arg``."""
    lo = arg.__floor__()
    frac = arg - lo
    a = table(lo)
    b = table(lo + 1)
    return a + (b - a) * frac


def _const(tradition: TibetanTradition) -> _Constants:
    """Constants of a tradition; anything but the two enum members is an error.

    Annotations are not enforced at runtime: before audit 01.11 (K-07) any other value -
    ``"phugpa"``, ``"tsurphu"``, ``None``, a number - silently answered as *Tsurphu*, so a
    caller who passed the tradition by name got the other calendar with no signal at all.
    Both members stay accepted; everything else is refused here, at the boundary.
    """
    if tradition is TibetanTradition.PHUGPA:
        return _PHUGPA
    if tradition is TibetanTradition.TSURPHU:
        return _TSURPHU
    raise TypeError(
        f"tradition must be a TibetanTradition member (PHUGPA or TSURPHU), "
        f"got {tradition!r}")


@dataclass(frozen=True)
class TibetanDate:
    """One Tibetan calendar day.

    A *skipped* lunar day has no calendar day, so ``gregorian`` is ``None``.
    A *leap day* is the first of a duplicated pair sharing the same number.

    Immutable (K-04): the index returns the very object it stores, so a writable
    field let a caller corrupt later lookups (``td.day = 99`` was observed to
    change the answer). ``frozen=True`` closes that path while keeping the type.
    """

    year: int
    month: int
    is_leap_month: bool
    day: int
    is_leap_day: bool
    is_skipped: bool
    gregorian: Optional[date]
    julian_day: int


@dataclass(frozen=True, init=False)
class TibetanMonth:
    """One Tibetan month: its calendar days in order. Immutable.

    ``days`` is a ``tuple``, not a ``list``. A writable sequence here was a
    handle on the index one level below the frozen fields: clearing the returned
    list changed every later ``Calendar.month()`` answer (observed 2026-11-06).
    The constructor accepts any iterable and copies it into a tuple, so a caller
    who keeps the list passed in cannot mutate the month through it afterwards.
    """

    number: int
    is_leap_month: bool
    days: tuple[TibetanDate, ...]

    def __init__(self, number: int, is_leap_month: bool,
                 days: Iterable[TibetanDate]) -> None:
        # `days` is annotated above with the *stored* type; the parameter says
        # `Iterable` on purpose, because that is what this constructor really
        # accepts. `init=False` exists only so the signature can say so - the
        # dataclass plugin has no separate "input type" for a field.
        object.__setattr__(self, "number", number)
        object.__setattr__(self, "is_leap_month", is_leap_month)
        object.__setattr__(self, "days", tuple(days))


@dataclass(frozen=True, init=False)
class TibetanYear:
    """Tibetan months overlapping a given Gregorian year. Immutable.

    ``months`` is a ``tuple`` for the same reason as :attr:`TibetanMonth.days`;
    the constructor accepts any iterable and copies it into a tuple.
    """

    western_year: int
    tradition: TibetanTradition
    months: tuple[TibetanMonth, ...]

    def __init__(self, western_year: int, tradition: TibetanTradition,
                 months: Iterable[TibetanMonth]) -> None:
        object.__setattr__(self, "western_year", western_year)
        object.__setattr__(self, "tradition", tradition)
        object.__setattr__(self, "months", tuple(months))


def _true_jdn(d: int, n: int, c: _Constants) -> int:
    """Julian Day Number of the calendar day ending lunar day ``d`` of true
    month ``n`` (Janson §5: floor of ``true_date``)."""
    mean_date = n * c.m1 + d * c.m2 + c.m0
    mean_sun = n * c.s1 + d * c.s2 + c.s0
    anomaly_moon = n * c.a1 + d * c.a2 + c.a0
    anomaly_sun = mean_sun - Fraction(1, 4)

    moon_equ = _interp((anomaly_moon % 1) * 28, _moon_tab)
    sun_equ = _interp((anomaly_sun % 1) * 12, _sun_tab)

    true_date = mean_date + moon_equ / 60 - sun_equ / 60
    return true_date.__floor__()


# --- boncal: memoization layer for _true_jdn --------------------------------
#
# `_true_jdn` is a pure function of (lunar day, true-month number, tradition
# constants), and profiling found it dominating the runtime (about 97 %), with
# roughly two thirds of its calls being repeats. Memoizing it changes time only;
# the answers are the same function's answers.
#
# The cache key is written out in `_true_jdn_key` rather than left implicit in
# an `lru_cache` signature, for one reason: an implicit key is the argument
# tuple itself, so a key that drops an argument is indistinguishable from a
# correct one -- it just quietly hands back somebody else's answer. A named key
# can be grepped, reviewed and planted as a mutant, and such a mutant is
# required to go red.
#
# What the key must contain: `d` (lunar day), `n` (true-month number) and `c`
# (the tradition's constant bundle). `c` is not decoration -- `_const()` returns
# one of two bundles, `_PHUGPA` or `_TSURPHU`, and the same (d, n) in the other
# tradition is a different calendar day. A key without `c` would cross-answer
# the two traditions, and the damage would land on historical divergences rather
# than on a crash.
#
# State lives inside the `lru_cache` wrapper, not in a module-level container:
# nothing outside this module can reach it, nothing can add an entry, and
# clearing it cannot change an answer -- the same input gives the same output
# whatever the cache currently holds. `maxsize` is a memory ceiling, not a
# correctness argument: an unbounded cache measured +21 MB for no dependable
# extra speed.

_CACHE_MAXSIZE = 1024


def _true_jdn_key(c: _Constants, d: int, n: int) -> tuple[_Constants, int, int]:
    """Cache key for `_true_jdn`: everything that affects the answer, nothing else."""
    return (c, d, n)


@lru_cache(maxsize=_CACHE_MAXSIZE)
def _true_jdn_cached(key: tuple[_Constants, int, int]) -> int:
    """Memoized `_true_jdn`. Counts no arithmetic of its own."""
    c, d, n = key
    return _true_jdn(d, n, c)


def _month_instances(year: int, month: int, c: _Constants) -> list[tuple[int, bool]]:
    """True-month instances for Tibetan ``(year, month)`` (Janson §5).

    A normal month yields one ``(n, is_leap=False)``. When the intercalation
    rule marks this month name as doubled, it yields the leap month first
    ``(n, True)`` then its regular partner ``(n + 1, False)``.
    """
    m_star = 12 * (year - c.year0) + month - c.month0
    ix = (2 * m_star + c.beta_star) % 65
    is_leap = ix in c.leap_ix
    n = (67 * m_star + c.beta_star + c.round_offset) // 65 - (1 if is_leap else 0)
    if is_leap:
        return [(n, True), (n + 1, False)]
    return [(n, False)]


def _build_month(year: int, month: int, n: int, is_leap: bool,
                  c: _Constants) -> TibetanMonth:
    """Build one Tibetan month (given its true-month count) with
    skip/duplicate resolution."""
    # JDN of the calendar day ending each lunar day 0..30 (0 = end of prev month).
    # boncal: the call goes through the memoized entry point; arguments
    # unchanged (the only edit to this function body).
    jdn = [_true_jdn_cached(_true_jdn_key(c, d, n)) for d in range(0, 31)]

    days: list[TibetanDate] = []
    for d in range(1, 31):
        prev, cur = jdn[d - 1], jdn[d]
        if cur == prev:
            # Lunar day wholly inside one calendar day -> skipped, no date.
            days.append(TibetanDate(year, month, is_leap, d, False, True,
                                     None, cur))
            continue
        if cur - prev >= 2:
            # Duplicated: an extra calendar day carries this number first
            # (the leap day), then the regular one.
            leap_jdn = prev + 1
            days.append(TibetanDate(
                year, month, is_leap, d, True, False,
                date.fromordinal(leap_jdn - _JDN_GREGORIAN_OFFSET), leap_jdn))
        days.append(TibetanDate(
            year, month, is_leap, d, False, False,
            date.fromordinal(cur - _JDN_GREGORIAN_OFFSET), cur))

    return TibetanMonth(number=month, is_leap_month=is_leap, days=days)


def _check_date(g: date) -> date:
    """Accept plain calendar date only; refuse datetime so time-of-day never enters (D-7)."""
    if isinstance(g, datetime) or not isinstance(g, date):
        raise TypeError(
            f"expected datetime.date (not datetime), got {type(g).__name__}: {g!r}"
        )
    return g


def tibetan_calendar_for_year(
    western_year: int,
    tradition: TibetanTradition = TibetanTradition.PHUGPA,
) -> TibetanYear:
    """Full Tibetan calendar whose calendar days fall in ``western_year``.

    Iterates Tibetan months over a three-year window, keeps every month that
    contributes at least one calendar day inside ``western_year``, and exposes
    each day's skip / duplicate / leap-month status.

    Args:
        western_year: Gregorian year to cover.
        tradition: Tibetan tradition.

    Returns:
        A ``TibetanYear`` with the contributing ``TibetanMonth`` objects in
        chronological order. Months may carry days slightly outside the year
        at the boundaries; ``TibetanMonth.is_leap_month`` flags leap months.
    """
    c = _const(tradition)
    year_start_jdn = date(western_year, 1, 1).toordinal() + _JDN_GREGORIAN_OFFSET
    year_end_jdn = date(western_year, 12, 31).toordinal() + _JDN_GREGORIAN_OFFSET
    months: list[TibetanMonth] = []
    for y in (western_year - 1, western_year, western_year + 1):
        for m in range(1, 13):
            for n, is_leap in _month_instances(y, m, c):
                # Calendar days of month `n` span (jdn_0, jdn_30]; skip non-overlapping months.
                jdn_0 = _true_jdn_cached(_true_jdn_key(c, 0, n))
                jdn_30 = _true_jdn_cached(_true_jdn_key(c, 30, n))
                if jdn_30 < year_start_jdn or jdn_0 >= year_end_jdn:
                    continue
                tm = _build_month(y, m, n, is_leap, c)
                if any(td.gregorian is not None
                       and td.gregorian.year == western_year
                       for td in tm.days):
                    months.append(tm)
    months.sort(key=lambda tm: next(
        td.julian_day for td in tm.days if td.gregorian is not None))
    return TibetanYear(western_year, tradition, months)


def gregorian_to_tibetan(
    g: date,
    tradition: TibetanTradition = TibetanTradition.PHUGPA,
) -> TibetanDate:
    """Convert a Gregorian date to its Tibetan calendar day.

    Args:
        g: Gregorian date.
        tradition: Tibetan tradition.

    Returns:
        The matching ``TibetanDate`` (never a skipped day).

    Raises:
        TypeError: if ``g`` is a ``datetime`` or not a ``date``.
        ValueError: if no Tibetan calendar day maps to ``g`` (should not occur).
    """
    _check_date(g)
    c = _const(tradition)
    target = g.toordinal() + _JDN_GREGORIAN_OFFSET
    for y in (g.year - 1, g.year, g.year + 1):
        for m in range(1, 13):
            for n, is_leap in _month_instances(y, m, c):
                jdn_0 = _true_jdn_cached(_true_jdn_key(c, 0, n))
                jdn_30 = _true_jdn_cached(_true_jdn_key(c, 30, n))
                if jdn_30 < target or jdn_0 >= target:
                    continue
                for td in _build_month(y, m, n, is_leap, c).days:
                    if td.julian_day == target and not td.is_skipped:
                        return td
    raise ValueError(f"no Tibetan calendar day maps to {g.isoformat()}")


def tibetan_to_gregorian(
    t: TibetanDate,
    tradition: TibetanTradition = TibetanTradition.PHUGPA,
) -> date:
    """Convert a ``TibetanDate`` back to its Gregorian date.

    Args:
        t: A non-skipped Tibetan date (only ``year``, ``month``, ``day``,
            ``is_leap_month``, ``is_leap_day`` are used).
        tradition: Tibetan tradition.

    Returns:
        The Gregorian date.

    Raises:
        ValueError: if ``t`` is a skipped day or cannot be located.
    """
    if t.is_skipped:
        raise ValueError("skipped Tibetan day has no Gregorian date")
    c = _const(tradition)
    for n, is_leap in _month_instances(t.year, t.month, c):
        if is_leap != t.is_leap_month:
            continue
        for td in _build_month(t.year, t.month, n, is_leap, c).days:
            if (td.day == t.day
                    and td.is_leap_day == t.is_leap_day
                    and td.gregorian is not None):
                return td.gregorian
    raise ValueError(
        f"Tibetan date {t.year}-{t.month}-{t.day} "
        f"(leap_month={t.is_leap_month}, leap_day={t.is_leap_day}) not found"
    )
