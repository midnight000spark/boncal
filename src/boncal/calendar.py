"""Indexing façade over the engine: stable public API plus O(1) lookups.

The module-level functions rebuild up to three years of months on every call
(~28 ms per conversion). ``Calendar`` builds a Gregorian year once and answers
from a dict afterwards, which is what a caller doing bulk conversion or rendering
a month needs.

No calendar rules live here: it caches the engine's answers and does not change
them. Cached state is per instance, so two ``Calendar`` objects never interfere
and there is no global state.

The one exception is :meth:`Calendar.attested_range`, which answers «where does
the external support end» from this repository's comparison artifacts - or, in a
built package, from the compact manifest that ships beside :mod:`boncal.attestation`
(D-14). It computes nothing and caches nothing; it exists because «where does the
external support end» must be readable from the API and not from a README (D-9).
"""

from __future__ import annotations

from datetime import date

from .attestation import attested_years
from .engine import (
    TibetanDate,
    TibetanMonth,
    TibetanTradition,
    TibetanYear,
    _check_date,
    tibetan_calendar_for_year,
)

MonthKey = tuple[int, int, bool]
DayKey = tuple[int, int, int, bool, bool]

#: Границы, которые façade готова отдать. Числа измерены 22.09, а не выбраны: движок
#: строит целые месяцы вокруг запроса, и за этими краями `_build_month` просит у
#: `datetime.date` день вне пролептического григорианского календаря. До T40 оттуда
#: приходил чужой текст - `ValueError: ordinal must be >= 1` на годах 1 и 2 и
#: `year 10000 is out of range` на 9998 и 9999; верхняя граница - следствие limits
#: `date`, а не свойство арифметики титх. Тип ошибки остаётся `ValueError`.
#: Это граница *вычислимой* части; где кончается внешняя опора - отдельный вопрос,
#: и он отвечается методом `attested_range()` (D-9), а не этой константой.
MIN_GREGORIAN_YEAR = 3
MAX_GREGORIAN_YEAR = 9997


def _day_key(td: TibetanDate) -> DayKey:
    return (td.year, td.month, td.day, td.is_leap_month, td.is_leap_day)


def _check_int(value: object, name: str) -> int:
    """Accept plain int only; refuse bool, float and other types with TypeError."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int (not {type(value).__name__}): {value!r}")
    return value


def _check_tradition(value: TibetanTradition) -> TibetanTradition:
    """Refuse anything but the two members, at the boundary (K-07/K-05)."""
    if value is not TibetanTradition.PHUGPA and value is not TibetanTradition.TSURPHU:
        raise TypeError(
            f"tradition must be a TibetanTradition member (PHUGPA or TSURPHU), got {value!r}")
    return value


def _candidate_years(center: int) -> tuple[int, ...]:
    """Candidate Gregorian years around ``center``, clipped to supported bounds."""
    if not MIN_GREGORIAN_YEAR <= center <= MAX_GREGORIAN_YEAR:
        return (center,)
    return tuple(
        y for y in (center, center - 1, center + 1)
        if MIN_GREGORIAN_YEAR <= y <= MAX_GREGORIAN_YEAR
    )


class Calendar:
    """A tradition-bound calendar with a lazily built per-year index.

    State contract:

    * ``tradition`` may be reassigned: the setter validates it and **sequentially
      drops all four caches** (``_years``, ``_by_gregorian``, ``_by_tibetan``,
      ``_months``) (K-05, D-17). The four ``clear()`` calls are **not** an atomic
      operation. The supported use is **sequential access to one instance, or
      external synchronization of a shared one**: even concurrent **reads** of a
      single instance may build caches, so a concurrent reader may catch a
      partially cleared cache and no thread-safety is promised.
    * A year becomes visible in :attr:`built_years` only after its days are fully
      merged into the lookup dicts, so a reader never observes a half-built year
      (K-06). This is not a general thread-safety promise: the caches are plain
      dicts, no lock is taken, and concurrent builds are merely idempotent.
    """

    def __init__(self, tradition: TibetanTradition = TibetanTradition.PHUGPA) -> None:
        self._tradition = _check_tradition(tradition)
        self._years: dict[int, TibetanYear] = {}
        self._by_gregorian: dict[date, TibetanDate] = {}
        self._by_tibetan: dict[DayKey, TibetanDate] = {}
        self._months: dict[MonthKey, TibetanMonth] = {}

    @property
    def tradition(self) -> TibetanTradition:
        """The tradition this calendar answers in."""
        return self._tradition

    @tradition.setter
    def tradition(self, value: TibetanTradition) -> None:
        """Reassign the tradition, sequentially dropping the caches (K-05, D-17)."""
        value = _check_tradition(value)
        if value is self._tradition:
            return
        self._tradition = value
        self._years.clear()
        self._by_gregorian.clear()
        self._by_tibetan.clear()
        self._months.clear()

    @property
    def built_years(self) -> list[int]:
        """Gregorian years whose calendar is already built and indexed."""
        return sorted(self._years)

    def attested_range(self) -> list[int]:
        """Gregorian years this repository closed by an external comparison, ascending.

        The one public answer to «where does the external support end» (D-9, criterion К9).
        It is **not** a statement about the calendar: a year in the list means that at
        least one external line - ``caltib``, the Henning tables or ``@hnw/date-tibetan`` -
        was compared against our output for at least one Tibetan month or day whose
        Gregorian year it is. It is no promise that the whole year was verified either:
        the grid artifacts check one sampled year out of every twenty-five. Outside the
        list the calculation still answers, deterministically and without exception, but
        with no external backing - read that answer as «not cross-checked», not «correct».

        Where the answer comes from, and what each case means:

        * in the development tree the list is squeezed out of the provenance passports of
          the comparison artifacts, not copied into the source, so it stays true across a
          re-fixture run on its own;
        * in a built package there are no such artifacts, so the method reads the compact
          ``attested_manifest.json`` shipped next to it; that manifest is kept in sync with
          the artifacts, so a stale one is a red check;
        * if neither the artifacts nor the manifest are present, it raises
          :class:`FileNotFoundError` rather than returning an empty list, because an empty
          list would read as the claim «nothing is attested».

        Per line, with the character of each coverage, the coverage report prints the same
        measurement in more detail (development tree only: a wheel has no per-artifact
        breakdown to print).

        Independent of :attr:`tradition`: the artifacts compare both Phugpa and Tsurphu,
        and both fixtures of every exact line carry both.
        """
        return attested_years()

    def year_calendar(self, western_year: int) -> TibetanYear:
        """The full Tibetan calendar overlapping ``western_year`` (built once)."""
        _check_int(western_year, "western_year")
        if not MIN_GREGORIAN_YEAR <= western_year <= MAX_GREGORIAN_YEAR:
            raise ValueError(f"год {western_year} вне диапазона boncal: "
                             f"{MIN_GREGORIAN_YEAR}..{MAX_GREGORIAN_YEAR}")
        built = self._years.get(western_year)
        if built is None:
            built = tibetan_calendar_for_year(western_year, self.tradition)
            self._publish(built)
        return built

    def _publish(self, yc: TibetanYear) -> None:
        """Merge a freshly built year into the caches, then make the year visible.

        The lookup dicts are filled *before* ``_years`` learns the year (K-06):
        seeing the year in :attr:`built_years` therefore means its days are all
        present, and a reader can no longer catch a half-built year as before.
        """
        months: dict[MonthKey, TibetanMonth] = {}
        by_gregorian: dict[date, TibetanDate] = {}
        by_tibetan: dict[DayKey, TibetanDate] = {}
        for tm in yc.months:
            label_year: int | None = next((td.year for td in tm.days), None)
            if label_year is not None:
                months.setdefault((label_year, tm.number, tm.is_leap_month), tm)
            for td in tm.days:
                if td.gregorian is not None:
                    by_gregorian.setdefault(td.gregorian, td)
                    by_tibetan.setdefault(_day_key(td), td)
        for mkey, tm in months.items():
            self._months.setdefault(mkey, tm)
        for gkey, gtd in by_gregorian.items():
            self._by_gregorian.setdefault(gkey, gtd)
        for tkey, ttd in by_tibetan.items():
            self._by_tibetan.setdefault(tkey, ttd)
        self._years[yc.western_year] = yc

    def from_gregorian(self, g: date) -> TibetanDate:
        """The Tibetan day for a Gregorian date (never a skipped day)."""
        _check_date(g)
        # A Tibetan month can spill past its Gregorian year, hence the window.
        for candidate in _candidate_years(g.year):
            self.year_calendar(candidate)
            found = self._by_gregorian.get(g)
            if found is not None:
                return found
        raise ValueError(f"no Tibetan calendar day maps to {g.isoformat()}")

    def to_gregorian(self, t: TibetanDate) -> date:
        """The Gregorian date of a Tibetan day.

        Only ``year``, ``month``, ``day``, ``is_leap_month`` and ``is_leap_day``
        of ``t`` are read; the rest is looked up from the index.
        """
        if t.is_skipped:
            raise ValueError("skipped Tibetan day has no Gregorian date")
        key = _day_key(t)
        for candidate in _candidate_years(t.year):
            self.year_calendar(candidate)
            found = self._by_tibetan.get(key)
            if found is not None and found.gregorian is not None:
                return found.gregorian
        raise ValueError(
            f"Tibetan date {t.year}-{t.month}-{t.day} "
            f"(leap_month={t.is_leap_month}, leap_day={t.is_leap_day}) not found"
        )

    def month(self, year: int, month: int, leap: bool = False) -> TibetanMonth:
        """One Tibetan month by its label (``year`` is the Tibetan label year)."""
        _check_int(year, "year")
        _check_int(month, "month")
        if not isinstance(leap, bool):
            raise TypeError(f"leap must be a bool, got {leap!r}")
        for candidate in _candidate_years(year):
            self.year_calendar(candidate)
            found = self._months.get((year, month, leap))
            if found is not None:
                return found
        raise ValueError(f"no Tibetan month {year}-{month} (leap={leap})")

    def find_gregorian(
        self,
        year: int,
        month: int,
        day: int,
        *,
        leap_month: bool = False,
    ) -> tuple[date, ...]:
        """Gregorian date(s) matching a Tibetan label: 0 (skipped), 1 (normal) or 2 (duplicated).

        Unlike :meth:`to_gregorian`, callers pass the label directly without constructing a
        dummy :class:`TibetanDate`. Raises ``TypeError`` on non-``int`` coordinates (including
        ``bool``) or non-``bool`` ``leap_month``; raises ``ValueError`` when ``year`` is outside
        ``3..9997``, ``month`` is outside ``1..12``, ``day`` is outside ``1..30``, or the
        requested ``(year, month, leap_month)`` does not exist within the indexed ``3..9997``
        calendar range.
        """
        _check_int(year, "year")
        _check_int(month, "month")
        _check_int(day, "day")
        if not isinstance(leap_month, bool):
            raise TypeError(f"leap_month must be a bool, got {leap_month!r}")
        if not MIN_GREGORIAN_YEAR <= year <= MAX_GREGORIAN_YEAR:
            raise ValueError(
                f"год {year} вне диапазона boncal: "
                f"{MIN_GREGORIAN_YEAR}..{MAX_GREGORIAN_YEAR}"
            )
        if not 1 <= month <= 12:
            raise ValueError(f"month must be 1..12, got {month!r}")
        if not 1 <= day <= 30:
            raise ValueError(f"day must be 1..30, got {day!r}")
        tm = self.month(year, month, leap=leap_month)
        return tuple(
            td.gregorian
            for td in tm.days
            if td.day == day and not td.is_skipped and td.gregorian is not None
        )
