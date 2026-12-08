"""Bön presentation layer: names, year start, observance days.

This module holds *data*, never arithmetic: the day and month computations stay
in :mod:`boncal.engine` (boncal's Bön layer is implemented as a preset over the
Phugpa/Tsurphu core from Janson; whether every Yungdrung Bön calendar shares the
Phugpa computational core is a secondary-source statement — Janson Appendix A.1
quoting Berzin 1986 — not an independently attested historical fact; see the
project's "Sources and limitations" documentation).
What differs in this preset is how things are named and where the year starts.

Epistemic hygiene:

* every entry carries a :class:`Source` and a :class:`RuleStatus`;
* a value no open source states is ``None``, not a guess;
* where two Bön institutions disagree, both sets are kept separate - see
  :data:`NINEWAYS_AUSPICIOUS_DAYS` vs :data:`FPYB_GANACHAKRA_DAYS`;
* the one *rule* we derived rather than found is the Shen month numbering.
  Calling it requires an explicit opt-in flag, and the answer is only meaningful
  together with :data:`SHEN_NUMBERING_STATUS`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from types import MappingProxyType

from .calendar import (
    MAX_GREGORIAN_YEAR,
    MIN_GREGORIAN_YEAR,
    Calendar,
    _check_int,
    _check_tradition,
)
from .engine import TibetanDate, TibetanTradition, _check_date


class RuleStatus(Enum):
    """How well a value is attested."""

    CONFIRMED = "confirmed"        # an open source states it (see Source)
    HYPOTHESIS = "hypothesis"      # we derived it; no source states it outright
    DISPUTED = "disputed"          # two sources of the same tradition disagree


@dataclass(frozen=True)
class Source:
    """Where a value came from - the citation is part of the data (R13)."""

    label: str
    url: str
    confidence: str = "ВЫСОКАЯ"


# ---------- the New Year point: confirmed by computation against published dates ----------

BON_YEAR_START_HORDA_MONTH = 12
"""The Bön (Zhang Zhung) year opens on the 1st lunar day of the 12th Horda month."""

START_SOURCE = Source(
    "FPYB 'Shen Calendar Key'; Nine Ways",
    "https://yungdrungbon.co.uk/shen-calendar-key/",
)

PUBLISHED_ZZ_LOSAR_DATES: dict[int, date] = {
    # Published Bön New Year dates. Each is the FIRST CALENDAR DAY of Horda month 12
    # per our engine (and independently per @hnw/date-tibetan and caltib) - see
    # :func:`zhang_zhung_losar` for why that wording matters.
    1992: date(1992, 1, 5),
    2021: date(2021, 1, 14),
    2011: date(2011, 2, 3),
    2019: date(2019, 1, 6),
    2020: date(2020, 1, 25),
    2022: date(2022, 2, 2),
    2024: date(2024, 1, 12),
    2025: date(2025, 1, 30),
    2026: date(2026, 1, 19),
    2030: date(2030, 2, 3),
}

DERIVED_ZZ_LOSAR_DATES: dict[int, date] = {
    # Not published anywhere: FPYB posted nothing about the Bön New Year in Jan 2023,
    # and Nine Ways' 2023 post covers the Tibetan Losar. 22.01.2023 is inferred from
    # post timing by the research agent. Kept apart from the published set on purpose -
    # a derived value must not inflate a count of attestations.
    2023: date(2023, 1, 22),
}


ZZ_LOSAR_SOURCE_NOISE: dict[int, tuple[date, date, str]] = {
    # 2021: Dondrub Dorje Tulku's table prints 13.01.2021 under a column he labels
    # "Phugpa", while FPYB celebrates 14.01.2021. Our engine: 13.01 is Horda 11/30,
    # and Horda month 12 opens on 14.01 because its 1st lunar day is SKIPPED - the
    # only such year in 2018..2027. So FPYB's date is right under the skip-aware
    # wording and the 13.01 entry is source noise, not a calendar disagreement.
    2021: (date(2021, 1, 13), date(2021, 1, 14), "13.01 = 11/30; месяц 12 начинается 14.01"),
}


def zhang_zhung_losar(bon_year_number: int,
                      calendar: Calendar | None = None,
                      config: BonConfig | None = None) -> date:
    """The Bön New Year (Zhang Zhung Losar) of a Bön year: the first *calendar*
    day of Horda month ``year_start_horda_month`` (12 by default, labelled with the
    previous Horda year; when ``year_start_horda_month == 1`` no ``-1`` shift is
    applied and the Horda year label equals ``bon_year_number``).

    Not «the 1st lunar day of month 12» blindly: a lunar day can be skipped, and
    in 2021 exactly that happens - month 12 opens with lunar day 2, which is why
    FPYB's published 14.01.2021 is correct and an unqualified «day 1» reading
    would point at a date that is still month 11. All entries of
    :data:`PUBLISHED_ZZ_LOSAR_DATES` reproduce under this wording.
    """
    _check_int(bon_year_number, "bon_year_number")
    cal = calendar or Calendar(TibetanTradition.PHUGPA)
    cfg = config or BON_DEFAULT
    start_month = cfg.year_start_horda_month
    label = bon_year_number if start_month == 1 else bon_year_number - 1
    if not MIN_GREGORIAN_YEAR <= label <= MAX_GREGORIAN_YEAR:
        raise ValueError(
            f"Bön year {bon_year_number} (Horda label {label}) outside supported range "
            f"{MIN_GREGORIAN_YEAR}..{MAX_GREGORIAN_YEAR}"
        )
    starts: list[date] = []
    for leap in (True, False):
        try:
            tm = cal.month(label, start_month, leap=leap)
        except ValueError:
            continue
        days_with_date = [td.gregorian for td in tm.days if td.gregorian is not None]
        if days_with_date:
            starts.append(min(days_with_date))
    if not starts:
        raise ValueError(
            f"no Horda month {start_month} found for Bön year {bon_year_number}"
        )
    return min(starts)


# ---------- month names ----------

_PHUGPA_MONTHS: dict[int, tuple[str, str, str]] = {
    # Janson, arXiv:1401.6285v1, Table 4 (p.4): number -> (Tibetan, Sanskrit, animal).
    1: ("mchu", "Māgha", "dragon"),
    2: ("dbo", "Phālguna", "snake"),
    3: ("nag pa", "Caitra", "horse"),
    4: ("sa ga", "Vaiśākha", "sheep"),
    5: ("snron", "Jyes.t.ha", "monkey"),
    6: ("chu stod", "Āsādha", "bird"),
    7: ("gro bzhin", "Śrāvaṇa", "dog"),
    8: ("khrums", "Bhādrapada", "pig"),
    9: ("tha skar", "Āśvina", "mouse"),
    10: ("smin drug", "Kārttika", "ox"),
    11: ("mgo", "Mārgaśīrṣa", "tiger"),
    12: ("rgyal", "Pausa", "rabbit"),
}

JANSON_TABLE4 = Source(
    "Janson, 'Tibetan Calendar Mathematics', arXiv:1401.6285v1, Table 4 (p.4)",
    "https://arxiv.org/abs/1401.6285",
)

_ANIMAL_SEQUENCE = ("tiger", "rabbit", "dragon", "snake", "horse", "sheep",
                    "monkey", "bird", "dog", "pig", "mouse", "ox")

MONTH_ANIMAL_FIRST: dict[str, int] = {"phugpa": 11, "bon": 12}
"""Which Horda month carries the Tiger name. Phugpa: 11 (Table 4, [ФАКТ]).
Bön/Rebkong: 12 (Dondrub Dorje Tulku, «the twelfth month … is called the month
of the Tiger», [ФАКТ] для этой точки). The rest of the Bön sequence running in
order is OUR extrapolation - see :func:`month_animal` status."""

EDHARMALIB_MONTH_NAMING = Source(
    "Лама Дондруб Дордже Тулку, 'Phugpa, Bon, and Rebkong losars' (enar034)",
    "https://edharmalib.com/ebiblio/enarticles/enar034",
)


def month_name(horda_month: int, tradition: str = "phugpa",
               config: BonConfig | None = None) -> tuple[str, str, str]:
    """(Tibetan, Sanskrit, animal) for a Horda month under the given alignment.

    ``tradition="bon"`` re-anchors the animal names one month later (Tiger on the
    12th); the Tibetan and Sanskrit names stay the Horda ones. The returned
    animal is only as good as :data:`MONTH_ANIMAL_FIRST` says it is.
    """
    _check_int(horda_month, "horda_month")
    if not 1 <= horda_month <= 12:
        raise ValueError(f"horda_month must be 1..12, got {horda_month}")
    tibetan, sanskrit, _phugpa_animal = _PHUGPA_MONTHS[horda_month]
    anchors = (config or BON_DEFAULT).month_animal_first
    if tradition not in anchors:
        raise ValueError(
            f"unknown month-naming tradition {tradition!r}; expected one of {sorted(anchors)}"
        )
    first = anchors[tradition]
    animal = _ANIMAL_SEQUENCE[(horda_month - first) % 12]
    return tibetan, sanskrit, animal


def month_naming_status(tradition: str) -> RuleStatus:
    """Phugpa naming is attested table-for-table; the Bön sequence is anchored at
    one month and extrapolated for the other eleven."""
    if tradition == "phugpa":
        return RuleStatus.CONFIRMED
    if tradition == "bon":
        return RuleStatus.HYPOTHESIS
    raise ValueError(
        f"unknown month-naming tradition {tradition!r}; expected 'phugpa' or 'bon'"
    )


# ---------- Shen month numbering: derived, opt-in ----------

SHEN_NUMBERING_STATUS = RuleStatus.HYPOTHESIS
SHEN_NUMBERING_CAVEAT = (
    "Shen = Horda + 1 with 12 -> 1 is not stated outright by any open source; it "
    "follows from two attested facts (the Bön year starts in Horda month 12, and "
    "Bön/Rebkong call that month the Tiger month, i.e. their first). It is "
    "unrefuted but not settled: in a Shen year that contains both a leap and a "
    "regular Horda month 2, this rule names both 'Shen 3'. See the project's "
    "'Sources and limitations' page for the open question and the supporting evidence."
)


class UnconfirmedRuleError(RuntimeError):
    """Raised when a hypothesis-grade rule is used without opting in."""


def shen_month(horda_month: int, *, accept_unconfirmed: bool = False,
               config: BonConfig | None = None) -> int:
    """Month number in the Shen system for a Horda month number.

    Hypothesis-grade: pass ``accept_unconfirmed=True`` to acknowledge you have
    read :data:`SHEN_NUMBERING_CAVEAT`, otherwise this raises.
    """
    cfg = config or BON_DEFAULT
    if not accept_unconfirmed or cfg.shen_shift is None:
        raise UnconfirmedRuleError(
            f"shen_month is {SHEN_NUMBERING_STATUS.value}: {SHEN_NUMBERING_CAVEAT}")
    _check_int(horda_month, "horda_month")
    if not 1 <= horda_month <= 12:
        raise ValueError(f"horda_month must be 1..12, got {horda_month}")
    return (horda_month - 1 + cfg.shen_shift) % 12 + 1


# ---------- Bön year counting ----------

def _bon_year_from_td(td: TibetanDate, cfg: BonConfig) -> int:
    if cfg.year_start_horda_month == 1:
        return td.year
    return td.year + 1 if td.month >= cfg.year_start_horda_month else td.year


def bon_year(g: date, calendar: Calendar | None = None,
             config: BonConfig | None = None) -> int:
    """The Bön year number containing a Gregorian date.

    Bön counts its year from the Horda month :data:`START_SOURCE` (12 by default),
    which the Phugpa engine labels with the *previous* year. The general rule is
    therefore «the label year, plus one once the start month has been reached»:
    for the default month 12 that is exactly «month 12 -> next»; for an alternative
    start ``S`` in ``2..12`` it is «month >= S -> next», which keeps the sequence
    monotone between two consecutive Losars (whereas ``S == 1`` aligns directly with
    the Horda year label without a ``+1`` shift).
    Verified against :data:`PUBLISHED_ZZ_LOSAR_DATES`.
    """
    _check_date(g)
    cal = calendar or Calendar(TibetanTradition.PHUGPA)
    cfg = config or BON_DEFAULT
    td = cal.from_gregorian(g)
    return _bon_year_from_td(td, cfg)


# ---------- observance days: two institutions, two sets ----------

@dataclass(frozen=True)
class Observance:
    """One Bön observance day: what is done, the sentence that says so, who says it.

    The quote is not decoration - every record must carry the source text it came
    from, so a record cannot be added without it.
    """

    lunar_day: int
    practice: str
    quote: str
    source: Source
    status: RuleStatus = RuleStatus.CONFIRMED


NINEWAYS = Source(
    "Nine Ways to Walk Across the Infinite Water (Yungdrung Bön), 'auspicious days'",
    "https://ravencypresswood.com/2019-03-09/yungdrung-bon-auspicious-days-for-spiritual-practice/",
)
FPYB_KEY = Source("FPYB 'Shen Calendar Key'", "https://yungdrungbon.co.uk/shen-calendar-key/")

NINEWAYS_AUSPICIOUS_DAYS: tuple[int, ...] = (1, 8, 14, 15, 16, 19, 22, 29, 30)
"""Monthly auspicious days - the days Tönpa Shenrap taught a realm, each with a
specific purification. 'Four main' among them: 8, 15, 22, 30."""

NINEWAYS_MAIN_FOUR: tuple[int, ...] = (8, 15, 22, 30)

FPYB_GANACHAKRA_DAYS: tuple[int, ...] = (15, 30)
"""Ganachakra (tsok) days per FPYB: 15th - Drenpa Namkha, 30th - Nyamme Ladrub
and Lama Gönpoi. NB: FPYB's list does NOT include the 10th day that Nine Ways
gives, so the two sets are kept apart rather than unioned."""

NINEWAYS_SAGES = Source(
    "Nine Ways, 'the time to practice the deity Tsewang Rikdzin'",
    "https://ravencypresswood.com/2024-07-14/the-time-to-practice-the-deity-tsewang-rikdzin/",
)
_MAIN_FOUR_QUOTE = ("it is one of the four monthly auspicious days to perform prayers and "
                    "virtuous activities, and for those with genyen or monastic vows to avoid "
                    "eating meat")

OBSERVANCES: tuple[Observance, ...] = (
    Observance(1, "очищение жадности и привязанности; щедрость",
               "This is a good day to purify greed and attachment and engage in acts of "
               "generosity.", NINEWAYS),
    Observance(8, "исправление нарушенных обетов; одна из трёх сущностных мантр; "
                  "один из четырёх главных дней",
               "This is a good day to purify broken vows and to recite one of the three essence "
               f"mantras of the Yungdrung Bön tradition. Also, because of its significance in "
               f"the lunar cycle, {_MAIN_FOUR_QUOTE}", NINEWAYS),
    Observance(10, "практика Дренпа Намка и двух его сыновей-близнецов "
                   "(Цэванг Рикдзин, Пема Тондрул)",
               "the 10th lunar day of each month is designated for the practice of the Great Lama "
               "Drenpa Namkha and his two sons", NINEWAYS_SAGES, RuleStatus.DISPUTED),
    Observance(14, "очищение сексуальных проступков и вожделения",
               "This is a good day to purify sexual misconduct and desire.", NINEWAYS),
    Observance(15, "ганапуджа Дренпа Намка; один из четырёх главных дней",
               "Ganapuja of Drenpa Namkha.", FPYB_KEY),
    Observance(16, "очищение раздоров с родителями, ламой, сопрактиком",
               "This is a good day to purify disagreements or misunderstandings with parents, a "
               "lama, or another practitioner from either this or a previous life.", NINEWAYS),
    Observance(19, "очищение случайного убийства",
               "This is a good day to purify any accidental killing.", NINEWAYS),
    Observance(22, "очищение убийства человека и лжи ламе; один из четырёх главных дней",
               "This is a good day to purify the killing of a human being or lying to the lama.",
               NINEWAYS),
    Observance(29, "очищение кражи",
               "This is a good day to purify stealing during this or a previous life.", NINEWAYS),
    Observance(30, "ганапуджи Ньямме Ладруб и Лхама Гёнпо; сила добродетели удваивается; "
                   "один из четырёх главных дней",
               "Nyamme Ladrub and Lama Gönpoi ganapujas are performed by Dialectic School and "
               "Meditation School students respectively.", FPYB_KEY),
)
"""The 10th is marked DISPUTED: published by Nine Ways, absent from FPYB's list.

No 25th ('dakini day') - searched in four phrasings and found in no Bön source,
so it is deliberately absent."""


def observances(lunar_day: int) -> tuple[Observance, ...]:
    """Observances for a lunar day number (1..30); empty when there is none."""
    _check_int(lunar_day, "lunar_day")
    if not 1 <= lunar_day <= 30:
        raise ValueError(f"lunar_day must be 1..30, got {lunar_day}")
    return tuple(o for o in OBSERVANCES if o.lunar_day == lunar_day)


# ---------- the annual cycle of practice: Triten Norbutse, as published ----------

@dataclass(frozen=True)
class AnnualObservance:
    """One position of the yearly cycle: a Horda month, its lunar day(s), and the
    published sentence it came from.

    ``lunar_days=()`` means the whole month. The ``quote`` is verbatim source text,
    and every record must carry it - that link is what keeps a record from being
    invented.

    ``anchor`` says what the record is attached to. ``"lunar_day"`` (the default) is a
    position in the lunar sequence: month number plus day number. ``"new_year"`` is the
    Bön New Year - the first *calendar* day of the year-opening Horda month, which is not
    the same thing: in 2021 that month opens with lunar day 2 because day 1 is skipped
    (``zhang_zhung_losar``), and a day-number match would silently drop the New Year
    event from the New Year day itself (audit 01.11, B-02).
    """

    horda_month: int
    lunar_days: tuple[int, ...]
    title: str
    quote: str
    source: Source
    status: RuleStatus = RuleStatus.CONFIRMED
    anchor: str = "lunar_day"
    #: First Gregorian year in which the position is printed, or ``None`` for «always».
    #: A parinirvana anniversary is not a calendar rule: it did not exist before the
    #: teacher died, and printing it for earlier years announces an event that had not
    #: happened (audit 01.11, B-05). First printed year = year of passing + 1, because
    #: the first *anniversary* is a year later than the day itself.
    effective_from_year: int | None = None


# 22 dated positions of the Key's annual list. The list itself has 24 rows; its two
# "each month" rows are monthly, so they live in OBSERVANCES instead. The two Nine Ways
# records at the end are a different publisher and are not merged into the Key count.
ANNUAL_CYCLE: tuple[AnnualObservance, ...] = (
    AnnualObservance(12, (1,), "новолуние Чжанчжун-лосара, сходина общины",
                     "Bönpo Community gathering for the celebration of Zhang Zhung Losar.",
                     FPYB_KEY, anchor="new_year"),
    # уход 2022 (Yeru Bon Center: 03.02; пост FPYB от 07.02.2022 говорит «today» -
    # разногласие внутри февраля, а первая годовщина всё равно 2023-01-24, поэтому
    # выбор даты внутри 2022 на печать не влияет)
    AnnualObservance(12, (3,), "паринирвана Мугьял Шенсе Норбу Вангьяла Ринпоче",
                     "Anniversary of the Parinirvana of Shense Norbu Wanggyal Rinpoche.",
                     FPYB_KEY, effective_from_year=2023),
    AnnualObservance(12, (14, 15), "праздник рождения Тонпа Шенраба Миво",
                     "Great Celebration of Tönpa Shenrab Miwo's Birth.", FPYB_KEY),
    AnnualObservance(12, (25,), "экзамены по чаму и чтениям",
                     "Cham Dance and Chanting Examinations.", FPYB_KEY),
    AnnualObservance(12, (26,), "подготовка к Гутор",
                     "Preparations for Gutor.", FPYB_KEY),
    AnnualObservance(12, (27, 28, 29), "праздник Шен Гутор",
                     "Great Festival of Shen Gutor.", FPYB_KEY),
    AnnualObservance(1, (1,), "Хорда-лосар", "Horda Losar Celebration.", FPYB_KEY),
    # Исторический праздник основателя Менри (XIV–XV вв.); дата учреждения праздника в
    # открытых источниках не зафиксирована, поэтому effective_from_year не выдумывается.
    AnnualObservance(1, (4, 5), "праздник Ньямме Шераб Гьялцена",
                     "Great Festival of Nyamme Sherab Gyaltsen.", FPYB_KEY),
    AnnualObservance(1, (8,), "Шен чам", "Shen Cham Dance.", FPYB_KEY),
    AnnualObservance(1, (15,), "праздник месяца чудес",
                     "Great Festival of the Month of Miracles.", FPYB_KEY),
    AnnualObservance(1, (22,), "подготовка к общим практикам Маваи Сенге и Дренпа Намка",
                     "Preparation for the communal practices of Mawai Sengge and Drenpa Namkha.",
                     FPYB_KEY),
    AnnualObservance(1, (23, 24, 25, 26, 27, 28, 29, 30),
                     "общая практика Маваи Сенге и Дренпа Намка",
                     "Communal practice of Mawai Sengge and Drenpa Namkha.", FPYB_KEY),
    AnnualObservance(3, (), "сто тысяч ганапудж Сипай Гьялмо (весь месяц)",
                     "3rd lunar month according to the Horda system: Offering of 100,000 "
                     "ganapujas to Sipai Gyalmo.", FPYB_KEY),
    AnnualObservance(4, (11, 12), "подготовка к Ньялам Деши",
                     "Preparing for Nyelam Debzhi, Ritual for the Lords of the Earth.", FPYB_KEY),
    AnnualObservance(4, (13, 14, 15, 16), "чтение Ньялам Деши",
                     "Reciting Nyelam Debzhi, Ritual for the Lords of the Earth.", FPYB_KEY),
    # уход 2025-06-12 (FPYB); позиция 4/16 в 2025 пришлась ровно на этот день, и
    # первая годовщина - 2026-06-01
    AnnualObservance(4, (16,), "паринирвана Ёнзина Лопёна Тензина Намдака Ринпоче",
                     "Anniversary of the Parinirvana of Yongdzin Lopön Tenzin Namdak Rinpoche.",
                     FPYB_KEY, effective_from_year=2026),
    # Уход 2017-09-14 (Хор-7/24 в 2017, подтверждено движком и двумя независимыми источниками:
    # Nine Ways https://ravencypresswood.com/2022/09/17/5th-anniversary-of-the-parinirvana-of-h-h-the-33rd-menri-trizin-rinpoche/
    # и YBMCS Menri https://ybmcs.org/biography-of-hh33rd-menri-trizin-rinpoche/);
    # первая годовщина — 2018.
    AnnualObservance(7, (24,), "паринирвана 33-го Менри Тридзина Лунтока Тенпаин Ньимы",
                     "Anniversary of the Parinirvana of 33rd Menri Tridzin Lungtog Tenpai "
                     "Nyima Rinpoche.", FPYB_KEY, effective_from_year=2018),
    AnnualObservance(7, (30,), "подготовка к исповеди и обновлению обетов",
                     "Preparing for Confession and Renewal of Vows.", FPYB_KEY),
    AnnualObservance(8, (1, 2, 3, 4, 5, 6, 7), "ритуал исповеди и обновления обетов",
                     "Great Ritual of Confession and Renewal of Vows.", FPYB_KEY),
    AnnualObservance(9, (), "сто тысяч ганапудж Дренпа Намка (весь месяц)",
                     "9th month according to the Horda system: Great Offering of 100,000 "
                     "ganapujas to Drenpa Namkha.", FPYB_KEY),
    AnnualObservance(9, (30,), "паринирвана Тонпа Шенраба Миво",
                     "Anniversary of the Parinirvana of Tönpa Shenrab Miwo.", FPYB_KEY),
    AnnualObservance(10, (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18,
                          19, 20, 21),
                     "большие дебаты школы логики",
                     "Great Debate Event of the Dialectic School.", FPYB_KEY),
    # --- outside the Key: published by Nine Ways, one source each ---
    AnnualObservance(4, (14, 15), "годовое чтение Учений Тонпа Шенраба",
                     "Annual Reading of the Enlightened Teachings of Lord Buddha Tönpa Shenrap",
                     Source("Nine Ways", "https://ravencypresswood.com/2026-05-29/"
                            "annual-reading-of-the-enlightened-teachings-of-lord-buddha-"
                            "tonpa-shenrap-2/"), ),
    AnnualObservance(7, (5,), "практика благословлённой воды",
                     "The 5th lunar day of the 7th month each year is a powerful day for "
                     "receiving blessed water",
                     Source("Nine Ways", "https://ravencypresswood.com/2025-08-24/"
                            "special-day-for-healing-waters-practice/", "СРЕДНЯЯ")),
)
"""Positions in Horda month numbering, exactly as the two publishers list them.

Nothing here is computed or implied: the records say what is marked on which Horda
position. Where a published position and a Gregorian date can actually be checked
against the engine, that is :data:`PUBLISHED_POSITION_ANCHORS` (R8).
"""


def annual_cycle(horda_month: int | None = None) -> tuple[AnnualObservance, ...]:
    """Annual positions, optionally filtered by Horda month number."""
    if horda_month is None:
        return ANNUAL_CYCLE
    _check_int(horda_month, "horda_month")
    if not 1 <= horda_month <= 12:
        raise ValueError(f"horda_month must be 1..12, got {horda_month}")
    return tuple(a for a in ANNUAL_CYCLE if a.horda_month == horda_month)


# ---------- anchors: published (position <-> Gregorian) pairs ----------

@dataclass(frozen=True)
class PositionAnchor:
    """A published Gregorian date and the position in the annual cycle it marks.

    The annual cycle is otherwise only quotable. These pairs are where it can be
    *checked*: a post that went out "on the 15th day of the 12th month" fixes a
    position in the lunar sequence, and the engine either agrees or it does not
    (R8). Measured 2026-09-20: 16/16 agree, including 2023, where the 3rd lunar
    day of month 1 is skipped, which makes 24.02.2023 the 5th day, not the 4th.
    """

    horda_month: int
    lunar_days: tuple[int, ...]
    gregorian: date
    note: str = ""


PUBLISHED_POSITION_ANCHORS: tuple[PositionAnchor, ...] = (
    PositionAnchor(12, (14, 15), date(2022, 2, 16), "18 039-я годовщина рождения"),
    PositionAnchor(12, (14, 15), date(2023, 2, 5), "18 040-я годовщина рождения"),
    PositionAnchor(12, (14, 15), date(2024, 1, 25), "18 041-я годовщина рождения"),
    PositionAnchor(12, (14, 15), date(2026, 2, 1), "18 043-я; сам пост назван «fifteenth day»"),
    PositionAnchor(12, (3,), date(2026, 1, 21), "годовщина Шенсе Норбу Вангьяла"),
    PositionAnchor(9, (30,), date(2025, 11, 19), "9842-я годовщина паринирваны"),
    PositionAnchor(1, (4, 5), date(2023, 2, 24), "годовщина Ньямме Шераб Гьялцена"),
    PositionAnchor(1, (4, 5), date(2026, 2, 21), "то же, 2026"),
    PositionAnchor(1, (4, 5), date(2026, 2, 22), "то же, второй день праздника"),
    PositionAnchor(1, (1,), date(2023, 2, 21), "тибетский Лосар = 1-е Хор-1 (Horda Losar)"),
    PositionAnchor(1, (1,), date(2024, 2, 10), "то же, 2024"),
    PositionAnchor(1, (1,), date(2025, 2, 28), "то же, 2025"),
    PositionAnchor(1, (1,), date(2026, 2, 18), "то же, 2026"),
    PositionAnchor(4, (14, 15), date(2026, 5, 30), "«coincide with May 30th and 31st»"),
    PositionAnchor(4, (14, 15), date(2026, 5, 31), "то же, второй день"),
    PositionAnchor(4, (13, 14, 15, 16), date(2026, 6, 1),
                   "«Tomorrow [1 June 2026], 16th day of the 4th Tibetan month»"),
)
"""12/1 is deliberately absent: those dates live in :data:`PUBLISHED_ZZ_LOSAR_DATES` and
are checked as the FIRST CALENDAR DAY of the month, which is a stronger claim than a
day number (2021 is the year where the two wordings differ)."""


def anchor_position(anchor: PositionAnchor,
                    calendar: Calendar | None = None) -> tuple[int, int]:
    """Where the engine actually puts an anchor's Gregorian date: (month, day)."""
    cal = calendar or Calendar(TibetanTradition.PHUGPA)
    td = cal.from_gregorian(anchor.gregorian)
    return td.month, td.day


# ---------- Bön chronology: cited pairs, arithmetic on top of them ----------

BON_ERA_SOURCE = Source(
    "FPYB, пост 18 041-й годовщины рождения",
    "https://yungdrungbon.co.uk/2024-01-25/18041th-anniversary-of-tonpa-shenrab-miwos-birth-"
    "and-birthday-of-kongtsa-yungdrung-wangden/",
)
PARINIRVANA_SOURCE = Source(
    "FPYB, пост 9842-й годовщины паринирваны",
    "https://yungdrungbon.co.uk/2025-11-19/9842-anniversary-of-buddha-tonpa-shenrab-miwoches-"
    "parinirvana/",
)
GSHEN_LO_SOURCE = Source(
    "FPYB, «A brief introduction to the twelve deeds»",
    "https://yungdrungbon.co.uk/2021-01-28/anniversary-of-tonpa-shenrab-miwos-birth-a-brief-"
    "introduction-to-the-twelve-deeds/",
)

BON_BIRTH_YEAR_BC = 16017
"""«Wood Male Mouse Year i.e. in 16,017 BC according to traditional Bönpo Chronology»."""

BON_PARINIRVANA_YEAR_BC = 7817
"""«the thirtieth day of the first Winter month of the Water Hare Year (i.e. 7817 BC)»."""

GSHEN_LO_IN_HUMAN_YEARS = 100
"""«one shen-year (Tib. gshen-lo) being equal to one hundred human years»."""

PUBLISHED_ANNIVERSARIES: tuple[tuple[int, int, str], ...] = (
    # (western year, anniversary number, which count) - every pair published by FPYB.
    (2022, 18039, "birth"),
    (2023, 18040, "birth"),
    (2024, 18041, "birth"),
    (2026, 18043, "birth"),
    (2025, 9842, "parinirvana"),
)


def anniversary(western_year: int, count: str = "birth") -> int:
    """The Bön anniversary counted from Tönpa Shenrap's birth or parinirvana.

    Arithmetic over the published pairs above, not a rule of the tradition: no
    source states it as a formula, and all five published values reproduce it.
    """
    _check_int(western_year, "western_year")
    bases = {"birth": BON_BIRTH_YEAR_BC, "parinirvana": BON_PARINIRVANA_YEAR_BC}
    if count not in bases:
        raise ValueError(f"unknown anniversary count {count!r}; expected 'birth' or 'parinirvana'")
    return bases[count] + western_year


@dataclass(frozen=True)
class YearName:
    """A year label a source actually printed, with the sentence it was printed in."""

    name: str
    quote: str
    source: Source


FPYB_NEW_YEAR_2022 = Source(
    "FPYB, 'Short note on the history of Zhang Zhung Losar'",
    "https://yungdrungbon.co.uk/2022-02-02/short-note-on-history-of-zhang-zhung-losar/",
)
FPYB_IRON_ELEPHANT = Source(
    "FPYB, новогодний пост 12.02.2021",
    "https://yungdrungbon.co.uk/2021-02-12/happy-new-year-of-the-iron-elephant/",
)

BON_YEAR_NAMES: dict[int, YearName] = {
    # Only entries a source states outright. The full 60-name Bön list is not published in
    # extractable form, so no table is invented; the quotes live with the records.
    2021: YearName("Iron Elephant", "Happy New Year of the Iron Elephant!", FPYB_IRON_ELEPHANT),
    2022: YearName("Water Tiger",
                   "According to the Zhang Zhung (Bönpo) calendar, today is the New Year of the "
                   "Water Tiger.", FPYB_NEW_YEAR_2022),
    2024: YearName("Wood Dragon",
                   "May the radiant Wish-fulfilling Jewel held by the Wood Dragon soaring in the "
                   "Sky above", Source("Nine Ways",
                   "https://ravencypresswood.com/2024-01-20/2024-year-of-the-male-wood-dragon/")),
    2025: YearName("Female Wood Snake",
                   "May the Female Wood Snake bring beauty, flexibility, peace, prosperity and "
                   "contentment!", Source("Nine Ways",
                   "https://ravencypresswood.com/2025-01-25/the-twelve-animals-of-tibetan-"
                   "astrology-the-snake-3/")),
    2026: YearName("Male Fire Horse", "beginning of the Year of the Male Fire Horse.",
                   Source("Nine Ways", "https://ravencypresswood.com/2026-02-14/2026-the-year-"
                          "of-the-male-fire-horse/")),
}
"""Five published names, not a 60-row table we cannot source.

2021 is the interesting entry: FPYB prints *Iron Elephant* where the Tibetan almanacs
print Iron Ox. One published datapoint is not a rule, so the ox -> elephant
substitution stays a `[ГИПОТЕЗА]` and is NOT applied to computed
year names here (R24).
"""


def year_name(bon_year_number: int) -> YearName | None:
    """Published Bön year name, or ``None`` when no source states it."""
    _check_int(bon_year_number, "bon_year_number")
    return BON_YEAR_NAMES.get(bon_year_number)


# ---------- the preset as one object (R23) ----------

@dataclass(frozen=True)
class BonConfig:
    """The Bön presentation preset: parameters over the Phugpa core, no new arithmetic.

    Defaults are the published data above, reached through read-only views - so a field
    is never a second copy that can rot on its own (R35), and a variant preset is how a
    hypothesis gets explored without editing the sources. ``shen_shift`` carries the
    hypothesized numbering shift (=1, no open source states it) and is still only reachable
    through the explicit opt-in in :func:`shen_month`; set it to ``None`` to switch the
    question off.
    """

    year_start_horda_month: int = BON_YEAR_START_HORDA_MONTH
    month_animal_first: Mapping[str, int] = field(
        default_factory=lambda: MappingProxyType(MONTH_ANIMAL_FIRST))
    #: The numbering shift, hypothesis-grade: reachable only through the opt-in flag below,
    #: and ``None`` in a variant preset disables the Shen question altogether (R24).
    shen_shift: int | None = 1
    published_losar_dates: Mapping[int, date] = field(
        default_factory=lambda: MappingProxyType(PUBLISHED_ZZ_LOSAR_DATES))
    derived_losar_dates: Mapping[int, date] = field(
        default_factory=lambda: MappingProxyType(DERIVED_ZZ_LOSAR_DATES))
    source: Source = START_SOURCE

    def __post_init__(self) -> None:
        _check_int(self.year_start_horda_month, "year_start_horda_month")
        if not 1 <= self.year_start_horda_month <= 12:
            raise ValueError(
                f"year_start_horda_month must be 1..12, got {self.year_start_horda_month!r}"
            )
        if self.shen_shift is not None:
            _check_int(self.shen_shift, "shen_shift")
        if not isinstance(self.month_animal_first, Mapping):
            kind = type(self.month_animal_first).__name__
            raise TypeError(f"month_animal_first must be a mapping, got {kind}")
        if not self.month_animal_first or "bon" not in self.month_animal_first:
            raise ValueError("month_animal_first must be a non-empty mapping containing 'bon'")
        for key, anchor in self.month_animal_first.items():
            _check_int(anchor, f"month_animal_first[{key!r}]")
            if not 1 <= anchor <= 12:
                raise ValueError(
                    f"month_animal_first[{key!r}] must be 1..12, got {anchor!r}"
                )


BON_DEFAULT = BonConfig()


@dataclass(frozen=True)
class BonDay:
    """Everything the preset can say about one Gregorian day."""

    gregorian: date
    horda: TibetanDate
    bon_year: int
    is_losar: bool
    month_names: tuple[str, str, str]
    month_naming: RuleStatus
    monthly: tuple[Observance, ...]
    annual: tuple[AnnualObservance, ...]


def _annual_on(record: AnnualObservance, td: TibetanDate, is_losar: bool,
               gregorian_year: int) -> bool:
    """Whether an annual position falls on this day.

    Two anchors, two questions. A ``"new_year"`` record is on the day the year opens, and
    that day is «the first calendar day of the 12th Horda month», not «lunar day 1»: in
    2021 the 1st lunar day is skipped, the month opens with day 2, and answering by the
    day number dropped the New Year event from the New Year day (audit 01.11, B-02).
    Everything else stays a position in the lunar sequence, exactly as published.

    In a doubled (intercalary) month, ``"lunar_day"`` records match both the leap and
    regular instances of that month number because no open Bön source states a general
    suppression rule (R24); ``"new_year"`` matches only the single year-opening day.
    """
    if record.effective_from_year is not None and gregorian_year < record.effective_from_year:
        return False
    if record.anchor == "new_year":
        return is_losar
    return (record.horda_month == td.month
            and (not record.lunar_days or td.day in record.lunar_days))


class BonCalendar:
    """One entry point for the Bön questions over a tradition's calendar.

    `Calendar` answers the arithmetic; this answers «what does the tradition call
    this day». Configuration is a parameter, and the answers come from the same
    published sources.
    """

    def __init__(self, config: BonConfig | None = None,
                 tradition: TibetanTradition | None = None,
                 calendar: Calendar | None = None) -> None:
        self.config = config or BON_DEFAULT
        if tradition is not None:
            _check_tradition(tradition)
        if calendar is not None:
            if tradition is not None and calendar.tradition is not tradition:
                raise ValueError(
                    f"conflicting calendar tradition {calendar.tradition.value!r} "
                    f"and explicit tradition={tradition.value!r}"
                )
            self._cal = calendar
        else:
            chosen = tradition if tradition is not None else TibetanTradition.PHUGPA
            self._cal = Calendar(chosen)
        self._losar_cache: dict[tuple[TibetanTradition, int, int], date] = {}

    def day(self, g: date) -> BonDay:
        td = self._cal.from_gregorian(g)
        year = _bon_year_from_td(td, self.config)
        is_losar = (
            td.month == self.config.year_start_horda_month
            and g == self.losar(year)
        )
        return BonDay(
            gregorian=g,
            horda=td,
            bon_year=year,
            is_losar=is_losar,
            month_names=month_name(td.month, "bon", self.config),
            month_naming=month_naming_status("bon"),
            monthly=observances(td.day),
            annual=tuple(a for a in ANNUAL_CYCLE
                         if _annual_on(a, td, is_losar, g.year)),
        )

    def days(
        self,
        start: date,
        end: date,
        *,
        observances_only: bool = False,
    ) -> tuple[BonDay, ...]:
        """Bön days over the inclusive Gregorian range ``[start, end]``.

        When ``observances_only=True``, returns only days carrying ``is_losar``,
        monthly observances or annual-cycle entries. Refuses ``datetime`` with
        ``TypeError``, inverted bounds (``start > end``) or out-of-range years with
        ``ValueError``, and propagates fail-closed unmapped-day ``ValueError``.
        """
        _check_date(start)
        _check_date(end)
        if not isinstance(observances_only, bool):
            raise TypeError(f"observances_only must be a bool, got {observances_only!r}")
        if start > end:
            raise ValueError(
                f"start date {start.isoformat()} is after end date {end.isoformat()}"
            )
        if start.year < MIN_GREGORIAN_YEAR or end.year > MAX_GREGORIAN_YEAR:
            bad = start.year if start.year < MIN_GREGORIAN_YEAR else end.year
            raise ValueError(
                f"год {bad} вне диапазона boncal: "
                f"{MIN_GREGORIAN_YEAR}..{MAX_GREGORIAN_YEAR}"
            )
        result: list[BonDay] = []
        for ordinal in range(start.toordinal(), end.toordinal() + 1):
            entry = self.day(date.fromordinal(ordinal))
            if not observances_only or entry.is_losar or entry.monthly or entry.annual:
                result.append(entry)
        return tuple(result)

    def losar(self, bon_year_number: int) -> date:
        _check_int(bon_year_number, "bon_year_number")
        key = (self._cal.tradition, self.config.year_start_horda_month, bon_year_number)
        cached = self._losar_cache.get(key)
        if cached is None:
            cached = zhang_zhung_losar(bon_year_number, self._cal, self.config)
            self._losar_cache[key] = cached
        return cached

    def published_losar_dates(self) -> Mapping[int, date]:
        return self.config.published_losar_dates

    def shen_month(self, horda_month: int, *, accept_unconfirmed: bool = False) -> int:
        return shen_month(horda_month, accept_unconfirmed=accept_unconfirmed,
                          config=self.config)


__all__ = [
    "ANNUAL_CYCLE",
    "BON_BIRTH_YEAR_BC",
    "BON_ERA_SOURCE",
    "BON_PARINIRVANA_YEAR_BC",
    "BON_YEAR_NAMES",
    "BON_YEAR_START_HORDA_MONTH",
    "EDHARMALIB_MONTH_NAMING",
    "FPYB_GANACHAKRA_DAYS",
    "JANSON_TABLE4",
    "MONTH_ANIMAL_FIRST",
    "NINEWAYS_AUSPICIOUS_DAYS",
    "NINEWAYS_MAIN_FOUR",
    "OBSERVANCES",
    "DERIVED_ZZ_LOSAR_DATES",
    "FPYB_IRON_ELEPHANT",
    "FPYB_NEW_YEAR_2022",
    "GSHEN_LO_IN_HUMAN_YEARS",
    "GSHEN_LO_SOURCE",
    "NINEWAYS_SAGES",
    "PARINIRVANA_SOURCE",
    "PUBLISHED_ANNIVERSARIES",
    "PUBLISHED_POSITION_ANCHORS",
    "PUBLISHED_ZZ_LOSAR_DATES",
    "RuleStatus",
    "SHEN_NUMBERING_CAVEAT",
    "SHEN_NUMBERING_STATUS",
    "START_SOURCE",
    "Source",
    "UnconfirmedRuleError",
    "YearName",
    "ZZ_LOSAR_SOURCE_NOISE",
    "AnnualObservance",
    "BonCalendar",
    "BonConfig",
    "BonDay",
    "BON_DEFAULT",
    "Observance",
    "PositionAnchor",
    "annual_cycle",
    "anniversary",
    "bon_year",
    "anchor_position",
    "month_name",
    "month_naming_status",
    "observances",
    "shen_month",
    "year_name",
    "zhang_zhung_losar",
]
