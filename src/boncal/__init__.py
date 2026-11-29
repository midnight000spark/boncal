"""boncal — Bon astrological calendar calculations.

The computational core is the Phugpa/Tsurphu engine (exact rational
arithmetic, no ephemeris), vendored from dorjeduck/tibcal under the MIT
License. See NOTICE.

Bon-specific conventions (nomenclature, New Year point, month numbering) are
introduced only from verified rules; rules no source states outright are tracked
as open questions and never answered silently.
"""

from __future__ import annotations

from . import bon
from .bon import (
    BON_DEFAULT,
    BonCalendar,
    BonConfig,
    BonDay,
    RuleStatus,
    UnconfirmedRuleError,
)
from .calendar import Calendar
from .engine import (
    TibetanDate,
    TibetanMonth,
    TibetanTradition,
    TibetanYear,
    gregorian_to_tibetan,
    tibetan_calendar_for_year,
    tibetan_to_gregorian,
)

#: D-4 (AMENDMENT 06.11.2026), ступень MAJOR: 0.4.0 -> 1.0.0 - завершены M2 (граница
#: применимости объявлена в API, D-9/D-14) и M3 (вопрос Shen завершён исходом (б):
#: гипотеза под постоянным явным opt-in). Поведение, сигнатуры и ответы не менялись.
#: Версия живёт здесь и больше нигде.
__version__ = "1.0.0"


__all__ = [
    "Calendar",
    "BonCalendar",
    "BonConfig",
    "BonDay",
    "BON_DEFAULT",
    "RuleStatus",
    "UnconfirmedRuleError",
    "bon",
    "TibetanDate",
    "TibetanMonth",
    "TibetanTradition",
    "TibetanYear",
    "gregorian_to_tibetan",
    "tibetan_calendar_for_year",
    "tibetan_to_gregorian",
    "__version__",
]
