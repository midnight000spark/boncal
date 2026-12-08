"""The Bön layer may only say what a source says, and must flag what it doesn't.

These tests pin three things: the confirmed part really matches the engine, the
hypothesis part cannot be reached by accident, and a *disagreement between two
Bön institutions* survives in the data instead of being merged away.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from boncal import Calendar, TibetanTradition, gregorian_to_tibetan
from boncal.bon import (
    ANNUAL_CYCLE,
    BON_BIRTH_YEAR_BC,
    BON_DEFAULT,
    BON_YEAR_NAMES,
    BON_YEAR_START_HORDA_MONTH,
    DERIVED_ZZ_LOSAR_DATES,
    FPYB_GANACHAKRA_DAYS,
    FPYB_KEY,
    GSHEN_LO_IN_HUMAN_YEARS,
    MONTH_ANIMAL_FIRST,
    NINEWAYS_AUSPICIOUS_DAYS,
    NINEWAYS_MAIN_FOUR,
    OBSERVANCES,
    PUBLISHED_ANNIVERSARIES,
    PUBLISHED_POSITION_ANCHORS,
    PUBLISHED_ZZ_LOSAR_DATES,
    SHEN_NUMBERING_STATUS,
    ZZ_LOSAR_SOURCE_NOISE,
    BonCalendar,
    BonConfig,
    PositionAnchor,
    RuleStatus,
    UnconfirmedRuleError,
    anchor_position,
    anniversary,
    annual_cycle,
    bon_year,
    month_name,
    month_naming_status,
    observances,
    shen_month,
    year_name,
    zhang_zhung_losar,
)
from boncal.engine import TibetanTradition as T


@pytest.mark.parametrize("bon_year_number,losar", sorted(PUBLISHED_ZZ_LOSAR_DATES.items()))
def test_published_zz_losar_opens_the_12th_horda_month(bon_year_number: int, losar: date) -> None:
    td = gregorian_to_tibetan(losar, T.PHUGPA)
    assert td.month == BON_YEAR_START_HORDA_MONTH, (
        f"Bön year {bon_year_number}: published Losar {losar} is in Horda {td.month}"
    )


@pytest.mark.parametrize("bon_year_number,losar", sorted(PUBLISHED_ZZ_LOSAR_DATES.items()))
def test_bon_year_switches_at_the_12th_month(bon_year_number: int, losar: date) -> None:
    assert bon_year(losar) == bon_year_number
    # the day before the New Year still belongs to the previous Bön year
    from datetime import timedelta

    assert bon_year(losar - timedelta(days=1)) == bon_year_number - 1


def test_losar_is_the_first_calendar_day_not_blindly_lunar_day_1() -> None:
    """2021 is the one year where the 1st lunar day of month 12 is skipped: the
    month opens on lunar day 2, which is FPYB's published 14.01.2021. A naive
    'lunar day 1' reading lands on 13.01, which is still month 11."""
    naive_side, published, _note = ZZ_LOSAR_SOURCE_NOISE[2021]
    assert gregorian_to_tibetan(naive_side, T.PHUGPA).month == 11, "13.01 moved out of month 11"
    assert gregorian_to_tibetan(published, T.PHUGPA).day == 2, "2021 stopped being a skipped day 1"
    assert zhang_zhung_losar(2021) == published


@pytest.mark.parametrize("bon_year_number,losar", sorted(PUBLISHED_ZZ_LOSAR_DATES.items()))
def test_computed_losar_reproduces_every_published_date(bon_year_number: int, losar: date) -> None:
    assert zhang_zhung_losar(bon_year_number) == losar


def test_shen_numbering_is_inaccessible_without_opt_in() -> None:
    assert SHEN_NUMBERING_STATUS.value == "hypothesis"
    with pytest.raises(UnconfirmedRuleError):
        shen_month(8)
    with pytest.raises(UnconfirmedRuleError):
        shen_month(8, accept_unconfirmed=False)
    assert shen_month(8, accept_unconfirmed=True) == 9      # the published datapoint
    assert shen_month(12, accept_unconfirmed=True) == 1     # the wrap


def test_leap_month_shen_collision_is_visible_in_the_data() -> None:
    """A doubled Horda month 2 makes two different months 'Shen 3'. Nobody may
    'fix' this silently - it is an open research question and needs a source."""
    cal = Calendar(TibetanTradition.PHUGPA)
    year_calendar = cal.year_calendar(2027)
    instances = [tm for tm in year_calendar.months
                 if tm.number == 2 and tm.days and tm.days[0].year == 2027]
    leap = [tm for tm in instances if tm.is_leap_month]
    regular = [tm for tm in instances if not tm.is_leap_month]
    assert len(leap) == 1 and len(regular) == 1, "2027 no longer has both month-2 instances"
    assert leap[0].days[0].gregorian < regular[0].days[0].gregorian  # type: ignore[operator]

    # the rule sees only the month number, so both land on the same Shen number
    numbers = {shen_month(tm.number, accept_unconfirmed=True) for tm in (leap[0], regular[0])}
    assert numbers == {3}, f"doubled-month Shen collision changed shape: {numbers}"


def test_two_institutions_keep_two_different_day_sets() -> None:
    assert NINEWAYS_MAIN_FOUR == tuple(d for d in NINEWAYS_AUSPICIOUS_DAYS if d in (8, 15, 22, 30))
    assert 15 in FPYB_GANACHAKRA_DAYS and 30 in FPYB_GANACHAKRA_DAYS
    # the 10th is published by Nine Ways and absent from FPYB's set: a real dispute
    tenth = observances(10)
    assert tenth and tenth[0].status.value == "disputed"
    assert 10 not in FPYB_GANACHAKRA_DAYS


def test_no_dakini_day_was_imported() -> None:
    """Bön sources do not publish a 25th-day observance; Buddhist calendars do."""
    assert observances(25) == ()
    assert 25 not in NINEWAYS_AUSPICIOUS_DAYS


def test_phugpa_month_names_come_from_the_table() -> None:
    assert month_name(11)[2] == "tiger"          # Janson Table 4
    assert month_name(12)[2] == "rabbit"
    assert month_name(1) == ("mchu", "Māgha", "dragon")
    assert month_naming_status("phugpa").value == "confirmed"


def test_bon_animal_alignment_starts_on_the_12th() -> None:
    assert month_name(12, "bon")[2] == "tiger"   # Dondrub Dorje Tulku, verbatim claim
    assert month_name(11, "bon")[2] == "ox"
    # ...but the twelve-name sequence around it is our extrapolation, and says so
    assert month_naming_status("bon").value == "hypothesis"


def test_observance_days_are_exactly_the_cited_ones() -> None:
    """The days the code answers on must equal the days the sources state - no more."""
    documented = set(NINEWAYS_AUSPICIOUS_DAYS) | {10}
    in_code = {obs.lunar_day for obs in OBSERVANCES}
    assert in_code == documented, (
        f"лишние: {sorted(in_code - documented)}, потерянные: {sorted(documented - in_code)}")
    for day in sorted(documented):
        assert observances(day), f"day {day} is cited but answers empty"
    for obs in OBSERVANCES:
        assert obs.source.url.startswith("http") and obs.practice.strip()


def test_unsourced_year_names_stay_empty() -> None:
    assert year_name(1995) is None
    assert year_name(2026) is not None


# ---------- the data the preset carries, and nothing beyond it ----------


def test_annual_cycle_carries_exactly_the_published_positions() -> None:
    """22 dated rows of the Key's annual list + 2 Nine Ways rows; its two "each month"
    rows are monthly and live in OBSERVANCES, so the 24 rows split 22+2+20."""
    key_rows = [a for a in ANNUAL_CYCLE if a.source is FPYB_KEY]
    assert len(key_rows) == 22 and len(ANNUAL_CYCLE) == 24
    assert [a.horda_month for a in ANNUAL_CYCLE if not a.lunar_days] == [3, 9]
    for a in ANNUAL_CYCLE:
        assert 1 <= a.horda_month <= 12 and a.title.strip() and a.quote.strip()
        assert a.source.url.startswith("http"), a.title
        assert a.lunar_days == tuple(sorted(set(a.lunar_days))), a.title
        assert all(1 <= d <= 30 for d in a.lunar_days), a.title


def test_annual_cycle_wrapper_hands_out_the_data_and_filters_it() -> None:
    """Wrapper contract: without an argument returns all records; with a month filters
    strictly to that Horda month; a month without published records returns empty tuple."""
    assert annual_cycle() == ANNUAL_CYCLE
    third = annual_cycle(3)
    assert third == tuple(a for a in ANNUAL_CYCLE if a.horda_month == 3) and len(third) == 1
    assert annual_cycle(2) == ()


def test_annual_cycle_rejects_months_outside_the_year() -> None:
    with pytest.raises(ValueError, match="1\\.\\.12"):
        annual_cycle(0)
    with pytest.raises(ValueError, match="1\\.\\.12"):
        annual_cycle(13)


def test_every_published_anchor_lands_where_the_publisher_says() -> None:
    """A quote cannot be checked, a date can: each anchor is a published Gregorian
    date that the engine must put inside the position the publisher names."""
    cal = Calendar(TibetanTradition.PHUGPA)
    assert len(PUBLISHED_POSITION_ANCHORS) == 16
    for a in PUBLISHED_POSITION_ANCHORS:
        month, day = anchor_position(a, cal)
        assert month == a.horda_month, f"{a.note}: {a.gregorian} вне месяца {a.horda_month}"
        assert not a.lunar_days or day in a.lunar_days, f"{a.note}: движок даёт {month}/{day}"


def test_the_2023_anchor_is_sensitive_to_a_skipped_lunar_day() -> None:
    """Why one anchor beats a paragraph of quotes: month 1 of 2023 skips its 3rd
    lunar day, so the anniversary post of 24.02.2023 is the FIFTH day, not the fourth.
    A calendar that ignored skipping would say 4 and still look plausible."""
    cal = Calendar(TibetanTradition.PHUGPA)
    days = {td.day: td.gregorian for td in cal.month(2023, 1).days}
    assert days[3] is None
    assert days[4] == date(2023, 2, 23) and days[5] == date(2023, 2, 24)
    assert anchor_position(PositionAnchor(1, (4, 5), date(2023, 2, 24)), cal) == (1, 5)


def test_anniversary_arithmetic_reproduces_every_published_number() -> None:
    for year, expected, count in PUBLISHED_ANNIVERSARIES:
        assert anniversary(year, count) == expected, (year, count, expected)


def test_bon_era_shares_the_sixty_year_grid_with_the_kalachakra_count() -> None:
    """Bön chronology shares the 60-year grid with the Kalachakra count: 1984 is a Wood
    Male Mouse year and 1027 a Fire Hare, so both epochs sit on one grid and only differ
    where the label switches."""
    assert (BON_BIRTH_YEAR_BC + 1984 - 1) % 60 == 0
    assert (BON_BIRTH_YEAR_BC + 1027 - 1) % 60 == 3
    assert GSHEN_LO_IN_HUMAN_YEARS == 100


def test_no_zhang_zhung_month_names_were_invented() -> None:
    """Exactly one Zhangzhung ordinal is cited ("zla ri tig zhi", the first month);
    the other eleven are absent, so a Bön month keeps the Horda Tibetan and Sanskrit
    names and only rotates the animal - and still calls itself a hypothesis."""
    for month in range(1, 13):
        assert month_name(month, "bon")[:2] == month_name(month, "phugpa")[:2]
    assert month_naming_status("bon") is RuleStatus.HYPOTHESIS


def test_year_names_are_only_the_published_ones() -> None:
    assert year_name(1995) is None and year_name(2027) is None
    named = year_name(2021)
    assert named is not None
    assert named.name == "Iron Elephant" and "Iron Elephant" in named.quote
    assert "yungdrungbon.co.uk" in named.source.url, "это сказал FPYB, не edharmalib"
    for year, entry in BON_YEAR_NAMES.items():
        assert entry.quote.strip() and entry.source.url.startswith("http"), year


# ---------- the preset as one object, and the one-call façade ----------


def test_default_preset_is_a_view_over_the_published_data() -> None:
    """The config must not become a second copy of the numbers that can rot alone."""
    assert dict(BON_DEFAULT.published_losar_dates) == dict(PUBLISHED_ZZ_LOSAR_DATES)
    assert dict(BON_DEFAULT.derived_losar_dates) == dict(DERIVED_ZZ_LOSAR_DATES)
    assert dict(BON_DEFAULT.month_animal_first) == dict(MONTH_ANIMAL_FIRST)
    assert BON_DEFAULT.year_start_horda_month == BON_YEAR_START_HORDA_MONTH
    with pytest.raises(TypeError):
        BON_DEFAULT.published_losar_dates[1999] = date(1999, 1, 1)  # type: ignore[index]


def test_bon_calendar_answers_a_published_day() -> None:
    day = BonCalendar().day(date(2026, 1, 19))
    assert day.bon_year == 2026 and day.is_losar
    assert (day.horda.month, day.horda.day) == (12, 1)
    assert day.month_names == ("rgyal", "Pausa", "tiger")
    assert day.month_naming is RuleStatus.HYPOTHESIS
    assert any("Zhang Zhung Losar" in a.quote for a in day.annual)
    assert [o.lunar_day for o in day.monthly] == [1]


@pytest.mark.parametrize("g", [date(2024, 1, 12), date(2025, 1, 30), date(2026, 2, 18),
                              date(2027, 1, 8), date(2023, 2, 24), date(1992, 1, 5)])
def test_façade_agrees_with_the_module_functions(g: date) -> None:
    """No behaviour changed on the way in: every answer is the same one the module gave."""
    cal = BonCalendar()
    day = cal.day(g)
    assert day.bon_year == bon_year(g)
    assert day.month_names == month_name(day.horda.month, "bon")
    assert day.monthly == observances(day.horda.day)
    assert cal.losar(day.bon_year) == zhang_zhung_losar(day.bon_year)
    assert day.is_losar == (g == cal.losar(day.bon_year))


def test_façade_reproduces_every_published_losar_through_the_preset() -> None:
    """Every published Losar date reproduces through the preset object itself."""
    cal = BonCalendar()
    for year, published in cal.published_losar_dates().items():
        assert cal.losar(year) == published, f"Бон год {year}"
    assert cal.day(date(2026, 1, 19)).is_losar and not cal.day(date(2026, 1, 20)).is_losar


def test_a_variant_config_moves_the_question_not_the_sources() -> None:
    """The start month is a parameter, so alternative alignments can be compared."""
    default = BonCalendar()
    shifted = BonCalendar(BonConfig(year_start_horda_month=11))
    assert default.losar(2026) == date(2026, 1, 19)
    assert shifted.losar(2026) != default.losar(2026)
    # same citations, a different parameter: the year label moves, the sources do not
    assert shifted.config.source is default.config.source
    # A day between the two New Years (label 2025-11-5): the preset decides the year.
    # A naive `month == start` rule dropped month 12 backwards and made the year decrease.
    between = date(2025, 12, 25)
    assert shifted.day(between).bon_year == 2026
    assert default.day(between).bon_year == 2025
    # Месяц 12 под сдвинутым стартом: старый счётчик возвращал здесь прошедший год.
    assert shifted.day(date(2026, 1, 19)).bon_year == 2026
    # и ответ про день обязан следовать пресету: день, который пресет называет Новым
    # годом, должен быть помечен как Новый год - иначе config подменяется дефолтным
    assert default.day(date(2026, 1, 19)).is_losar
    assert shifted.day(shifted.losar(2026)).is_losar
    assert not shifted.day(date(2026, 1, 19)).is_losar


def test_bon_year_is_monotone_for_an_alternative_start_month() -> None:
    """The year counter must never step backwards between two consecutive Losars.

    Checks standard (12), shifted (11) and Horda-aligned (1) presets: strictly one
    upward transition per year, zero regressions.
    """
    cal = Calendar(TibetanTradition.PHUGPA)
    for start in (BON_YEAR_START_HORDA_MONTH, 11, 1):
        config = BonConfig(year_start_horda_month=start)
        previous: int | None = None
        transitions: list[tuple[date, int, int]] = []
        day = date(2023, 1, 1)
        while day <= date(2026, 12, 31):
            value = bon_year(day, cal, config)
            if previous is not None and value != previous:
                transitions.append((day, previous, value))
            previous = value
            day += timedelta(days=1)
        assert all(now > before for _, before, now in transitions), (
            f"start={start}: год попятился: {transitions}")
        assert len(transitions) == 4, (
            f"start={start}: переходов {len(transitions)}: {transitions}")


def test_shen_shift_stays_a_gated_hypothesis_and_can_be_switched_off() -> None:
    assert shen_month(8, accept_unconfirmed=True) == 9
    with pytest.raises(UnconfirmedRuleError):
        shen_month(8)                                           # no opt-in
    with pytest.raises(UnconfirmedRuleError):
        shen_month(8, accept_unconfirmed=True, config=BonConfig(shen_shift=None))
    assert shen_month(8, accept_unconfirmed=True, config=BonConfig(shen_shift=2)) == 10


def test_the_new_year_day_carries_its_new_year_event_when_lunar_day_1_is_skipped() -> None:
    """2021-01-14 is the first CALENDAR day of Horda month 12, while tithi 1 is skipped
    (the month opens on day 2), so day-number matching dropped the New Year event on
    New Year's Day itself: `is_losar=True` with empty `annual`.

    Attaching the record to `anchor="new_year"` keeps it present and unique on both
    skipped-day-1 and ordinary years.
    """
    cal = BonCalendar()
    new_year = cal.day(date(2021, 1, 14))
    assert new_year.is_losar and (new_year.horda.month, new_year.horda.day) == (12, 2)
    assert [a.title for a in new_year.annual if a.anchor == "new_year"], (
        f"Новый год без новогоднего события: annual={[a.title for a in new_year.annual]}")

    eve = cal.day(date(2021, 1, 13))
    assert not eve.is_losar and (eve.horda.month, eve.horda.day) == (11, 30)
    assert not [a for a in eve.annual if a.anchor == "new_year"]

    ordinary = cal.day(date(2026, 1, 19))
    assert ordinary.is_losar and (ordinary.horda.month, ordinary.horda.day) == (12, 1)
    assert len([a for a in ordinary.annual if a.anchor == "new_year"]) == 1, (
        "новогоднее событие задвоилось на обычном году")


def test_a_parinirvana_anniversary_is_not_printed_before_the_passing() -> None:
    """The annual cycle is a snapshot of today's publication applied to any year. Without
    `effective_from_year`, the calendar announced a teacher's parinirvana anniversary
    years before their passing (e.g. 2024-05-24 before 2025-06-12).

    First printed anniversary = passing year + 1.
    """
    cal = BonCalendar()

    def anniversary_titles(g: date) -> list[str]:
        return [a.title for a in cal.day(g).annual if "паринирвана" in a.title]

    assert anniversary_titles(date(2024, 5, 24)) == [], "годовщина ухода за год до ухода"
    assert anniversary_titles(date(2025, 6, 12)) == [], "день ухода назван годовщиной"
    assert anniversary_titles(date(2026, 6, 1)), "первая годовщина пропала"

    # Шенсе: уход в феврале 2022, первая годовщина - 2023-01-24. Разногласие
    # 03.02 / 07.02 на печать не влияет - обе даты внутри одного года.
    assert anniversary_titles(date(2022, 2, 3)) == []
    assert anniversary_titles(date(2023, 1, 24)), "первая годовщина Шенсе пропала"
    assert anniversary_titles(date(2026, 1, 21)), "третья годовщина Шенсе пропала"


def test_the_shen_caveat_is_self_contained() -> None:
    """The user-facing caveat must explain itself, not cite private questions/reports.

    Observable behaviour changed on purpose: ``SHEN_NUMBERING_CAVEAT`` used to end with
    private paths and the internal id ``Q7``; it now points to the public "Sources and
    limitations" page. The exception type, the trigger condition and the permanent opt-in
    contract are unchanged.
    """
    from boncal.bon import SHEN_NUMBERING_CAVEAT

    assert "Q1" not in SHEN_NUMBERING_CAVEAT and "Q7" not in SHEN_NUMBERING_CAVEAT
    assert "docs/" not in SHEN_NUMBERING_CAVEAT
    assert "Sources and limitations" in SHEN_NUMBERING_CAVEAT


def test_boundary_years_do_not_crash_bon_calendar() -> None:
    """Boundary years 3 and 9997 must not fail by probing years 2 or 9998."""
    cal = BonCalendar()
    early = cal.day(date(3, 6, 1))
    assert early.gregorian == date(3, 6, 1) and not early.is_losar
    late = cal.day(date(9997, 12, 31))
    assert late.gregorian == date(9997, 12, 31) and not late.is_losar
    losar_9997 = cal.losar(9997)
    assert losar_9997 == date(9997, 8, 27)
    assert cal.day(losar_9997).is_losar
    with pytest.raises(ValueError, match="outside supported range"):
        cal.losar(3)
    with pytest.raises(ValueError, match="outside supported range|no Horda month"):
        cal.losar(9999)


@pytest.mark.parametrize("tradition", list(TibetanTradition))
@pytest.mark.parametrize("start_month", [1, 2, 3, 4, 12])
def test_year_9997_all_days_succeed_for_start_months(
    tradition: TibetanTradition, start_month: int,
) -> None:
    """Every day of Gregorian 9997 must succeed even when Horda 9997 months 1..4 fall in 9997."""
    bc = BonCalendar(BonConfig(year_start_horda_month=start_month), tradition=tradition)
    d = date(9997, 1, 1)
    while d <= date(9997, 12, 31):
        bd = bc.day(d)
        assert bd.gregorian == d
        d += timedelta(days=1)


def test_start_month_1_aligns_with_tibetan_year_without_plus_one_shift() -> None:
    """When year_start_horda_month == 1, year 2026 opens on Horda 2026-1-1 (Phugpa Losar 2026)."""
    bc = BonCalendar(BonConfig(year_start_horda_month=1))
    assert bc.losar(2026) == date(2026, 2, 18)
    day = bc.day(date(2026, 2, 18))
    assert day.bon_year == 2026 and day.is_losar
    assert bc.day(date(2026, 2, 17)).bon_year == 2025


def test_bon_calendar_day_builds_only_one_year_outside_start_month() -> None:
    """An ordinary mid-year day must not trigger a 3-year Losar build."""
    cal = BonCalendar()
    day = cal.day(date(2026, 6, 15))
    assert day.horda.month != BON_YEAR_START_HORDA_MONTH
    assert not day.is_losar
    assert cal._cal.built_years == [2026]  # noqa: SLF001


def test_bon_calendar_losar_cache_tracks_tradition_and_config_changes() -> None:
    """Switching tradition or config must never return stale Losar dates."""
    shared = Calendar(TibetanTradition.PHUGPA)
    bc = BonCalendar(calendar=shared)
    phugpa_2025 = bc.losar(2025)
    shared.tradition = TibetanTradition.TSURPHU
    tsurphu_2025 = bc.losar(2025)
    assert phugpa_2025 == zhang_zhung_losar(2025, Calendar(TibetanTradition.PHUGPA))
    assert tsurphu_2025 == zhang_zhung_losar(2025, Calendar(TibetanTradition.TSURPHU))

    bc_cfg = BonCalendar()
    assert bc_cfg.day(date(2026, 1, 19)).is_losar
    bc_cfg.config = BonConfig(year_start_horda_month=11)
    expected_shifted = zhang_zhung_losar(2026, config=bc_cfg.config)
    assert bc_cfg.losar(2026) == expected_shifted
    assert bc_cfg.day(expected_shifted).is_losar


def test_bon_validation_refuses_invalid_config_and_arguments() -> None:
    with pytest.raises(ValueError, match="1\\.\\.12"):
        BonConfig(year_start_horda_month=0)
    with pytest.raises(ValueError, match="1\\.\\.12"):
        BonConfig(year_start_horda_month=13)
    with pytest.raises(TypeError, match="must be an int"):
        BonConfig(year_start_horda_month=True)
    with pytest.raises(TypeError, match="must be an int"):
        BonConfig(shen_shift=1.5)  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="must be an int"):
        BonConfig(shen_shift=True)
    with pytest.raises(TypeError, match="must be an int"):
        BonConfig(month_animal_first={"phugpa": 11, "bon": 1.5})  # type: ignore[dict-item]
    with pytest.raises(ValueError, match="1\\.\\.12"):
        BonConfig(month_animal_first={"phugpa": 11, "bon": 0})
    with pytest.raises(ValueError, match="month_animal_first"):
        BonConfig(month_animal_first={})
    with pytest.raises(TypeError, match="mapping"):
        BonConfig(month_animal_first=["bon"])  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="tradition"):
        month_naming_status("garbage")
    with pytest.raises(ValueError, match="tradition"):
        month_name(1, "garbage")
    with pytest.raises(ValueError, match="count"):
        anniversary(2026, "garbage")
    with pytest.raises(ValueError, match="conflicting"):
        BonCalendar(tradition=TibetanTradition.PHUGPA, calendar=Calendar(TibetanTradition.TSURPHU))
    with pytest.raises(TypeError, match="TibetanTradition"):
        BonCalendar(calendar=Calendar(), tradition="bad")  # type: ignore[arg-type]


def test_bon_int_functions_refuse_bool_and_float_consistently() -> None:
    """Plain int only: bool and float must raise TypeError regardless of cache state."""
    bc = BonCalendar()
    _ = bc.losar(2026)  # warm cache
    for bad in (True, False, 2026.0, 1.5):
        with pytest.raises(TypeError, match="must be an int"):
            bc.losar(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            zhang_zhung_losar(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            month_name(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            shen_month(bad, accept_unconfirmed=True)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            observances(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            annual_cycle(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            anniversary(bad)  # type: ignore[arg-type]
        with pytest.raises(TypeError, match="must be an int"):
            year_name(bad)  # type: ignore[arg-type]


def test_bon_functions_refuse_datetime_inputs() -> None:
    dt = datetime(2026, 1, 19, 12, 0, tzinfo=timezone.utc)
    with pytest.raises(TypeError, match="datetime"):
        bon_year(dt)
    with pytest.raises(TypeError, match="datetime"):
        BonCalendar().day(dt)


def test_menri_trizin_33_parinirvana_starts_in_2018() -> None:
    """33rd Menri Trizin passed away on 2017-09-14 (Horda 7/24); first anniversary is 2018."""
    cal = BonCalendar()

    def has_menri(g: date) -> bool:
        return any("33-го Менри Тридзина" in a.title for a in cal.day(g).annual)

    assert not has_menri(date(1900, 9, 17)), "anniversary printed over a century before passing"
    assert not has_menri(date(2017, 9, 14)), "day of passing printed as anniversary"
    # 2018 Horda 7/24: first anniversary
    m7_2018 = cal._cal.month(2018, 7)  # noqa: SLF001
    d24_2018 = next(td.gregorian for td in m7_2018.days if td.day == 24 and td.gregorian)
    assert has_menri(d24_2018), "first anniversary in 2018 missing"


def test_bon_calendar_days_range_and_observances_filter() -> None:
    bc = BonCalendar()
    jan = bc.days(date(2026, 1, 1), date(2026, 1, 31))
    assert isinstance(jan, tuple) and len(jan) == 31
    assert jan[0].gregorian == date(2026, 1, 1) and jan[-1].gregorian == date(2026, 1, 31)
    assert jan[18] == bc.day(date(2026, 1, 19)) and jan[18].is_losar
    # Single-day range works
    one = bc.days(date(2026, 1, 19), date(2026, 1, 19))
    assert one == (bc.day(date(2026, 1, 19)),)
    # observances_only keeps only days with is_losar, monthly or annual
    obs = bc.days(date(2026, 1, 1), date(2026, 1, 31), observances_only=True)
    assert 0 < len(obs) < 31
    assert all(d.is_losar or d.monthly or d.annual for d in obs)
    assert any(d.gregorian == date(2026, 1, 19) and d.is_losar for d in obs)
    expected = tuple(d for d in jan if d.is_losar or d.monthly or d.annual)
    assert obs == expected


def test_bon_calendar_days_validation_and_fail_closed_gap() -> None:
    bc = BonCalendar()
    dt = datetime(2026, 1, 19, 12, 0, tzinfo=timezone.utc)
    with pytest.raises(TypeError, match="datetime"):
        bc.days(dt, date(2026, 1, 20))
    with pytest.raises(TypeError, match="datetime"):
        bc.days(date(2026, 1, 18), dt)
    with pytest.raises(TypeError, match="observances_only"):
        bc.days(date(2026, 1, 18), date(2026, 1, 19), observances_only=1)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="after end date"):
        bc.days(date(2026, 1, 20), date(2026, 1, 19))
    with pytest.raises(ValueError, match="3\\.\\.9997"):
        bc.days(date(2, 12, 30), date(3, 1, 2))
    # Fail-closed on unmapped Tsurphu seam day (1769-12-28)
    bc_ts = BonCalendar(tradition=TibetanTradition.TSURPHU)
    with pytest.raises(ValueError, match="1769-12-28"):
        bc_ts.days(date(1769, 12, 27), date(1769, 12, 29))
