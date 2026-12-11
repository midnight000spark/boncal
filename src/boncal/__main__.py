"""`python -m boncal DATE` - one day, a month/year, or Losar, as the tradition names it.

The CLI exists to make the public surface walkable from outside the package: a
question the library cannot answer in one line is a question the API answers
badly. It is deliberately thin - every number here comes from `BonCalendar`, the
same façade the tests hold against the cited sources.
"""
from __future__ import annotations

import argparse
import calendar as _calendar
import json
import re
import sys
from datetime import date
from typing import Any, TextIO

from .bon import BonCalendar, BonDay
from .calendar import MAX_GREGORIAN_YEAR, MIN_GREGORIAN_YEAR
from .engine import TibetanTradition

LOSAR_LABEL = "Чжанчжун-лосар"
SHEN_CAVEAT = "правило нумерации не подтверждено источником"
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$", re.ASCII)
ISO_MONTH_RE = re.compile(r"^\d{4}-\d{2}$", re.ASCII)
YEAR_RE = re.compile(r"^\d{1,4}$", re.ASCII)


def _parser() -> argparse.ArgumentParser:
    from . import __version__

    parser = argparse.ArgumentParser(
        prog="boncal",
        description="Бонский астрологический календарь: что традиция говорит об этом дне.",
        epilog="Дата обязательна: библиотека нигде не смотрит на часы и локальную зону.",
    )
    parser.add_argument("date", nargs="?", metavar="ГГГГ-ММ-ДД", help="gregorian date, ISO")
    parser.add_argument("--losar", metavar="ГГГГ",
                        help="дата Чжанчжун-лосара указанного бонского года")
    parser.add_argument("--month", metavar="ГГГГ-ММ",
                        help="календарь григорианского месяца")
    parser.add_argument("--year", metavar="ГГГГ",
                        help="календарь григорианского года")
    parser.add_argument("--observances-only", action="store_true",
                        help="оставить только особые дни (с --month или --year)")
    parser.add_argument("--tradition", choices=[t.value for t in TibetanTradition],
                        default=TibetanTradition.PHUGPA.value,
                        help="вычислительная линия ядра (по умолчанию phugpa)")
    parser.add_argument("--shen", action="store_true",
                        help="показать нумерацию Shen; это [ГИПОТЕЗА], opt-in явно")
    parser.add_argument("--json", action="store_true", dest="as_json",
                        help="машинный вывод тех же полей")
    parser.add_argument("--version", action="version", version=f"boncal {__version__}")
    return parser


def _horda_dict(day: BonDay) -> dict[str, Any]:
    td = day.horda
    return {
        "year": td.year,
        "month": td.month,
        "day": td.day,
        "duplicated": td.is_leap_day,
        "leap_month": td.is_leap_month,
    }


def _payload(day: BonDay, tradition: str, shen: int | None) -> dict[str, Any]:
    """The single source of both renderings below - no field is computed twice."""
    return {
        "gregorian": day.gregorian.isoformat(),
        "tradition": tradition,
        "horda": _horda_dict(day),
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


def _render_losar(payload: dict[str, Any], out: TextIO) -> None:
    horda = payload["horda"]
    suffix = (" · удвоенный день" if horda["duplicated"] else "") + \
             (" · високосный месяц" if horda["leap_month"] else "")
    print(f"{payload['losar']} · {payload['tradition']} · {LOSAR_LABEL}"
          f" (бонский год {payload['bon_year']})", file=out)
    print(f"  Хор-позиция: год {horda['year']}, месяц {horda['month']},"
          f" день {horda['day']}{suffix}", file=out)
    if payload["shen"] is not None:
        print(f"  Нумерация Shen: {payload['shen']} [ГИПОТЕЗА] - " + SHEN_CAVEAT, file=out)


def _render_range(
    header: str,
    tradition: str,
    days_payload: list[dict[str, Any]],
    out: TextIO,
    *,
    observances_only: bool,
    show_shen: bool,
) -> None:
    note = " · только особые дни" if observances_only else ""
    print(f"{header} · {tradition}{note}", file=out)
    if show_shen:
        print(f"  Нумерация Shen [ГИПОТЕЗА] - {SHEN_CAVEAT}", file=out)
    for item in days_payload:
        h = item["horda"]
        flags = ("+" if h["duplicated"] else "") + ("в" if h["leap_month"] else "")
        horda_str = f"{h['year']}-{h['month']:02d}-{h['day']:02d}{flags}"
        shen_str = f"  Shen {item['shen']:>2}" if show_shen and item["shen"] is not None else ""
        marks: list[str] = []
        if item["is_losar"]:
            marks.append(LOSAR_LABEL)
        marks.extend(
            f"{a['title']} [{a['status']}]" if a["status"] != "confirmed" else a["title"]
            for a in item["annual"]
        )
        marks.extend(
            f"{m['lunar_day']}-й: {m['practice']} [{m['status']}]"
            if m["status"] != "confirmed"
            else f"{m['lunar_day']}-й: {m['practice']}"
            for m in item["monthly"]
        )
        tail = f"  | {'; '.join(marks)}" if marks else ""
        print(f"  {item['gregorian']}  Хор {horda_str:<12}{shen_str}{tail}", file=out)


def _check_year_bounds(year: int) -> None:
    if not MIN_GREGORIAN_YEAR <= year <= MAX_GREGORIAN_YEAR:
        raise ValueError(
            f"год {year} вне диапазона boncal: "
            f"{MIN_GREGORIAN_YEAR}..{MAX_GREGORIAN_YEAR}"
        )


def _run_losar(
    cal: BonCalendar, raw_year: str, tradition: str, *, show_shen: bool, as_json: bool,
    stream: TextIO, err_stream: TextIO,
) -> int:
    if YEAR_RE.fullmatch(raw_year) is None:
        print(f"boncal: нужен год в формате ГГГГ, получено {raw_year!r}", file=err_stream)
        return 2
    bon_y = int(raw_year)
    try:
        losar_date = cal.losar(bon_y)
        day = cal.day(losar_date)
    except ValueError as exc:
        print(f"boncal: {exc}", file=err_stream)
        return 1
    shen = cal.shen_month(day.horda.month, accept_unconfirmed=True) if show_shen else None
    payload = {
        "bon_year": bon_y,
        "horda": _horda_dict(day),
        "losar": losar_date.isoformat(),
        "shen": shen,
        "tradition": tradition,
    }
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True), file=stream)
    else:
        _render_losar(payload, stream)
    return 0


def _run_range(
    cal: BonCalendar, start: date, end: date, header: str, key: str, value: str | int,
    tradition: str, *, observances_only: bool, show_shen: bool, as_json: bool,
    stream: TextIO, err_stream: TextIO,
) -> int:
    try:
        entries = cal.days(start, end, observances_only=observances_only)
    except ValueError as exc:
        print(f"boncal: {exc}", file=err_stream)
        return 1
    days_payload = [
        _payload(
            entry,
            tradition,
            cal.shen_month(entry.horda.month, accept_unconfirmed=True) if show_shen else None,
        )
        for entry in entries
    ]
    if as_json:
        body: dict[str, Any] = {
            key: value,
            "days": days_payload,
            "observances_only": observances_only,
            "tradition": tradition,
        }
        print(json.dumps(body, ensure_ascii=False, sort_keys=True), file=stream)
    else:
        _render_range(
            header,
            tradition,
            days_payload,
            stream,
            observances_only=observances_only,
            show_shen=show_shen,
        )
    return 0


def _ensure_utf8_stream(stream: TextIO) -> None:
    """Reconfigure default stdio streams whose encoding cannot represent Russian CLI output."""
    encoding = getattr(stream, "encoding", None)
    if not encoding:
        return
    try:
        "Ч·".encode(encoding)
    except (LookupError, UnicodeEncodeError):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="backslashreplace")


def main(argv: list[str] | None = None, out: TextIO | None = None,
         err: TextIO | None = None) -> int:
    stream = out if out is not None else sys.stdout
    err_stream = err if err is not None else sys.stderr
    if out is None:
        _ensure_utf8_stream(stream)
    if err is None:
        _ensure_utf8_stream(err_stream)
    args = _parser().parse_args(argv)
    active_modes = sum(
        opt is not None for opt in (args.date, args.losar, args.month, args.year)
    )
    if active_modes == 0:
        msg = "нужна дата в формате ГГГГ-ММ-ДД (например 2026-01-19)"
        if err is None:
            _parser().error(msg)
        print(f"boncal: error: {msg}", file=err_stream)
        raise SystemExit(2)
    if active_modes > 1:
        print(
            "boncal: укажите ровно один режим: ГГГГ-ММ-ДД, --losar, --month или --year",
            file=err_stream,
        )
        return 2
    if args.observances_only and args.month is None and args.year is None:
        print("boncal: --observances-only используется только с --month или --year",
              file=err_stream)
        return 2

    cal = BonCalendar(tradition=TibetanTradition(args.tradition))
    if args.losar is not None:
        return _run_losar(
            cal, args.losar, args.tradition, show_shen=args.shen, as_json=args.as_json,
            stream=stream, err_stream=err_stream,
        )
    if args.month is not None:
        if ISO_MONTH_RE.fullmatch(args.month) is None:
            print(f"boncal: нужен месяц в формате ГГГГ-ММ, получено {args.month!r}",
                  file=err_stream)
            return 2
        y_str, m_str = args.month.split("-")
        y, m = int(y_str), int(m_str)
        if not 1 <= m <= 12:
            print(f"boncal: нужен месяц в формате ГГГГ-ММ, получено {args.month!r}",
                  file=err_stream)
            return 2
        try:
            _check_year_bounds(y)
        except ValueError as exc:
            print(f"boncal: {exc}", file=err_stream)
            return 1
        last = _calendar.monthrange(y, m)[1]
        return _run_range(
            cal, date(y, m, 1), date(y, m, last), args.month, "month", args.month,
            args.tradition, observances_only=args.observances_only, show_shen=args.shen,
            as_json=args.as_json, stream=stream, err_stream=err_stream,
        )
    if args.year is not None:
        if YEAR_RE.fullmatch(args.year) is None:
            print(f"boncal: нужен год в формате ГГГГ, получено {args.year!r}", file=err_stream)
            return 2
        y = int(args.year)
        try:
            _check_year_bounds(y)
        except ValueError as exc:
            print(f"boncal: {exc}", file=err_stream)
            return 1
        return _run_range(
            cal, date(y, 1, 1), date(y, 12, 31), str(y), "year", y, args.tradition,
            observances_only=args.observances_only, show_shen=args.shen,
            as_json=args.as_json, stream=stream, err_stream=err_stream,
        )

    if ISO_DATE_RE.fullmatch(args.date) is None:
        print(f"boncal: нужна дата в формате ГГГГ-ММ-ДД, получено {args.date!r}", file=err_stream)
        return 2
    try:
        g = date.fromisoformat(args.date)
    except ValueError:
        print(f"boncal: нужна дата в формате ГГГГ-ММ-ДД, получено {args.date!r}", file=err_stream)
        return 2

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
