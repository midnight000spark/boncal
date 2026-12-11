"""Engine invariants and determinism."""

from datetime import date, datetime, timezone

import pytest

from boncal import (
    TibetanTradition,
    gregorian_to_tibetan,
    tibetan_calendar_for_year,
    tibetan_to_gregorian,
)
from boncal import engine as engine_module

# A short, fast sample — the pure-Python + Fraction engine is slow on long scans.
SAMPLE_DATES = [
    date(2026, 1, 1),
    date(2026, 2, 18),
    date(2026, 6, 15),
    date(2026, 12, 31),
    date(2027, 2, 7),
    date(2027, 7, 1),
]


@pytest.mark.parametrize("tradition", list(TibetanTradition))
@pytest.mark.parametrize("d", SAMPLE_DATES, ids=lambda d: d.isoformat())
def test_roundtrip(tradition: TibetanTradition, d: date) -> None:
    td = gregorian_to_tibetan(d, tradition)
    assert tibetan_to_gregorian(td, tradition) == d


@pytest.mark.parametrize("d", SAMPLE_DATES, ids=lambda d: d.isoformat())
def test_determinism(d: date) -> None:
    a = gregorian_to_tibetan(d)
    b = gregorian_to_tibetan(d)
    assert a == b


def test_lunar_day_in_range() -> None:
    td = gregorian_to_tibetan(date(2026, 6, 15))
    assert 1 <= td.day <= 30
    assert 1 <= td.month <= 12


def test_both_traditions_map_same_physical_day() -> None:
    # The same Gregorian date is one physical day, so its Julian Day is equal
    # in both traditions; the lunar day number may legitimately differ.
    d = date(2026, 6, 15)
    phugpa = gregorian_to_tibetan(d, TibetanTradition.PHUGPA)
    tsurphu = gregorian_to_tibetan(d, TibetanTradition.TSURPHU)
    assert phugpa.julian_day == tsurphu.julian_day


@pytest.mark.parametrize("wrong", ["phugpa", "tsurphu", None, 42, True],
                         ids=lambda v: repr(v))
def test_an_unknown_tradition_raises_instead_of_becoming_tsurphu(wrong: object) -> None:
    """Аудит 01.11, K-07: `_const` отвечал Цурпху на ЛЮБОЕ значение, кроме Пхугпы.

    Аннотация типа этого не держит: вызывающий, передавший имя традиции строкой,
    получал другой календарь молча. Теперь неверный тип - отказ на границе, а два
    члена перечисления остаются принятыми.
    """
    with pytest.raises(TypeError, match="TibetanTradition member"):
        gregorian_to_tibetan(date(2026, 6, 15), wrong)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="TibetanTradition member"):
        tibetan_calendar_for_year(2026, wrong)  # type: ignore[arg-type]


def test_every_tibetan_label_has_0_1_or_2_gregorian_dates() -> None:
    """P0-2/R-2: один тибетский ярлык -> 0, 1 или 2 гражданские даты, и все три случая есть.

    Пропуск даёт 0 (григорианской даты нет), обычный день - 1, удвоенная пара - 2. Тест-матрица
    строится по трём годам и проверяет И распределение (ни одного числа вне {0,1,2}), И
    невырожденность (каждое из 0/1/2 действительно наблюдено): «все в {0,1,2}» истинно и на
    пустом календаре, а «0/1/2-контракт» без наглядности ничего не заявляет.
    """
    for tradition in TibetanTradition:
        gregorian: dict[tuple[int, int, bool, int], set[date]] = {}
        for western_year in (2023, 2024, 2025):
            for month in tibetan_calendar_for_year(western_year, tradition).months:
                for td in month.days:
                    label = (td.year, td.month, td.is_leap_month, td.day)
                    bucket = gregorian.setdefault(label, set())
                    if td.gregorian is not None:
                        bucket.add(td.gregorian)
        counts = {len(bucket) for bucket in gregorian.values()}
        extra = sorted(counts - {0, 1, 2})
        assert not extra, f"{tradition}: ярлык с числом гражданских дат {extra} вне {{0, 1, 2}}"
        missing = sorted({0, 1, 2} - counts)
        assert not missing, f"{tradition}: случай {missing} не наблюдён - матрица вырождена"


# --- R-4 (волна 49): контракт `_month_instances` «индекс -> ярлык/флаг» -------------


def _month_index(year: int, month: int, c: engine_module._Constants) -> tuple[int, int]:
    """``(m_star, ix)`` по определению таблицы (Janson §5), а не по коду `_month_instances`.

    Здесь намеренно повторена **спецификация**, чтобы приватная функция наблюдалась
    независимо: до волны 49 её ловили только месячные сверки на полосах, и ломающая правка
    «индекс -> флаг вставки» была видна лишь через итог целого месяца.
    """
    m_star = 12 * (year - c.year0) + month - c.month0
    return m_star, (2 * m_star + c.beta_star) % 65


@pytest.mark.parametrize("tradition", list(TibetanTradition))
def test_the_month_index_covers_its_whole_cycle(tradition: TibetanTradition) -> None:
    """R-4: `ix` пробегает все 65 значений — границы 48/49 и 0/1 достижимы, а не «где-то есть».

    Без этого «граница покрыта» было бы непроверяемо: к границе ещё надо дойти.
    """
    c = engine_module._const(tradition)
    seen = {_month_index(y, m, c)[1] for y in range(2000, 2100) for m in range(1, 13)}
    assert seen == set(range(65)), f"{tradition}: не покрыто ix {sorted(set(range(65)) - seen)}"


@pytest.mark.parametrize("tradition", list(TibetanTradition))
def test_month_instances_follow_the_leap_index_and_the_n_rule(tradition: TibetanTradition) -> None:
    """R-4: `_month_instances` = «индекс -> ярлык/флаг»: две записи ровно при `ix in leap_ix`.

    Вставной месяц идёт первым ``(n, True)``, за ним парный ``(n + 1, False)``; у обычного —
    одна ``(n, False)``. Счётчик ``n`` не убывает месяц к месяцу: это односторонний ход
    времени, на нём стоит весь календарь.
    """
    c = engine_module._const(tradition)
    previous = None
    for year in range(2000, 2060):
        for month in range(1, 13):
            _m_star, ix = _month_index(year, month, c)
            got = engine_module._month_instances(year, month, c)
            if ix in c.leap_ix:
                assert len(got) == 2 and got[0][1] is True and got[1][1] is False, \
                    f"{tradition} {year}-{month}: ix={ix} должен быть вставным, а {got}"
                assert got[1][0] == got[0][0] + 1, f"{tradition} {year}-{month}: пара не парная"
            else:
                assert len(got) == 1 and got[0][1] is False, \
                    f"{tradition} {year}-{month}: ix={ix} не вставной, а {got}"
            last = got[-1][0]
            if previous is not None:
                assert last >= previous, f"{tradition}: счётчик n убывает на {year}-{month}"
            previous = last


@pytest.mark.parametrize("tradition,leap,near", [
    (TibetanTradition.PHUGPA, (48, 49), (47, 50)),
    (TibetanTradition.TSURPHU, (0, 1), (64, 2)),
])
def test_the_leap_boundary_indices_are_visible_by_name(
    tradition: TibetanTradition, leap: tuple[int, int], near: tuple[int, int],
) -> None:
    """R-4: граница домена названа: у Пхугпы вставные `ix` 48/49, у Цурпху — 0/1 (через срез 65).

    Соседние индексы обязаны быть **не** вставными: иначе «граница» описывала бы правило,
    сдвинутое на единицу, и разница между двумя пресетами была бы не на том месте.
    """
    c = engine_module._const(tradition)
    assert set(leap) == set(c.leap_ix), f"{tradition}: правило вставок переехало - {c.leap_ix}"

    def find(target: int) -> tuple[int, int]:
        for year in range(2000, 2100):
            for month in range(1, 13):
                if _month_index(year, month, c)[1] == target:
                    return year, month
        raise AssertionError(f"ix={target} не достижим на выборке - тест был бы вакуумным")

    for target in leap:
        y, m = find(target)
        assert len(engine_module._month_instances(y, m, c)) == 2, \
            f"{tradition}: ix={target} не вставной"
    for target in near:
        y, m = find(target)
        assert len(engine_module._month_instances(y, m, c)) == 1, \
            f"{tradition}: ix={target} вставной?"


def test_gregorian_to_tibetan_refuses_datetime() -> None:
    """D-7: low-level engine entry point refuses datetime and non-dates consistently."""
    for bad in (
        datetime(2026, 1, 19, 12, 0, tzinfo=timezone.utc),
        datetime(2026, 1, 19, 12, 0),
        None,
        "2026-01-19",
    ):
        with pytest.raises(TypeError, match="datetime"):
            gregorian_to_tibetan(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("tradition", list(TibetanTradition))
@pytest.mark.parametrize("year", [3, 1992, 2004, 2005, 2014, 2021, 2024, 2026, 2027, 9997])
def test_pruned_year_calendar_matches_full_three_year_scan(
    tradition: TibetanTradition, year: int,
) -> None:
    """Endpoint pruning in tibetan_calendar_for_year must match an unpruned scan exactly.

    Covers boundary years (3, 9997), duplicated-day year seams (2004), and exact endpoint
    equalities jdn_0 == year_end_jdn (2005) and jdn_30 == year_start_jdn (2014).
    """
    c = engine_module._const(tradition)
    expected: list[engine_module.TibetanMonth] = []
    for y in (year - 1, year, year + 1):
        for m in range(1, 13):
            for n, is_leap in engine_module._month_instances(y, m, c):
                tm = engine_module._build_month(y, m, n, is_leap, c)
                if any(td.gregorian is not None and td.gregorian.year == year for td in tm.days):
                    expected.append(tm)
    expected.sort(key=lambda tm: next(td.julian_day for td in tm.days if td.gregorian is not None))
    assert tibetan_calendar_for_year(year, tradition).months == tuple(expected)


def test_gregorian_to_tibetan_prunes_non_overlapping_months(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """gregorian_to_tibetan must skip non-overlapping months and preserve exact answers."""
    calls = 0
    real_build = engine_module._build_month

    def counted_build(*args: object, **kwargs: object) -> engine_module.TibetanMonth:
        nonlocal calls
        calls += 1
        return real_build(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(engine_module, "_build_month", counted_build)
    for tradition in TibetanTradition:
        for d in (
            date(3, 1, 1),
            date(1700, 9, 13),
            date(1847, 6, 13),
            date(2023, 1, 10),
            date(2023, 1, 11),
            date(2024, 7, 6),
            date(2024, 8, 5),
            date(2026, 2, 18),
            date(2026, 6, 15),
            date(9997, 12, 31),
        ):
            calls = 0
            got = gregorian_to_tibetan(d, tradition)
            assert calls <= 2, f"{tradition} {d}: built {calls} months instead of <= 2"
            # Verify exact agreement with unpruned scan
            c = engine_module._const(tradition)
            target = d.toordinal() + engine_module._JDN_GREGORIAN_OFFSET
            expected = None
            for y in (d.year - 1, d.year, d.year + 1):
                for m in range(1, 13):
                    for n, is_leap in engine_module._month_instances(y, m, c):
                        for td in real_build(y, m, n, is_leap, c).days:
                            if td.julian_day == target and not td.is_skipped:
                                expected = td
                                break
                        if expected is not None:
                            break
                    if expected is not None:
                        break
                if expected is not None:
                    break
            assert got == expected, (tradition, d, got, expected)
    with pytest.raises(ValueError, match="no Tibetan calendar day maps to"):
        gregorian_to_tibetan(date(1769, 12, 28), TibetanTradition.TSURPHU)
