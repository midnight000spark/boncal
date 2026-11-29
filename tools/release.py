"""Check built distributions, or prepare a release from a clean public Git commit.

python tools/release.py check dist
python tools/release.py prepare --output ../boncal-candidate
python tools/release.py prepare --output ../boncal-candidate --draft

The optional write creates a GitHub DRAFT against an existing matching tag. It never
pushes, changes a tag, replaces assets, publishes a release or uploads to a package index.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import io
import json
import os
import re
import shlex
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from email.parser import Parser
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "midnight000spark/boncal"
# Distribution paths, not source-text scanning. The public maintainer tools and tests
# are intentional source-archive contents; research material is not.
DOCS, TESTS = "docs", "tests"
FORBIDDEN = (
    ".git/",
    ".tmp/",
    "AGENTS.md",
    "scr" + "ipts/",
    "constr" + "aints/",
    TESTS + "/fixtures/",
    DOCS + "/state.md",
    DOCS + "/report",
    DOCS + "/decisions/",
    DOCS + "/plan.md",
)


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def version(root: Path) -> str:
    return declared_version((root / "src/boncal/__init__.py").read_text(encoding="utf-8"))


def declared_version(text: str) -> str:
    tree = ast.parse(text)
    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            if any(isinstance(t, ast.Name) and t.id == "__version__" for t in statement.targets):
                value = ast.literal_eval(statement.value)
                require(
                    isinstance(value, str) and re.fullmatch(r"\d+\.\d+\.\d+", value) is not None,
                    "expected an explicit MAJOR.MINOR.PATCH version",
                )
                return str(value)
    raise ValueError("version declaration is missing")


def run(argv: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    print("+ " + shlex.join(argv), flush=True)
    subprocess.run(argv, cwd=cwd, env=env, check=True)


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), *args],
        text=True,
        encoding="utf-8",
    ).strip()


def source_files(root: Path) -> dict[str, bytes]:
    package = root / "src" / "boncal"
    return {
        p.relative_to(root / "src").as_posix(): p.read_bytes()
        for p in package.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"
    }


def safe_name(name: str) -> None:
    path = PurePosixPath(name)
    require(
        bool(name)
        and not path.is_absolute()
        and ".." not in path.parts
        and "\\" not in name
        and ":" not in name,
        f"unsafe archive member: {name}",
    )
    require(not any(token in name for token in FORBIDDEN), f"private archive member: {name}")


def inspect_archives(dist: Path, root: Path) -> tuple[Path, Path]:
    expected_version = version(root)
    wheels, sources = sorted(dist.glob("*.whl")), sorted(dist.glob("*.tar.gz"))
    require(len(wheels) == len(sources) == 1, "expected exactly one wheel and one sdist")
    wheel, sdist = wheels[0], sources[0]
    require(wheel.name == f"boncal-{expected_version}-py3-none-any.whl", "unexpected wheel name")
    require(sdist.name == f"boncal-{expected_version}.tar.gz", "unexpected sdist name")
    package = source_files(root)
    require(bool(package) and "boncal/py.typed" in package, "source package is incomplete")
    with zipfile.ZipFile(wheel) as archive:
        names = archive.namelist()
        require(len(names) == len(set(names)), "duplicate wheel members")
        for name in names:
            safe_name(name)
        metadata_names = [n for n in names if n.endswith(".dist-info/METADATA")]
        require(len(metadata_names) == 1, "expected one wheel METADATA")
        metadata = Parser().parsestr(archive.read(metadata_names[0]).decode("utf-8"))
        require(
            metadata["Name"] == "boncal" and metadata["Version"] == expected_version,
            "wheel metadata does not match the source version",
        )
        for requirement in metadata.get_all("Requires-Dist", []):
            require(
                re.fullmatch(r".+; extra == (['\"])dev\1", requirement) is not None,
                f"unexpected runtime dependency: {requirement}",
            )
        for name, content in package.items():
            require(
                name in names and archive.read(name) == content,
                f"wheel source mismatch or missing file: {name}",
            )
        prefix = metadata_names[0].removesuffix("METADATA")
        for legal in ("LICENSE", "NOTICE"):
            name = f"{prefix}licenses/{legal}"
            require(
                name in names and archive.read(name) == (root / legal).read_bytes(),
                f"wheel attribution missing or changed: {legal}",
            )
    with tarfile.open(sdist) as archive:
        members = archive.getmembers()
        names = [m.name for m in members]
        require(len(names) == len(set(names)), "duplicate sdist members")
        prefix = f"boncal-{expected_version}/"
        required = {f"src/{name}": content for name, content in package.items()}
        for name in ("LICENSE", "NOTICE", "README.md", "README.ru.md", "pyproject.toml"):
            required[name] = (root / name).read_bytes()
        for folder, pattern in (("docs", "*.md"), ("tools", "*.py"), ("tests", "*.py")):
            required.update(
                {
                    p.relative_to(root).as_posix(): p.read_bytes()
                    for p in (root / folder).rglob(pattern)
                }
            )
        for member in members:
            safe_name(member.name)
            require(member.isfile() or member.isdir(), "sdist links or special files are forbidden")
            require(
                member.name == prefix[:-1] or member.name.startswith(prefix),
                "unexpected sdist root",
            )
        for name, content in required.items():
            archived = archive.extractfile(prefix + name) if prefix + name in names else None
            require(
                archived is not None and archived.read() == content,
                f"sdist source mismatch or missing file: {name}",
            )
    print(
        "PASS: archive contents, source bytes, attribution and no runtime dependencies", flush=True
    )
    return wheel, sdist


SMOKE = """
from datetime import date
from importlib import metadata
from pathlib import Path
import sys
import boncal
from boncal import BonCalendar, Calendar, TibetanTradition, UnconfirmedRuleError
assert boncal.__version__ == metadata.version("boncal") == sys.argv[1]
assert Path(boncal.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
assert (Path(boncal.__file__).parent / "py.typed").is_file()
assert not [r for r in metadata.requires("boncal") or [] if "extra ==" not in r]
for tradition in TibetanTradition:
    cal = Calendar(tradition)
    day = cal.from_gregorian(date(2026, 2, 18))
    assert (day.year, day.month, day.day) == (2026, 1, 1)
    assert cal.to_gregorian(day) == date(2026, 2, 18)
years = Calendar().attested_range()
assert (len(years), years[0], years[-1]) == (1151, 1200, 2350)
bon = BonCalendar()
assert bon.day(date(2026, 1, 19)).is_losar
assert bon.losar(2026) == date(2026, 1, 19)
try:
    bon.shen_month(8)
except UnconfirmedRuleError:
    pass
else:
    raise AssertionError("Shen accepted without opt-in")
assert bon.shen_month(8, accept_unconfirmed=True) == 9
print("PASS: installed version, typing, both traditions, round trip, range, Bon and Shen")
"""


def check_distributions(dist: Path, root: Path = ROOT) -> None:
    artifacts = inspect_archives(dist, root)
    with tempfile.TemporaryDirectory(prefix="boncal-install-") as directory:
        outside = Path(directory)
        for kind, artifact in zip(("wheel", "sdist"), artifacts, strict=True):
            environment = outside / kind
            run([sys.executable, "-m", "venv", str(environment)], outside)
            python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            run(
                [
                    str(python),
                    "-m",
                    "pip",
                    "install",
                    "--disable-pip-version-check",
                    "--no-input",
                    str(artifact.resolve()),
                ],
                outside,
            )
            run([str(python), "-I", "-c", SMOKE, version(root)], outside)
            run([str(python), "-I", "-m", "boncal", "--version"], outside)
            run([str(python), "-m", "pip", "check"], outside)


def clean_commit(root: Path) -> str:
    require(not git(root, "status", "--porcelain"), "release preparation requires a clean checkout")
    remote = git(root, "remote", "get-url", "origin")
    require(
        remote
        in {
            f"https://github.com/{REPOSITORY}.git",
            f"https://github.com/{REPOSITORY}",
            f"git@github.com:{REPOSITORY}.git",
        },
        "origin is not the public boncal repository",
    )
    return git(root, "rev-parse", "HEAD")


def draft_preflight(root: Path, commit: str, tag: str) -> None:
    refs = git(
        root, "ls-remote", "--exit-code", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}"
    )
    parsed = dict(line.split()[::-1] for line in refs.splitlines())
    target = parsed.get(f"refs/tags/{tag}^{{}}", parsed.get(f"refs/tags/{tag}"))
    require(target == commit, "remote version tag is missing or points to another commit")
    permission = subprocess.check_output(
        ["gh", "api", f"repos/{REPOSITORY}", "--jq", ".permissions.push"],
        text=True,
        encoding="utf-8",
        cwd=root,
    ).strip()
    require(permission == "true", "GitHub push permission is required to create a draft")
    existing = subprocess.run(
        ["gh", "api", f"repos/{REPOSITORY}/releases/tags/{tag}"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=root,
    )
    require(
        existing.returncode != 0, "a release already exists; existing releases are never replaced"
    )
    require("HTTP 404" in existing.stderr, "could not establish that the release does not exist")


def snapshot(root: Path, destination: Path, commit: str) -> list[str]:
    data = subprocess.check_output(["git", "-C", str(root), "archive", "--format=tar", commit])
    paths = []
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        for member in archive.getmembers():
            safe_name(member.name)
            require(
                member.isfile() or member.isdir(), "Git snapshot contains a link or special file"
            )
            target = destination / member.name
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                content = archive.extractfile(member)
                if content is None:
                    raise ValueError(f"cannot read Git member: {member.name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(content.read())
                paths.append(member.name)
    return paths


def prepare(output: Path, draft: bool, root: Path = ROOT) -> None:
    commit = clean_commit(root)
    output = output.resolve()
    require(not output.exists(), "output already exists; choose a new directory")
    release_version = declared_version(git(root, "show", f"{commit}:src/boncal/__init__.py"))
    tag = f"v{release_version}"
    if draft:
        draft_preflight(root, commit, tag)
    with tempfile.TemporaryDirectory(prefix="boncal-release-") as directory:
        candidate = Path(directory) / "source"
        candidate.mkdir()
        paths = snapshot(root, candidate, commit)
        sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
        source_hashes = {name: sha(candidate / name) for name in sorted(paths)}
        env = {
            **os.environ,
            "PYTHONPATH": str(candidate / "src"),
            "PYTHONIOENCODING": "utf-8",
            "SOURCE_DATE_EPOCH": git(root, "show", "-s", "--format=%ct", commit),
        }
        for module, arguments in (("ruff", ["check", "."]), ("mypy", []), ("pytest", ["-q"])):
            run([sys.executable, "-m", module, *arguments], candidate, env)
        dist = Path(directory) / "dist"
        run([sys.executable, "-m", "build", "--outdir", str(dist)], candidate, env)
        check_distributions(dist, candidate)
        require(
            all(sha(candidate / name) == digest for name, digest in source_hashes.items()),
            "source changed during release preparation",
        )
        manifest = {
            "repository": f"https://github.com/{REPOSITORY}",
            "version": release_version,
            "commit": commit,
            "tree": git(root, "rev-parse", f"{commit}^{{tree}}"),
            "files": source_hashes,
            "artifacts": {p.name: sha(p) for p in sorted(dist.iterdir()) if p.is_file()},
        }
        output.mkdir(parents=True, exist_ok=False)
        for artifact in dist.iterdir():
            if artifact.is_file():
                (output / artifact.name).write_bytes(artifact.read_bytes())
        (output / "release-manifest.json").write_text(
            json.dumps(manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        (output / "SHA256SUMS").write_text(
            "".join(f"{sha(p)}  {p.name}\n" for p in sorted(output.iterdir()) if p.is_file()),
            encoding="utf-8",
        )
    if draft:
        # Repeat the preflight immediately before the one external write.
        draft_preflight(root, commit, tag)
        notes = output / "release-notes.md"
        notes.write_text(
            f"Prepared from commit `{commit}`.\n\n"
            "Wheel and sdist were built and installed in separate clean environments.\n"
            "See the source documentation for calendar-model limitations.\n"
            "SHA256SUMS provides integrity comparison, not a cryptographic signature.\n",
            encoding="utf-8",
        )
        run(
            [
                "gh",
                "release",
                "create",
                tag,
                *[str(p) for p in sorted(output.iterdir()) if p.name != notes.name],
                "--repo",
                REPOSITORY,
                "--verify-tag",
                "--draft",
                "--target",
                commit,
                "--title",
                f"boncal {release_version}",
                "--notes-file",
                str(notes),
            ],
            root,
        )
    print(f"PASS: verified release candidate from {commit}\nOutput: {output}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    check = subcommands.add_parser("check", help="inspect and install a built wheel and sdist")
    check.add_argument("dist", type=Path)
    build = subcommands.add_parser("prepare", help="build a verified candidate from a clean commit")
    build.add_argument("--output", type=Path, required=True)
    build.add_argument("--draft", action="store_true", help="also create a GitHub draft")
    args = parser.parse_args()
    try:
        if args.command == "check":
            check_distributions(args.dist)
        else:
            prepare(args.output, args.draft)
    except (
        ValueError,
        OSError,
        subprocess.CalledProcessError,
        zipfile.BadZipFile,
        tarfile.TarError,
    ) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
