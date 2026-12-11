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
import sys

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


def test_cli_losar_mode_text_and_json() -> None:
    code, text, err = run("--losar", "2027")
    assert code == 0 and err == ""
    assert "2027-01-08" in text and "Чжанчжун-лосар" in text and "месяц 12" in text
    assert "ГИПОТЕЗА" not in text
    # 2021 opens on lunar day 2 because day 1 is skipped
    code_21, text_21, err_21 = run("--losar", "2021")
    assert code_21 == 0 and err_21 == "" and "2021-01-14" in text_21 and "день 2" in text_21
    code_j, out_j, err_j = run("--losar", "2027", "--json")
    assert code_j == 0 and err_j == ""
    data = json.loads(out_j)
    assert data["bon_year"] == 2027 and data["losar"] == "2027-01-08"
    assert data["tradition"] == "phugpa" and data["shen"] is None
    assert data["horda"]["month"] == 12 and data["horda"]["day"] == 1
    # Explicit --shen opt-in works in both text and JSON
    code_ls, text_ls, err_ls = run("--losar", "2027", "--shen")
    assert code_ls == 0 and err_ls == "" and "ГИПОТЕЗА" in text_ls and "Shen: 1" in text_ls
    code_lsj, out_lsj, err_lsj = run("--losar", "2027", "--shen", "--json")
    assert code_lsj == 0 and err_lsj == "" and json.loads(out_lsj)["shen"] == 1
    # Out-of-range year returns exit 1 cleanly
    code_oor, out_oor, err_oor = run("--losar", "2", "--json")
    assert code_oor == 1 and out_oor == "" and "3..9997" in err_oor
    # Invalid syntax returns exit 2 cleanly
    code_bad, out_bad, err_bad = run("--losar", "abc")
    assert code_bad == 2 and out_bad == "" and err_bad != ""


def test_cli_month_and_year_modes_and_shen_gate() -> None:
    code, text, err = run("--month", "2026-01")
    assert code == 0 and err == ""
    assert "2026-01 · phugpa" in text and "2026-01-19" in text and "Чжанчжун-лосар" in text
    assert "[disputed]" in text  # 10th lunar day carries its disputed status in text table too
    assert "ГИПОТЕЗА" not in text
    code_s, text_s, err_s = run("--month", "2026-01", "--shen")
    assert code_s == 0 and err_s == "" and "ГИПОТЕЗА" in text_s
    # JSON for month: 31 days vs observances-only
    code_j, out_j, err_j = run("--month", "2026-01", "--json")
    assert code_j == 0 and err_j == ""
    payload = json.loads(out_j)
    assert payload["month"] == "2026-01" and payload["observances_only"] is False
    assert len(payload["days"]) == 31
    assert all(d["shen"] is None for d in payload["days"])
    assert any(d["gregorian"] == "2026-01-19" and d["is_losar"] for d in payload["days"])
    code_sj, out_sj, err_sj = run("--month", "2026-01", "--shen", "--json")
    assert code_sj == 0 and err_sj == ""
    assert all(isinstance(d["shen"], int) for d in json.loads(out_sj)["days"])
    code_o, out_o, err_o = run("--month", "2026-01", "--observances-only", "--json")
    assert code_o == 0 and err_o == ""
    payload_o = json.loads(out_o)
    assert payload_o["observances_only"] is True
    assert 0 < len(payload_o["days"]) < 31
    assert all(d["shen"] is None for d in payload_o["days"])
    assert all(d["is_losar"] or d["monthly"] or d["annual"] for d in payload_o["days"])
    # Year mode with observances-only
    code_y, out_y, err_y = run("--year", "2026", "--observances-only", "--json")
    assert code_y == 0 and err_y == ""
    payload_y = json.loads(out_y)
    assert payload_y["year"] == 2026 and payload_y["observances_only"] is True
    assert all(d["shen"] is None for d in payload_y["days"])
    assert any(d["gregorian"] == "2026-01-19" and d["is_losar"] for d in payload_y["days"])


def test_cli_mode_conflicts_and_range_gap_errors() -> None:
    for bad_args in (
        ("2026-01-19", "--losar", "2026"),
        ("--month", "2026-01", "--year", "2026"),
        ("--losar", "2026", "--observances-only"),
        ("2026-01-19", "--observances-only"),
        ("--month", "2026-13"),
        ("--month", "2026-1"),
    ):
        code, out, err = run(*bad_args)
        assert code == 2 and out == "" and err != "", (bad_args, code, out, err)
    # Fail-closed gap day in range mode produces clean exit 1, empty stdout
    code_g, out_g, err_g = run("--tradition", "tsurphu", "--month", "1769-12", "--json")
    assert code_g == 1 and out_g == "" and "1769-12-28" in err_g


def test_cli_handles_legacy_cp1252_stdout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Default sys.stdout using cp1252 (Windows Python < 3.15 isolated mode) must not crash."""
    for argv in (["--losar", "2027"], ["2026-01-19"]):
        raw = io.BytesIO()
        wrapped = io.TextIOWrapper(raw, encoding="cp1252", errors="strict")
        monkeypatch.setattr(sys, "stdout", wrapped)
        code = main(argv)
        wrapped.flush()
        text = raw.getvalue().decode("utf-8")
        assert code == 0 and "Чжанчжун-лосар" in text, (argv, code, text)
