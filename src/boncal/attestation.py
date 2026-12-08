"""Which years this repository actually compared against an external engine.

``Calendar.attested_range()`` answers «for which years is there external
support», and D-9 fixed the answer's shape: a list of years, squeezed out of
the provenance headers of the comparison artifacts, never a copy of the
numbers. The reason is not taste. T18 was deferred on 20.09 precisely because a
constant in ``src/`` would have gone stale at the first re-fixture run (R35),
and a stale range is worse than no range: it is read as a promise.

So this module owns the *answer*, and the project's coverage report imports it
from here rather than growing a second implementation. One copy means the API
and the printed report cannot disagree about anything but the rendering.

What a year in the list means, precisely: at least one external line
(``caltib``, the Henning tables, ``@hnw/date-tibetan``) was compared against
our output for at least one Tibetan month or day whose **Gregorian** year it
is. It is not a claim about the calendar, and not a promise that the whole
year was verified - the grid artifacts check a single sampled year in each.
Outside the list the calculation still answers, deterministically, with no
external backing at all.

The layer reads the comparison artifacts when they sit alongside the source. An
installed wheel carries none of them (no oracle data ships), so next to this
module sits a compact generated manifest, ``attested_manifest.json``, and the
method falls back to it. The manifest holds **only** the squeezed answer - year
runs and each line's span/character - never the artifacts. Its freshness is
verified mechanically, so a stale manifest is a red check rather than a silent
promise. Only if neither the artifacts nor the manifest are present does the
method refuse - an empty list would read as «nothing is externally attested».
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

#: корень дерева: путь этого модуля минус три каталога (файл -> пакет -> src -> корень)
TREE = Path(__file__).resolve().parent.parent.parent
#: артефакты сверки лежат здесь; колесо их не несёт, и это видно по отсутствию каталога
FIXTURES = Path("tests") / "fixtures"
#: компактный манифест аттестации внутри пакета (D-14): запасной источник для колеса.
#: Производная provenance, а не «второй перечень»: пишется генератором, сверяется --check.
MANIFEST = Path(__file__).resolve().parent / "attested_manifest.json"


def _manifest_doc() -> dict[str, Any] | None:
    """The packaged manifest, or ``None`` if this copy has none."""
    if not MANIFEST.exists():
        return None
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _runs_to_years(runs: list[list[int]]) -> list[int]:
    years: list[int] = []
    for lo, hi in runs:
        years.extend(range(int(lo), int(hi) + 1))
    return years


def provenance_of(path: Path) -> dict[str, Any]:
    """The first line of an artifact is the run's passport; nowhere else can read it.

    The shipped API needs this read, and a library may not import from the project's
    private tooling. A conformance test compares this implementation with the tooling's
    on every artifact in the tree, so the duplication is guarded rather than merely noted.
    """
    return json.loads(path.read_text(encoding="utf-8").splitlines()[0])["provenance"]


def _has_fixtures(root: Path) -> bool:
    """Whether ``root/tests/fixtures`` exists and holds at least one known line artifact."""
    return (root / FIXTURES).is_dir() and any(line.fixtures(root) for line in LINES)


def fixtures_root(root: Path | None = None) -> Path:
    """Where the comparison artifacts are, or a loud failure saying they are not here."""
    base = TREE if root is None else Path(root)
    path = base / FIXTURES
    if not _has_fixtures(base):
        raise FileNotFoundError(
            f"внешняя сверка не найдена: нет артефактов сверки в {path}. Перечень лет выжимается "
            "из provenance артефактов этого репозитория; установленное колесо их не несёт и "
            "отвечает манифестом, если он поставлен с пакетом - иначе этот отказ, "
            "вне дерева проекта за вопрос отвечает docs/user-guide.md §5."
        )
    return path


@dataclass(frozen=True)
class Line:
    """One external line: which artifacts belong to it, and how its volume is counted."""

    key: str
    glob: str
    passport: str
    #: сколько традиций в одной «партии» строк (у точных линий строка удваивается по традициям)
    per_tradition: bool = True

    def fixtures(self, root: Path = TREE) -> list[Path]:
        return [p for p in sorted((root / FIXTURES).glob(self.glob)) if p.is_file()]


LINES = (
    Line("caltib (exact)", "caltib_*.jsonl", "0.3.2 MIT v2"),
    Line("tibcalendar (3-я линия)", "henning_*.jsonl", "BSD, .tmp/"),
    Line("@hnw", "hnw_*.jsonl", "2001/2006/2024-2028", per_tradition=False),
)

#: the daily line: its artifacts carry no year list in the passport, so the rows speak
DAILY_LINE = "@hnw"


def days_of(meta: dict[str, Any]) -> int | None:
    """How many lunar days the run compared, as its passport records it.

    Absent before wave 27 (the v2 digest kept months but not stripe lengths), so ``None``
    means «the passport is silent», not «zero».
    """
    raw = meta.get("days_compared")
    if raw is None:
        return None
    values = raw.values() if isinstance(raw, dict) else [raw]
    return int(sum(int(v) for v in values))


def _window_years(meta: dict[str, Any]) -> set[int]:
    """Which years a run covers.

    Not ``fixture_format.sampled_years``: its readers (``reproduce.py``, the generators'
    argv) want exactly what the passport says, and for the exact lines that is the
    **window bounds**, from which nobody may read two years instead of thirteen. The
    question here is different - coverage - and its answer is solid.
    """
    years = [int(y) for y in meta.get("years", [])]
    if meta.get("sampling") in ("grid", "keys"):
        return set(years)          # точечный перечень: сетка или ключи арбитража
    if len(years) == 2:
        return set(range(years[0], years[1] + 1))
    return set(years)


def _row_years(fs: list[Path]) -> set[int]:
    """The daily line's years are read from its rows: those passports carry no year list."""
    years: set[int] = set()
    for f in fs:
        for raw in f.read_text(encoding="utf-8").splitlines()[1:]:
            if raw.strip():
                years.add(int(json.loads(raw)["date"][:4]))
    return years


def _segments(years: set[int]) -> list[tuple[int, int]]:
    runs: list[tuple[int, int]] = []
    for year in sorted(years):
        if runs and year == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], year)
        else:
            runs.append((year, year))
    return runs


def _fmt(runs: list[tuple[int, int]]) -> str:
    return ", ".join(f"{lo}" if lo == hi else f"{lo}–{hi}" for lo, hi in runs)


def spaced(n: int) -> str:
    """Thousands separated by a thin space: the way every document in the project writes them."""
    return f"{n:,}".replace(",", " ")


def line_years(line: Line, root: Path = TREE) -> set[int]:
    """Gregorian years one external line covered, read from its artifacts' passports."""
    fs = line.fixtures(root)
    if line.key == DAILY_LINE:
        return _row_years(fs)
    years: set[int] = set()
    for f in fs:
        years |= _window_years(provenance_of(f))
    return years


def coverage_by_line(root: Path = TREE) -> list[tuple[str, str, str]]:
    """(line, coverage as segments, character of it) - only what the passports record."""
    if not _has_fixtures(root):
        doc = _manifest_doc()
        if doc is not None:
            return [(entry["key"], entry["span"], entry["character"]) for entry in doc["lines"]]
        fixtures_root(root)
    out: list[tuple[str, str, str]] = []
    for line in LINES:
        runs = _segments(line_years(line, root))
        if not runs:
            kind = "покрытия не записано"
        elif len(runs) == 1 and line.key != DAILY_LINE:
            kind = f"сплошь {runs[0][0]}–{runs[0][1]} помесячно"
        elif line.key == DAILY_LINE:
            kind = "дневная сверка выбранными окнами"
        else:
            kind = "с разрывами"
        out.append((line.key, _fmt(runs), kind))
    return out


def years_report(root: Path = TREE) -> str:
    """The `--years` text: one line per line, then the breakdown per artifact."""
    lines = [f"{key}: {span} — {kind}" for key, span, kind in coverage_by_line(root)]
    if not _has_fixtures(root):
        return "\n".join(lines)          # колесо: разбивку по артефактам дать нечем
    detail: list[str] = []
    for line in LINES:
        for f in line.fixtures(root):
            meta = provenance_of(f)
            years = _row_years([f]) if line.key == DAILY_LINE else _window_years(meta)
            runs = _segments(years)
            marker = {"dense": "сплошь", "grid": "сетка", "keys": "ключи"}.get(
                str(meta.get("sampling")), "")
            #: дни - у артефакта, а не у линии: окна одной линии перекрываются (плотная
            #: 1600-2350 накрывает и 1927-2046), и сумма дней по линии была бы мнимым числом
            days = days_of(meta)
            detail.append(f"  {f.name}: {_fmt(runs)}{' (' + marker + ')' if marker else ''}"
                          + (f" — {spaced(days)} лунных дней" if days is not None else ""))
    return "\n".join(lines + ["", *detail])


def years_runs(root: Path | None = None) -> list[tuple[int, int]]:
    """The same answer compressed into continuous runs: the manifest's form (D-14).

    Identical union to :func:`attested_years`, spelled as ``(lo, hi)`` pairs so the packaged
    manifest stays small instead of listing 1151 years; :func:`_runs_to_years` reads it back.
    One function, so the manifest and the public answer cannot disagree about segmentation.
    """
    return _segments(set(attested_years(root)))


def attested_years(root: Path | None = None) -> list[int]:
    """Gregorian years covered by at least one external line, ascending, without repeats.

    The union is the whole answer D-9 asks for: which years are closed by external
    comparison in this repository. It is deliberately not per line - «кто именно сверел
    этот год» is a further question, and giving it an answer here would be inventing a
    form the owner has not chosen.

    In-tree the answer is read from the artifacts' passports; an installed wheel has
    none, so it is answered from the packaged manifest (D-14). Only when neither is
    present does it refuse: an empty list would be the claim «nothing is attested».
    """
    base = TREE if root is None else Path(root)
    if _has_fixtures(base):
        years: set[int] = set()
        for line in LINES:
            years |= line_years(line, base)
        return sorted(years)
    doc = _manifest_doc()
    if doc is not None:
        return _runs_to_years(doc["years_runs"])
    fixtures_root(base)                  # raises with the explanation
    return []                            # pragma: no cover - unreachable
