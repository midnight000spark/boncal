"""Execute the public Markdown itself; compare every published example output."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "docs" / "public" if (ROOT / "docs" / "public").is_dir() else ROOT
DOCUMENTS = (
    PUBLIC / "README.md",
    PUBLIC / "README.ru.md",
    PUBLIC / "user-guide.md" if PUBLIC != ROOT else ROOT / "docs/user-guide.md",
    ROOT / "docs/ru/user-guide.md",
)


@dataclass(frozen=True)
class Example:
    document: str
    line: int
    kind: str
    code: str
    expected: str | None


def blocks(text: str) -> list[tuple[str, str, int]]:
    result = []
    language: str | None = None
    lines: list[str] = []
    start = 0
    for number, line in enumerate(text.splitlines(), 1):
        if line.startswith("```"):
            if language is None:
                language, start, lines = line[3:].strip(), number + 1, []
            else:
                result.append((language, "\n".join(lines), start))
                language = None
        elif language is not None:
            lines.append(line)
    assert language is None, "unclosed Markdown fence"
    return result


def examples(text: str, document: str) -> list[Example]:
    fenced = blocks(text)
    result = []
    consumed: set[int] = set()
    for index, (language, body, line) in enumerate(fenced):
        if index in consumed:
            continue
        if language == "python":
            assert index + 1 < len(fenced), f"{document}:{line}: missing example output"
            following, expected, _ = fenced[index + 1]
            assert following == "console" and not expected.startswith("$ "), (
                f"{document}:{line}: Python example must have an explicit console output block"
            )
            consumed.add(index + 1)
            result.append(Example(document, line, "python", body, expected))
        elif language == "console":
            assert body.startswith("$ python -m boncal "), (
                f"{document}:{line}: orphan output or unsupported command"
            )
            command, _, expected = body.partition("\n")
            result.append(Example(document, line, "command", command[2:], expected))
        elif language == "bash":
            commands = [s.strip() for s in body.splitlines() if s.strip()]
            # Installation/development instructions remain instructions. Only complete blocks
            # made of boncal CLI calls are smoke-tested; no shell or network command is executed.
            if commands and all(s.startswith("python -m boncal ") for s in commands):
                result.extend(Example(document, line, "command", s, None) for s in commands)
    assert result, f"{document}: no executable examples found"
    return result


def run_example(example: Example) -> None:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "PYTHONIOENCODING": "utf-8"}
    if example.kind == "python":
        origin_check = (
            "import pathlib, boncal\n"
            "assert pathlib.Path(boncal.__file__).resolve().is_relative_to("
            f"{str(ROOT / 'src')!r})\n"
        )
        argv = [sys.executable, "-c", origin_check + example.code]
    else:
        argv = shlex.split(example.code)
        assert argv[:3] == ["python", "-m", "boncal"], argv
        argv[0] = sys.executable
    result = subprocess.run(
        argv,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    location = f"{example.document}:{example.line}"
    assert result.returncode == 0, f"{location}: example failed\n{result.stderr}"
    actual = result.stdout.replace("\r\n", "\n").rstrip("\n")
    assert actual, f"{location}: example produced no output"
    if example.expected is not None:
        assert actual == example.expected.rstrip("\n"), (
            f"{location}: output differs\nACTUAL:\n{actual}\nDOCUMENTED:\n{example.expected}"
        )


EXAMPLES = [
    example
    for path in DOCUMENTS
    for example in examples(path.read_text(encoding="utf-8"), str(path.relative_to(ROOT)))
]


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: f"{e.document}:{e.line}")
def test_public_example(example: Example) -> None:
    run_example(example)


def test_wrong_documented_output_is_rejected() -> None:
    text = "```python\nprint(6 * 7)\n```\n```console\n43\n```"
    case = examples(text, "wrong-output.md")[0]
    with pytest.raises(AssertionError, match="output differs"):
        run_example(case)


def test_missing_output_is_rejected() -> None:
    with pytest.raises(AssertionError, match="missing example output"):
        examples("```python\nprint(42)\n```", "missing-output.md")


def test_broken_code_is_rejected() -> None:
    case = examples("```python\nraise ValueError('broken')\n```\n```console\n42\n```", "broken.md")[
        0
    ]
    with pytest.raises(AssertionError, match="example failed"):
        run_example(case)
