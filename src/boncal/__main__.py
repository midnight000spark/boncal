"""`python -m boncal DATE` - one day, as the tradition names it.

The CLI exists to make the public surface walkable from outside the package: a
question the library cannot answer in one line is a question the API answers
badly. It is deliberately thin - every number here comes from `BonCalendar`, the
same façade the tests hold against the cited sources.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from typing import Any, TextIO

from .bon import BonCalendar, BonDay
from .engine import TibetanTradition

LOSAR_LABEL = "Чжанчжун-лосар"
SHEN_CAVEAT = "правило нумерации не подтверждено источником"
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.ASCII)


def _parser() -> argparse.ArgumentParser:
    from . import __version__

    parser = argparse.ArgumentParser(
        prog="boncal",
        description="Бонский астрологический календарь: что традиция говорит об этом дне.",
        epilog="Дата обязательна: библиотека нигде не смотрит на часы и локальную зону.",
    )
    parser.add_argument("date", nargs="?", metavar="ГГГГ-ММ-ДД", help="gregorian date, ISO")
    parser.add_argument("--tradition", choices=[t.value for t in TibetanTradition],
                        default=TibetanTradition.PHUGPA.value,
                        help="вычислительная линия ядра (по умолчанию phugpa)")
    parser.add_argument("--shen", action="store_true",
                        help="показать нумерацию Shen; это [ГИПОТЕЗА], opt-in явно")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="машинный вывод тех же полей")
    parser.add_argument("--version", action="version", version=f"boncal {__version__}")
    return parser


def _payload(day: BonDay, tradition: str, shen: int | None) -> dict[str, Any]:
    """The single source of both renderings below - no field is computed twice."""
    td = day.horda
    return {
        "gregorian": day.gregorian.isoformat(),
        "tradition": tradition,
        "horda": {"year": td.year, "month": td.month, "day": td.day,
                  "duplicated": td.is_leap_day, "leap_month": td.is_leap_month},
        "bon_year": day.bon_year,
        "is_losar": day.is_losar,
        "month_names": list(day.month_names),
        "month_naming": day.month_naming.value,
        "monthly": [{"lunar_day": o.lunar_day, "practice": o.practice,
                     "status": o.status.value, "source": o.source.url} for o in day.monthly],
        "annual": [{"title": a.title, "status": a.status.value, "source": a.source.url}
                   for a in day.annual],
        "shen": shen,
    }


def _render(payload: dict[str, Any], out: TextIO) -> None:
    horda = payload["horda"]
    print(f"{payload['gregorian']} · {payload['tradition']}", file=out)
    suffix = (" · удвоенный день" if horda["duplicated"] else "") + \
             (" · високосный месяц" if horda["leap_month"] else "")
    print(f"  Хор-позиция: год {horda['year']}, месяц {horda['month']},"
          f" день {horda['day']}{suffix}", file=out)
    print(f"  Бонский год: {payload['bon_year']}"
          + (f" · {LOSAR_LABEL}" if payload["is_losar"] else ""), file=out)
    print(f"  Месяц: {' / '.join(payload['month_names'])}"
          f" [подтверждённость: {payload['month_naming']}]", file=out)
    for mark in payload["monthly"]:
        print(f"  Отметка {mark['lunar_day']}-го дня: {mark['practice']}"
              f" [{mark['status']}] {mark['source']}", file=out)
    for position in payload["annual"]:
        print(f"  Годовой цикл: {position['title']} [{position['status']}]"
              f" {position['source']}", file=out)
    if payload["shen"] is None:
        print("  Нумерация Shen: не выводится - " + SHEN_CAVEAT + "; флаг --shen", file=out)
    else:
        print(f"  Нумерация Shen: {payload['shen']} [ГИПОТЕЗА] - " + SHEN_CAVEAT, file=out)


def main(argv: list[str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None) -> int:
    stream = out if out is not None else sys.stdout
    err_stream = err if err is not None else sys.stderr
    args = _parser().parse_args(argv)
    if args.date is None:
        msg = "нужна дата в формате ГГГГ-ММ-ДД (например 2026-01-19)"
        if err is None:
            _parser().error(msg)
        print(f"boncal: error: {msg}", file=err_stream)
        raise SystemExit(2)
    if ISO_DATE_RE.fullmatch(args.date) is None:
        print(f"boncal: нужна дата в формате ГГГГ-ММ-ДД, получено {args.date!r}", file=err_stream)
        return 2
    try:
        g = date.fromisoformat(args.date)
    except ValueError:
        print(f"boncal: нужна дата в формате ГГГГ-ММ-ДД, получено {args.date!r}", file=err_stream)
        return 2

    cal = BonCalendar(tradition=TibetanTradition(args.tradition))
    try:
        day = cal.day(g)
    except ValueError as exc:
        print(f"boncal: {exc}", file=err_stream)
        return 1
    shen: int | None = None
    if args.shen:
        shen = cal.shen_month(day.horda.month, accept_unconfirmed=True)
    payload = _payload(day, args.tradition, shen)
    if args.as_json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True), file=stream)
    else:
        _render(payload, stream)
    return 0


if __name__ == "__main__":
    sys.exit(main())
