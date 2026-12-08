"""The public surface of the package, as a contract rather than a description.

Two different failures are caught here. ``__all__`` drifting from the attributes
means a user can import something the package never promised (or loses something
it did); a name missing from the top level means the façade only works for
somebody who knows to reach into ``boncal.bon`` - which is how the Bön entry
point sat unused behind a module path for a whole wave.

The expected set is written out literally on purpose: it is the contract, so
adding a public name must be a deliberate edit here, not a side effect.
"""
from __future__ import annotations

from pathlib import Path

import pytest

import boncal
from boncal import BonCalendar, RuleStatus, UnconfirmedRuleError, bon

PUBLIC = {
    # façades
    "Calendar", "BonCalendar", "BonConfig", "BonDay", "BON_DEFAULT",
    # the answers a caller has to be able to name to consume them
    "RuleStatus", "UnconfirmedRuleError",
    # engine types and the low-level compatibility entry points (D-3)
    "TibetanDate", "TibetanMonth", "TibetanTradition", "TibetanYear",
    "gregorian_to_tibetan", "tibetan_calendar_for_year", "tibetan_to_gregorian",
    # the data layer, and identity
    "bon", "__version__",
}

#: Methods explicitly added on the façades (`Calendar.attested_range`,
#: `Calendar.find_gregorian`, `BonCalendar.days`) must stay façade methods and never
#: leak as top-level package exports in `boncal.__all__`.
UNFROZEN_CALENDAR_METHODS = ("attested_range", "find_gregorian")
UNFROZEN_BON_METHODS = ("days",)


def test___all___is_the_contract_and_nothing_else() -> None:
    assert set(boncal.__all__) == PUBLIC


def test_every_exported_name_actually_exists() -> None:
    missing = [name for name in boncal.__all__ if not hasattr(boncal, name)]
    assert not missing


def test_the_public_names_are_reachable_without_reaching_into_submodules() -> None:
    not_visible = [name for name in PUBLIC - {"__version__"} if name not in vars(boncal)]
    assert not not_visible


def test_bon_facade_is_the_same_object_as_the_module_class() -> None:
    #: an alias that points at a copy would let the two layers answer differently.
    assert boncal.BonCalendar is boncal.bon.BonCalendar
    assert boncal.BON_DEFAULT is boncal.bon.BON_DEFAULT


def test_the_unfrozen_name_is_a_facade_method_and_not_a_new_module_export() -> None:
    """Façade methods must live on Calendar/BonCalendar and never leak to package top level."""
    for name in UNFROZEN_CALENDAR_METHODS:
        assert callable(getattr(boncal.Calendar, name)), f"{name} is not a Calendar method"
        assert not hasattr(boncal, name), f"{name} leaked to package top level"
        assert name not in boncal.__all__
    for name in UNFROZEN_BON_METHODS:
        assert callable(getattr(boncal.BonCalendar, name)), f"{name} is not a BonCalendar method"
        assert not hasattr(boncal, name), f"{name} leaked to package top level"
        assert name not in boncal.__all__


def test_the_bon_facade_does_not_claim_the_attested_range() -> None:
    """The artifacts compare Phugpa and Tsurphu. The Bön preset has its own New Year point
    and its own month numbering, so inheriting the range would attest dates nobody checked."""
    assert not hasattr(boncal.BonCalendar, "attested_range")


def test_the_package_ships_typing_information() -> None:
    #: PEP 561: the marker is what lets a consumer's mypy see our annotations. That it
    #: is shipped (not merely present in the tree) is checked on the built wheel.
    assert (Path(boncal.__file__).parent / "py.typed").is_file(), "нет py.typed в пакете"


def test_the_version_has_one_home() -> None:
    #: D-4: pyproject reads our __version__ as `dynamic`; a literal second copy would
    #: drift silently, and the wheel is the only place anybody notices.
    import re
    from pathlib import Path

    toml = Path(__file__).resolve().parent.parent / "pyproject.toml"
    project_block = re.search(r"(?m)^\[project\]$(.*?)(?=^\[)", toml.read_text(encoding="utf-8"),
                              re.S)
    assert project_block is not None
    assert not re.search(r"(?m)^version\s*=", project_block.group(1)), \
        "версия объявлена дважды: оставь только boncal.__version__"
    assert re.match(r"^\d+\.\d+\.\d+$", boncal.__version__), boncal.__version__


# ------------------------- F-06: минимальный автономный Bön smoke (публичный слой)
#
# Публичное дерево несёт этот файл, но не `test_bon.py`/`test_cli.py`: без поведенческого
# smoke публичный CI проверял бы только `Calendar`, а `BonCalendar.day()`/`losar()`/отказ
# Shen остались бы непроверенными в самостоятельной поставке (аудит F-06). Примеры —
# ОПУБЛИКОВАННЫЕ даты из пресета (source-backed), не выдуманные golden outputs; приватных
# оракулов и фикстур сверки здесь нет — тест автономен и исполняется из чистого staging.


def test_bon_day_on_every_published_losar_is_source_backed() -> None:
    """Опубликованный Бон-Новый год: `day()` узнаёт его, `losar()` возвращает ту же дату.

    Опора — `published_losar_dates` пресета (цитируемые публикации, не наши вычисления):
    каждая такая дата есть первый календарный день Хорда-12, и `is_losar` обязан быть True.
    """
    cal = BonCalendar()
    published = cal.published_losar_dates()
    assert published, "пресет не несёт опубликованных дат Нового года — smoke вакуумный"
    for bon_year, g in published.items():
        day = cal.day(g)
        assert day.is_losar, f"{g}: опубликованный Лосар не распознан как is_losar"
        assert day.bon_year == bon_year, f"{g}: bon_year {day.bon_year} != {bon_year}"
        assert day.horda.month == 12, f"{g}: Бон-Новый год — первый календарный день Хорда-12"
        assert cal.losar(bon_year) == g, f"losar({bon_year}) не совпал с опубликованной датой"


def test_bon_shen_numbering_refuses_without_opt_in_and_stays_hypothesis() -> None:
    """Shen-нумерация не ответится без явного opt-in и не выдаётся за подтверждённое правило."""
    cal = BonCalendar()
    with pytest.raises(UnconfirmedRuleError):
        cal.shen_month(8)
    assert bon.SHEN_NUMBERING_STATUS is RuleStatus.HYPOTHESIS, (
        "Shen-нумерация обязана оставаться гипотезой, а не CONFIRMED")
    proposed = cal.shen_month(8, accept_unconfirmed=True)
    assert proposed == 9  # гипотеза shen=horda+1 (обёртка 12->1), только под opt-in
