"""The command line is the public API seen from outside the package.

Everything the library believes about a day has to survive one round trip
through `python -m boncal`, and the hypothesis gate has to survive it too: a CLI
that prints Shen numbering "because it is interesting" would quietly undo the
opt-in that protects an unconfirmed rule.
"""
from __future__ import annotations

import io
import json
import re

import pytest

from boncal.__main__ import main

LOSAR_DAY = "2026-01-19"     # published Zhang Zhung Losar 2026, Horda 12/1
LOSAR_LINE = re.compile(r"Бонский год: \d+ · Чжанчжун-лосар\b")


def run(*argv: str) -> tuple[int, str, str]:
    out = io.StringIO()
    err = io.StringIO()
    code = main(list(argv), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


def test_the_new_year_day_is_named_by_the_cli() -> None:
    #: структурная проверка, а не подстрока: название одной из годовых отметок
    #: содержит слово «Чжанчжун-лосар», и подстрока прошла бы даже без флага Лосара.
    code, text, err = run(LOSAR_DAY)
    assert code == 0 and err == ""
    assert LOSAR_LINE.search(text), text
    assert "месяц 12" in text and "день 1" in text


def test_an_ordinary_day_is_not_called_a_new_year() -> None:
    #: обратная сторона: мутант «печатаем Лосар всегда» краснеет здесь.
    _, text, _ = run("2026-01-20")
    assert not LOSAR_LINE.search(text), text
    assert "Нумерация Shen" in text


def test_the_same_input_gives_the_same_output() -> None:
    #: determinism is a property of the CLI too, not only of the engine.
    assert run(LOSAR_DAY)[1] == run(LOSAR_DAY)[1]


def test_unconfirmed_numbering_stays_behind_a_flag() -> None:
    #: the number itself, not the mention of the question: by default the CLI says the
    #: rule is unconfirmed and shows nothing; --shen is what buys the hypothesis.
    code, quiet, _ = run(LOSAR_DAY)
    assert code == 0 and "ГИПОТЕЗА" not in quiet, quiet
    assert "не выводится" in quiet
    _, loud, _ = run(LOSAR_DAY, "--shen")
    assert "ГИПОТЕЗА" in loud, loud


def test_the_shen_warning_is_self_contained() -> None:
    """A user-visible warning must explain itself, not cite private question ids.

    Observable behaviour changed on purpose: the CLI no longer prints the internal
    identifiers ``(Q1/Q7)``; the caveat keeps its meaning and the opt-in contract.
    """
    _, quiet, _ = run(LOSAR_DAY)
    _, loud, _ = run(LOSAR_DAY, "--shen")
    for text in (quiet, loud):
        assert "Q1" not in text and "Q7" not in text, text


def test_tradition_is_a_parameter_not_a_global() -> None:
    _, phugpa, _ = run(LOSAR_DAY, "--json")
    _, tsurphu, _ = run(LOSAR_DAY, "--json", "--tradition", "tsurphu")
    assert json.loads(phugpa)["tradition"] == "phugpa"
    assert json.loads(tsurphu)["tradition"] == "tsurphu"


def test_json_carries_every_answer_the_text_uses() -> None:
    code, text, err = run("2026-02-18", "--json")
    assert code == 0 and err == ""
    payload = json.loads(text)
    assert set(payload) == {
        "annual", "bon_year", "gregorian", "horda", "is_losar", "month_naming",
        "month_names", "monthly", "shen", "tradition",
    }
    assert payload["horda"]["day"] == 1        # 18.02.2026 is Phugpa Losar, month 1 day 1
    assert payload["is_losar"] is False        # ...and not the Bön one: two new years, два счёта
    assert payload["shen"] is None
    assert json.loads(run(LOSAR_DAY, "--json")[1])["is_losar"] is True


def test_a_date_is_required_and_local_today_is_not_a_default() -> None:
    #: no implicit "today": the CLI would inherit the machine's zone, and the whole
    #: library is careful that time-of-day never enters the calculation.
    out, err = io.StringIO(), io.StringIO()
    with pytest.raises(SystemExit) as missing:
        main([], out=out, err=err)
    assert missing.value.code == 2 and out.getvalue() == "" and "ГГГГ-ММ-ДД" in err.getvalue()
    code, out_bad, err_bad = run("19.01.2026")
    assert code == 2 and out_bad == "" and "ГГГГ-ММ-ДД" in err_bad


def test_invalid_date_never_pollutes_json_stdout_and_rejects_extended_iso() -> None:
    for bad in ("bad-date", "20260119", "2026-W03-1"):
        code, out, err = run(bad, "--json")
        assert code == 2 and out == "" and "ГГГГ-ММ-ДД" in err


def test_cli_handles_gap_and_out_of_range_dates_without_traceback() -> None:
    code, out, err = run("--tradition", "tsurphu", "1287-05-21")
    assert code == 1 and out == "" and "1287-05-21" in err
    code_oor, out_oor, err_oor = run("0001-06-01", "--json")
    assert code_oor == 1 and out_oor == "" and "3..9997" in err_oor


def test_version_flag_does_not_need_a_date() -> None:
    with pytest.raises(SystemExit) as shown:
        main(["--version"])
    assert shown.value.code == 0
