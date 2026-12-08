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

#: D-4 (PATCH 1.0.0 -> 1.0.1, волна 51): исправления границ 3..9997, CLI stderr/отказы,
#: строгая валидация datetime и bon.py, ускорение BonCalendar.day() и отсечение лишних
#: месяцев в tibetan_calendar_for_year(). Публичный API (§2) и математика _true_jdn неизменны.
#: Версия живёт здесь и больше нигде.
__version__ = "1.0.1"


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
