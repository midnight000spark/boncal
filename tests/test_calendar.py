"""The façade must not change any answer, only serve it faster.

Equivalence with the module-level functions is the acceptance condition for the
indexing façade: the index is a cache, not a second implementation.
"""

from __future__ import annotations

import threading
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta, timezone

import pytest

from boncal import (
    Calendar,
    TibetanDate,
    TibetanMonth,
    TibetanTradition,
    TibetanYear,
    gregorian_to_tibetan,
    tibetan_to_gregorian,
)


def _days_of(year: int) -> list[date]:
    first = date(year, 1, 1)
    return [first + timedelta(days=i)
            for i in range((date(year + 1, 1, 1) - first).days)]


@pytest.mark.parametrize("tradition", list(TibetanTradition))
def test_facade_matches_module_on_sampled_days(tradition: TibetanTradition) -> None:
    cal = Calendar(tradition)
    for d in _days_of(2026)[::9]:
        assert cal.from_gregorian(d) == gregorian_to_tibetan(d, tradition), d


def test_facade_dense_roundtrip_over_whole_year() -> None:
    cal = Calendar()
    for d in _days_of(2024):  # a leap year, for good measure
        assert cal.to_gregorian(cal.from_gregorian(d)) == d


def test_year_is_built_once_for_repeated_lookups() -> None:
    """Proves the point of the index: 200 lookups inside one Gregorian year must
    not rebuild neighbouring years."""
    cal = Calendar()
    for d in _days_of(2026)[::2]:
        cal.from_gregorian(d)
    assert cal.built_years == [2026]


def test_month_matches_the_built_year_calendar() -> None:
    """2024 and 2027 are included because they carry a leap month (label 2024 m6,
    label 2027 m2); 2026 does not, so a leap month is really exercised here."""
    cal = Calendar()
    leap_seen = 0
    for western_year in (2024, 2026, 2027):
        for tm in cal.year_calendar(western_year).months:
            label_year = tm.days[0].year
            got = cal.month(label_year, tm.number, tm.is_leap_month)
            # Equality, not identity: the same month is reachable from two
            # neighbouring year windows, and the index keeps the first build.
            assert got.days == tm.days, f"month {label_year}-{tm.number} differs from the built one"
            leap_seen += tm.is_leap_month
    assert leap_seen, "no leap month in the sample"


def test_regular_and_leap_month_of_same_number_differ() -> None:
    """The label (2024, 6) exists twice — as the leap month and as the regular one."""
    cal = Calendar()
    cal.year_calendar(2024)
    leap = cal.month(2024, 6, leap=True)
    regular = cal.month(2024, 6, leap=False)
    assert leap is not regular
    assert leap.days[0].gregorian < regular.days[0].gregorian  # type: ignore[operator]


def test_tibetan_to_gregorian_matches_module_including_leap_days() -> None:
    cal = Calendar()
    checked = 0
    for d in _days_of(2026):
        td = cal.from_gregorian(d)
        if td.is_leap_day or td.is_leap_month:
            assert cal.to_gregorian(td) == tibetan_to_gregorian(td) == d
            checked += 1
    assert checked, "no duplicated day or leap month in 2026 - sample too narrow"


def test_skipped_day_has_no_gregorian_date_in_either_api() -> None:
    cal = Calendar()
    skipped = [td for tm in cal.year_calendar(2026).months for td in tm.days if td.is_skipped]
    assert skipped, "no skipped lunar day in 2026"
    for td in skipped[:3]:
        # The message is pinned on purpose: a skipped day must be reported as
        # skipped, not as "not found" - otherwise removing the guard in the
        # façade changes nothing observable and the guard is unattestable.
        with pytest.raises(ValueError, match="skipped"):
            cal.to_gregorian(td)
        with pytest.raises(ValueError, match="skipped"):
            tibetan_to_gregorian(td)


def test_instances_do_not_share_state() -> None:
    """No global cache: a Tsurphu instance must not contaminate a Phugpa one.

    01.02.2024 is one of the 539 days in 2024-2028 where the traditions disagree
    (Phugpa lunar day 22, Tsurphu 21), so an answer is only right per instance.
    """
    d = date(2024, 2, 1)
    tsurphu = Calendar(TibetanTradition.TSURPHU)
    phugpa = Calendar(TibetanTradition.PHUGPA)
    assert tsurphu.from_gregorian(d).day != phugpa.from_gregorian(d).day
    assert phugpa.from_gregorian(d) == gregorian_to_tibetan(d, TibetanTradition.PHUGPA)
    assert tsurphu.from_gregorian(d) == gregorian_to_tibetan(d, TibetanTradition.TSURPHU)
    assert tsurphu.built_years == phugpa.built_years == [2024]


#: границы измерены прогоном 22.09, а не выбраны: `year_calendar(2)` и `year_calendar(9998)`
#: валятся чужим `ValueError` из `datetime` внутри `_build_month` (engine.py:253), потому
#: что движок строит целые месяцы вокруг окна и на этих краях просит дату за пределами
#: пролептического григорианского календаря `date`
SUPPORTED_RANGE = range(3, 9998)


@pytest.mark.parametrize("year", [1, 2, 0, -5, 9998, 9999, 10000])
def test_years_outside_the_supported_range_answer_with_our_own_words(year: int) -> None:
    """T40: «год вне диапазона» обязан называть себя сам, а не одалживать текст у stdlib.

    Тип ошибки остаётся `ValueError` (новая публичная ошибка - это К9, и её решает
    владелец), но формулировка наша: в ней есть число, которое запросили, и диапазон,
    который библиотека действительно умеет.
    """
    cal = Calendar(TibetanTradition.PHUGPA)
    with pytest.raises(ValueError) as excinfo:
        cal.year_calendar(year)
    message = str(excinfo.value)
    assert str(year) in message, f"в ответе нет названного года: {message}"
    assert "ordinal must be" not in message and "is out of range" not in message, (
        f"это чужой текст стандартной библиотеки, а не наш: {message}")
    assert f"{SUPPORTED_RANGE.start}" in message and f"{SUPPORTED_RANGE.stop - 1}" in message, (
        f"в ответе нет диапазона: {message}")


@pytest.mark.parametrize("year", [3, 4, 9996, 9997])
def test_the_edges_of_the_supported_range_still_compute(year: int) -> None:
    assert Calendar(TibetanTradition.PHUGPA).year_calendar(year).western_year == year


def test_the_same_range_applies_to_a_tibetan_month_lookup() -> None:
    """`month()` строит соседние годы - за границей он обязан ответить так же, а не
    «месяца нет» и не чужим `ValueError`."""
    cal = Calendar(TibetanTradition.TSURPHU)
    with pytest.raises(ValueError, match="вне диапазона"):
        cal.month(2, 1)


def test_the_seam_day_is_claimed_by_two_months_and_named_by_the_first() -> None:
    """День стыка (P-5) — не опечатка в гиде, а контракт façade: его носят два месяца,
    и `from_gregorian` отвечает тем из них, что напечатан первым.

    До этого дня разницу между «первая запись выигрывает» и «последняя выигрывает»
    в `_index` не замечал ни один тест (мутант был INDIFFERENT). Теперь замечает:
    аттестация переехала в REQUIRED (T42b, docs/user-guide.md §5).
    """
    seam = date(1700, 9, 13)
    cal = Calendar(TibetanTradition.TSURPHU)
    label = cal.from_gregorian(seam)
    assert (label.year, label.month, label.day) == (1700, 7, 30), (
        f"день стыка назван не тем месяцем: {label}")
    owners = [tm.number for tm in cal.year_calendar(1700).months
              if any(td.gregorian == seam for td in tm.days)]
    assert owners == [7, 8], f"этот день носят не два месяца: {owners}"
    # и ровно один такой день на год: иначе «стык» — не редкость, а норма атрибуции
    whole = [d for d in _days_of(1700)
             if len([tm for tm in cal.year_calendar(1700).months
                     if any(td.gregorian == d for td in tm.days)]) > 1]
    assert whole == [seam], f"дней, которые носят два месяца, не один: {whole}"


#: Все исторические стыки, где один гражданский день носят два месяца.
#: Измерено 05.11.2026 сплошным проходом `Calendar.year_calendar` по 1200-2350 обеими
#: традициями (всего 10). Порядок внутри года - календарный; при публикации закрепляется
#: первая запись (конвенция владельца 05.10.2026).
HISTORICAL_SEAMS: dict[TibetanTradition, tuple[str, ...]] = {
    TibetanTradition.PHUGPA: ("1412-01-23", "1847-06-13", "2099-10-14", "2212-06-30"),
    TibetanTradition.TSURPHU: ("1374-09-15", "1400-10-27", "1700-09-13",
                              "1786-03-30", "1796-07-05", "2214-08-07"),
}


@pytest.mark.parametrize("tradition", list(TibetanTradition))
def test_every_historical_seam_is_named_by_its_first_month(tradition: TibetanTradition) -> None:
    """K-02/D-13: `from_gregorian` на стыке отвечает **первым** из двух месяцев.

    На стыке день принадлежит двум месяцам; прежний неявный `setdefault` выбирал первый,
    но ничто, кроме одного дня 1700-09-13, этого не удерживало. Здесь конвенция
    закреплена на всём измеренном множестве и на обеих традициях: ответ обязан совпасть
    с днём первого по порядку владельца - «последний выигрывает» покраснеет.
    """
    cal = Calendar(tradition)
    for iso in HISTORICAL_SEAMS[tradition]:
        seam = date.fromisoformat(iso)
        months = cal.year_calendar(seam.year).months
        owners = [tm for tm in months if any(td.gregorian == seam for td in tm.days)]
        assert len(owners) == 2, f"{tradition.name} {iso}: владельцев {len(owners)}"
        first_day = next(td for td in owners[0].days if td.gregorian == seam)
        answer = cal.from_gregorian(seam)
        assert answer == first_day, (
            f"{tradition.name} {iso}: ответ {answer} - не день первого владельца {first_day}")


#: K-01/D-12: четыре Tsurphu-дня, у которых нет тибетской метки (соседи - 30-е и 1-е).
NO_MAP_TSURPHU = ("1287-05-21", "1315-08-09", "1769-12-28", "2252-06-08")


@pytest.mark.parametrize("iso", NO_MAP_TSURPHU)
def test_a_missing_civil_day_fails_closed(iso: str) -> None:
    """K-01/D-12: день без метки -> `ValueError`, а не подстановка соседней даты."""
    cal = Calendar(TibetanTradition.TSURPHU)
    g = date.fromisoformat(iso)
    with pytest.raises(ValueError, match="no Tibetan calendar day maps to"):
        cal.from_gregorian(g)
    before = cal.from_gregorian(g - timedelta(days=1))
    after = cal.from_gregorian(g + timedelta(days=1))
    assert (before.day, after.day) == (30, 1), (before, after)


def test_a_returned_day_cannot_be_mutated_into_the_index() -> None:
    """K-04: индекс отдаёт тот же объект, что хранит; writable-поле портило ответ.

    Воспроизведение до фикса: `td.day = 99` меняло ответ повторного запроса.
    """
    cal = Calendar()
    td = cal.from_gregorian(date(2024, 2, 1))
    with pytest.raises(FrozenInstanceError):
        td.day = 99  # type: ignore[misc]
    assert cal.from_gregorian(date(2024, 2, 1)).day == td.day == 22


def test_a_returned_month_cannot_be_mutated_into_the_index() -> None:
    """K-04 (глубокая часть): `TibetanMonth.days` — неизменяемая последовательность.

    AMENDMENT волны 49 к D-16. До него поле было `list`, и `frozen=True` закрывал
    поля, но не контейнер под ними: `cal.month(2024, 1).days.clear()` меняло ответ
    повторного `month()` (воспроизведение 06.11.2026). Страж краснеет, если `days`
    снова станет изменяемым.
    """
    cal = Calendar()
    tm = cal.month(2024, 1)
    assert isinstance(tm.days, tuple), f"days не tuple, а {type(tm.days).__name__}"
    before = tuple(tm.days)
    with pytest.raises(TypeError):
        tm.days[0] = tm.days[-1]  # type: ignore[index]
    with pytest.raises(AttributeError):
        tm.days.append(tm.days[0])  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        tm.days.clear()  # type: ignore[attr-defined]
    assert cal.month(2024, 1) is tm, "повторный month() перестал возвращать тот же объект"
    assert cal.month(2024, 1).days == before, "содержимое месяца изменилось"


def test_a_returned_year_cannot_be_mutated_into_the_index() -> None:
    """K-04 (глубокая часть): `TibetanYear.months` — неизменяемая последовательность."""
    cal = Calendar(TibetanTradition.TSURPHU)
    yc = cal.year_calendar(2024)
    assert isinstance(yc.months, tuple), f"months не tuple, а {type(yc.months).__name__}"
    before = tuple(yc.months)
    with pytest.raises(TypeError):
        yc.months[0] = yc.months[-1]  # type: ignore[index]
    with pytest.raises(AttributeError):
        yc.months.clear()  # type: ignore[attr-defined]
    assert cal.year_calendar(2024) is yc
    assert cal.year_calendar(2024).months == before


def test_a_mutable_sequence_passed_to_the_constructor_is_copied() -> None:
    """D-16 (волна 49): сохранённая ссылка на вход конструктора не ручка на объект.

    Требование владельца: «при прямом конструировании объектов с изменяемыми входными
    коллекциями нужно исключить возможность последующей мутации через сохранённую
    ссылку». Конструктор принимает любой iterable и копирует его в `tuple`, поэтому
    `clear()`/`append()` на исходном списке объект не меняют.
    """
    cal = Calendar()
    month = cal.month(2024, 1)
    days_source: list[TibetanDate] = list(month.days)
    made = TibetanMonth(1, False, days_source)
    days_source.clear()
    days_source.append(month.days[0])
    assert made.days == month.days, "исходный список остался ручкой на месяц"

    months_source: list[TibetanMonth] = [month]
    year = TibetanYear(2024, TibetanTradition.PHUGPA, months_source)
    months_source.clear()
    assert year.months == (month,), "исходный список остался ручкой на год"


def test_reassigning_tradition_drops_the_cache() -> None:
    """K-05: смена традиции после индексации не смешивает Phugpa и Tsurphu."""
    d = date(2024, 2, 1)
    cal = Calendar(TibetanTradition.PHUGPA)
    assert cal.from_gregorian(d).day == 22
    cal.tradition = TibetanTradition.TSURPHU
    assert cal.tradition is TibetanTradition.TSURPHU
    assert cal.from_gregorian(d).day == 21


def test_switching_tradition_leaves_a_visible_half_cleared_state(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """D-17 (волна 49): сброс четырёх кэшей — **последовательность**, и её середина наблюдаема.

    Объявленная политика честно называет границу: между `.clear()` конкурирующий читатель может
    застать кэш частично очищенным, поэтому общего thread-safety у `Calendar` нет. Здесь это не
    фраза из докстринга, а измеренный факт: точка наблюдения ставится на `_months.clear()` — к
    этому моменту три кэша уже пусты, а `_months` ещё полон. Посадка — «сброс стал атомарным»
    (новые словари с одной подменой ссылки): тогда точки наблюдения не будет, и тест обязан
    покраснеть, заставляя переписать D-17 в гарантию, а не оставить старую формулировку молча.
    """
    cal = Calendar()
    cal.year_calendar(2024)
    seen: list[tuple[dict, dict, dict, dict]] = []

    class _ObservedMonths(dict):
        def clear(self) -> None:
            seen.append((dict(cal._years), dict(cal._by_gregorian),
                         dict(cal._by_tibetan), dict(self)))
            super().clear()

    monkeypatch.setattr(cal, "_months", _ObservedMonths(cal._months))
    cal.tradition = TibetanTradition.TSURPHU

    assert seen, "сброс прошёл мимо `_months.clear()` - точка наблюдения потеряна"
    years, by_gregorian, by_tibetan, months = seen[0]
    assert not years and not by_gregorian and not by_tibetan, \
        "к моменту сброса `_months` три других кэша ещё не пусты - порядок изменился"
    assert months, "к моменту сброса `_months` уже пуст - состояние не частичное, сброс атомарен"


def test_invalid_tradition_is_refused_at_assignment() -> None:
    cal = Calendar()
    with pytest.raises(TypeError, match="must be a TibetanTradition member"):
        cal.tradition = "phugpa"  # type: ignore[assignment]


def test_a_year_is_visible_only_after_its_days_are_indexed(monkeypatch: pytest.MonkeyPatch) -> None:
    """K-06: год публикуется в `_years` последним - половину года не увидеть.

    Точка наблюдения - ВНУТРИ `_publish`, на последнем слиянии (`_by_tibetan`): дни уже
    в индексе, а `_years` ещё пуст. Пауза перед вызовом тела окна не показывает - в ней
    `_publish` ещё не начался, и «год записан» неотличимо от «год записан первым», так что
    страж не мог покраснеть ни на одном мутанте порядка (нашло ревью R2, 06.11.2026).
    """
    cal = Calendar()
    gate = threading.Event()
    release = threading.Event()
    inner_setdefault = dict.setdefault
    fired = False

    class _LastMerge(dict):
        """Первый `setdefault` последнего слияния останавливает поток: индекс ещё растёт."""

        def setdefault(self, key, default=None):
            nonlocal fired
            if not fired:
                fired = True
                gate.set()
                release.wait(5)
            return inner_setdefault(self, key, default)

    monkeypatch.setattr(cal, "_by_tibetan", _LastMerge())
    worker = threading.Thread(target=lambda: cal.year_calendar(2024))
    worker.start()
    assert gate.wait(10), "год не дошёл до слияния дней в индекс"
    assert cal._years.get(2024) is None, "год виден до слияния дней в индекс"
    release.set()
    worker.join(10)
    assert cal._years.get(2024) is not None, "год так и не опубликован"
    indexed = sum(1 for td in cal._by_gregorian.values()
                  if td.gregorian is not None and td.gregorian.year == 2024)
    assert indexed > 300, f"индекс года неполон: {indexed}"



def test_a_duplicated_label_is_disambiguated_by_is_leap_day() -> None:
    """P0-2/R-2 (b): у сдвоенного ярлыка две гражданские даты, и их различает `is_leap_day`.

    Объявленная политика обратного преобразования: ярлык `(год, месяц, день, leap_month)` без
    флага дня описывает **пару**. `from_gregorian` возвращает ровно тот день, которому дата
    принадлежит, а `to_gregorian` различает членов пары полем `is_leap_day` (первый из пары,
    вставной, идёт с `True`). Молчаливой «догадки» ни в одну сторону нет.
    """
    cal = Calendar()
    first = cal.from_gregorian(date(2023, 1, 10))
    second = cal.from_gregorian(date(2023, 1, 11))
    assert (first.year, first.month, first.day, first.is_leap_month) == \
        (second.year, second.month, second.day, second.is_leap_month), \
        "ярлыки разошлись - посадка больше не про сдвоенный день"
    assert first.is_leap_day is True and second.is_leap_day is False
    assert cal.to_gregorian(first) == date(2023, 1, 10)
    assert cal.to_gregorian(second) == date(2023, 1, 11)


def test_to_gregorian_refuses_a_label_that_is_not_in_the_calendar() -> None:
    """P0-2/R-2 (b): API не «догадывается» - неизвестный ярлык это `ValueError`, не дата.

    Проверяются оба отказа объявленной политики: ярлык, которого в календаре нет, и пропущенный
    день (у него григорианской даты нет по определению).
    """
    cal = Calendar()
    unknown = TibetanDate(2022, 11, False, 31, False, False, None, 0)  # лунного дня 31 не бывает
    with pytest.raises(ValueError, match="not found"):
        cal.to_gregorian(unknown)
    skipped = TibetanDate(2022, 11, False, 4, False, True, None, 0)    # 4-й день пропущен
    with pytest.raises(ValueError, match="skipped"):
        cal.to_gregorian(skipped)


def test_year_calendar_month_count_is_variable() -> None:
    """P0-2: ``year_calendar`` returns every month overlapping the year - the count varies.

    2026 yields 13 entries, but 2024 yields 14 (it contains an intercalary month). A fixed
    "13 months" promise would be false on 2024; both lengths are the contract, not one
    year's example.
    """
    cal = Calendar()
    assert len(cal.year_calendar(2026).months) == 13
    months_2024 = cal.year_calendar(2024).months
    assert len(months_2024) == 14
    assert sum(1 for month in months_2024 if month.is_leap_month) == 1


def test_from_gregorian_refuses_datetime() -> None:
    """D-7: calendar API accepts plain date only, never datetime or non-dates."""
    for bad in (
        datetime(2026, 1, 19, 12, 0, tzinfo=timezone.utc),
        datetime(2026, 1, 19, 12, 0),
        None,
        "2026-01-19",
        2026,
    ):
        with pytest.raises(TypeError, match="datetime"):
            Calendar().from_gregorian(bad)  # type: ignore[arg-type]


def test_boundary_month_queries_do_not_probe_outside_supported_years() -> None:
    """Boundary years 3 and 9997 must clip candidate lookups to 3..9997 on both edges."""
    cal = Calendar()
    assert cal.month(3, 12).number == 12
    assert cal.month(9997, 1).number == 1
    # Miss on the lower edge must NOT probe year 2 (would raise "год 2 вне диапазона").
    with pytest.raises(ValueError, match="no Tibetan month 3-1"):
        cal.month(3, 1, leap=True)
    with pytest.raises(ValueError, match="not found"):
        cal.to_gregorian(TibetanDate(3, 1, False, 31, False, False, None, 0))
    # Miss on the upper edge must NOT probe year 9998 (would raise "год 9998 вне диапазона").
    with pytest.raises(ValueError, match="no Tibetan month 9997-12"):
        cal.month(9997, 12)


def test_find_gregorian_returns_zero_one_or_two_dates() -> None:
    """find_gregorian returns () for skipped, (d,) for normal, (d1, d2) for duplicated."""
    cal = Calendar()
    assert cal.find_gregorian(2026, 1, 1) == (date(2026, 2, 18),)
    assert cal.find_gregorian(2026, 1, 7) == ()  # skipped lunar day 7
    assert cal.find_gregorian(2022, 11, 19) == (date(2023, 1, 10), date(2023, 1, 11))
    # Leap month 6 of 2024 vs regular month 6 of 2024 (Phugpa), and 2024 leap month 12 (Tsurphu)
    leap_d = cal.find_gregorian(2024, 6, 1, leap_month=True)
    reg_d = cal.find_gregorian(2024, 6, 1, leap_month=False)
    assert len(leap_d) == 1 and len(reg_d) == 1 and leap_d[0] < reg_d[0]
    assert leap_d == (date(2024, 7, 6),)
    ts = Calendar(TibetanTradition.TSURPHU)
    ts_leap = ts.find_gregorian(2024, 12, 1, leap_month=True)
    ts_reg = ts.find_gregorian(2024, 12, 1, leap_month=False)
    assert len(ts_leap) == 1 and len(ts_reg) == 1 and ts_leap[0] < ts_reg[0]
    # Boundary years 3 and 9997 work without probing outside 3..9997
    assert len(cal.find_gregorian(3, 12, 15)) >= 1
    assert len(cal.find_gregorian(9997, 1, 15)) >= 1


def test_find_gregorian_validates_types_bounds_and_missing_leap_month() -> None:
    cal = Calendar()
    with pytest.raises(ValueError, match="no Tibetan month 2026-1"):
        cal.find_gregorian(2026, 1, 1, leap_month=True)
    # Boundary misses must NOT probe years 2 or 9998
    with pytest.raises(ValueError, match="no Tibetan month 3-1"):
        cal.find_gregorian(3, 1, 1, leap_month=True)
    with pytest.raises(ValueError, match="no Tibetan month 9997-12"):
        cal.find_gregorian(9997, 12, 15)
    for bad_year in (2, 9998):
        with pytest.raises(ValueError, match="3\\.\\.9997"):
            cal.find_gregorian(bad_year, 1, 1)
    for bad_month in (0, 13):
        with pytest.raises(ValueError, match="1\\.\\.12"):
            cal.find_gregorian(2026, bad_month, 1)
    for bad_day in (0, 31):
        with pytest.raises(ValueError, match="1\\.\\.30"):
            cal.find_gregorian(2026, 1, bad_day)
    with pytest.raises(TypeError, match="must be an int"):
        cal.find_gregorian(True, 1, 1)
    with pytest.raises(TypeError, match="must be an int"):
        cal.find_gregorian(2026, 1.0, 1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be an int"):
        cal.find_gregorian(2026, 1, False)
    with pytest.raises(TypeError, match="must be an int"):
        cal.find_gregorian(None, 1, 1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be an int"):
        cal.find_gregorian("2026", 1, 1)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="leap_month"):
        cal.find_gregorian(2026, 1, 1, leap_month=1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        cal.find_gregorian(2026, 1, 1, False)  # type: ignore[call-arg]


def test_year_calendar_and_month_validate_int_and_bool_types() -> None:
    """year_calendar() and month() reject bool/float/non-int and non-bool leap with TypeError."""
    cal = Calendar()
    for bad_year in (True, False, 2026.5, "2026", None):
        with pytest.raises(TypeError, match="must be an int"):
            cal.year_calendar(bad_year)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            cal.month(bad_year, 1)  # type: ignore[arg-type]
    for bad_month in (True, False, 1.0, "1", None):
        with pytest.raises(TypeError, match="must be an int"):
            cal.month(2026, bad_month)  # type: ignore[arg-type]
    for bad_leap in (1, 0, "true", None):
        with pytest.raises(TypeError, match="leap must be a bool"):
            cal.month(2026, 1, leap=bad_leap)  # type: ignore[arg-type]
