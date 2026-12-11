"""Release gates must reject broken artifacts and unsafe publication inputs."""

from __future__ import annotations

import hashlib
import io
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

# The console-script pytest entrypoint need not put the checkout root on sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools import release  # noqa: E402


@pytest.fixture
def project(tmp_path: Path) -> Path:
    root = tmp_path / "project"
    contents = {
        "src/boncal/__init__.py": '__version__ = "1.0.0"\n',
        "src/boncal/py.typed": "",
        "LICENSE": "MIT fixture\n",
        "NOTICE": "Attribution fixture\n",
        "README.md": "English fixture\n",
        "README.ru.md": "Русский пример\n",
        "pyproject.toml": '[project]\nname = "boncal"\n',
        "docs/user-guide.md": "Guide fixture\n",
        "tools/release.py": "# maintainer tool fixture\n",
        "tests/test_example.py": "def test_example(): assert True\n",
    }
    for name, text in contents.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return root


def artifacts(root: Path, dist: Path, defect: str = "") -> None:
    dist.mkdir()
    wheel_files = release.source_files(root)
    info = "boncal-1.0.0.dist-info/"
    metadata = 'Name: boncal\nVersion: 1.0.0\nRequires-Dist: pytest>=8; extra == "dev"\n'
    if defect == "dependency":
        metadata += "Requires-Dist: requests>=2\n"
    elif defect == "conditional dependency":
        metadata += 'Requires-Dist: requests; extra == "dev" or python_version >= "3"\n'
    elif defect == "version":
        metadata = metadata.replace("Version: 1.0.0", "Version: 9.9.9")
    wheel_files[info + "METADATA"] = metadata.encode()
    wheel_files[info + "licenses/LICENSE"] = (root / "LICENSE").read_bytes()
    wheel_files[info + "licenses/NOTICE"] = (root / "NOTICE").read_bytes()
    if defect == "typing marker":
        wheel_files.pop("boncal/py.typed")
    elif defect == "source bytes":
        wheel_files["boncal/__init__.py"] += b"# corruption\n"
    elif defect == "attribution":
        wheel_files[info + "licenses/NOTICE"] = b"altered attribution"
    elif defect == "extra module":
        wheel_files["boncal/uncommitted_extra.py"] = b"value = 42\n"
    elif defect == "private member":
        wheel_files["docs" + "/state.md"] = b"private"
    with zipfile.ZipFile(dist / "boncal-1.0.0-py3-none-any.whl", "w") as wheel:
        for name, data in wheel_files.items():
            wheel.writestr(name, data)
    with tarfile.open(dist / "boncal-1.0.0.tar.gz", "w:gz") as sdist:
        for path in root.rglob("*"):
            if not path.is_file() or ".git" in path.parts:
                continue
            name = path.relative_to(root).as_posix()
            if defect == "missing guide" and name == "docs/user-guide.md":
                continue
            if defect == "missing tool" and name == "tools/release.py":
                continue
            sdist.add(path, arcname="boncal-1.0.0/" + name)
        if defect == "extra sdist":
            member = tarfile.TarInfo("boncal-1.0.0/src/boncal/uncommitted_extra.py")
            member.size = 1
            sdist.addfile(member, io.BytesIO(b"x"))
        elif defect == "symlink":
            member = tarfile.TarInfo("boncal-1.0.0/src/link")
            member.type, member.linkname = tarfile.SYMTYPE, "../../outside"
            sdist.addfile(member)
        elif defect == "path escape":
            member = tarfile.TarInfo("../outside")
            member.size = 1
            sdist.addfile(member, io.BytesIO(b"x"))


def test_clean_archives_pass(project: Path, tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    artifacts(project, dist)
    wheel, sdist = release.inspect_archives(dist, project)
    assert wheel.is_file() and sdist.is_file()


@pytest.mark.parametrize("corrupt", [None, "wheel", "sdist"])
def test_published_hashes_gate_both_installs(monkeypatch: pytest.MonkeyPatch, corrupt: str | None):
    payloads = {"wheel.whl": b"wheel fixture", "sdist.tar.gz": b"sdist fixture"}
    monkeypatch.setattr(release, "PUBLISHED_HASHES", {
        name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()
    })

    def download(url: str, timeout: int) -> io.BytesIO:
        assert timeout == 30
        name = url.rsplit("/", 1)[1]
        data = payloads[name]
        if corrupt and name.startswith(corrupt):
            data += b"corruption"
        return io.BytesIO(data)

    installed = []

    def install(archives: tuple[Path, Path], version: str) -> None:
        installed.append(([p.read_bytes() for p in archives], version))

    monkeypatch.setattr(release, "urlopen", download)
    monkeypatch.setattr(release, "install_distributions", install)
    if corrupt:
        with pytest.raises(ValueError, match="published hash mismatch"):
            release.check_published()
        assert installed == []
    else:
        release.check_published()
        assert installed == [(list(payloads.values()), "1.0.0")]


def test_published_download_failure_never_installs(monkeypatch: pytest.MonkeyPatch):
    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("download unavailable")

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("install must not run after a download failure")

    monkeypatch.setattr(release, "urlopen", fail)
    monkeypatch.setattr(release, "install_distributions", unexpected)
    with pytest.raises(OSError, match="download unavailable"):
        release.check_published()


@pytest.mark.parametrize(
    "defect",
    [
        "extra module",
        "extra sdist",
        "dependency",
        "conditional dependency",
        "version",
        "typing marker",
        "source bytes",
        "attribution",
        "private member",
        "missing guide",
        "missing tool",
        "symlink",
        "path escape",
    ],
)
def test_broken_archives_are_refused(project: Path, tmp_path: Path, defect: str) -> None:
    dist = tmp_path / "dist"
    artifacts(project, dist, defect)
    with pytest.raises(ValueError):
        release.inspect_archives(dist, project)
    assert not (tmp_path / "outside").exists()


def repository(root: Path) -> None:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "remote",
            "add",
            "origin",
            "https://github.com/midnight000spark/boncal.git",
        ],
        check=True,
    )


def test_clean_public_checkout_is_pinned(project: Path) -> None:
    repository(project)
    assert len(release.clean_commit(project)) == 40


def test_dirty_checkout_is_refused(project: Path) -> None:
    repository(project)
    (project / "README.md").write_text("dirty", encoding="utf-8")
    with pytest.raises(ValueError, match="clean checkout"):
        release.clean_commit(project)


def test_private_origin_is_refused(project: Path) -> None:
    repository(project)
    subprocess.run(
        [
            "git",
            "-C",
            str(project),
            "remote",
            "set-url",
            "origin",
            "https://example.invalid/private.git",
        ],
        check=True,
    )
    with pytest.raises(ValueError, match="public boncal"):
        release.clean_commit(project)


def test_existing_output_is_preserved(project: Path, tmp_path: Path) -> None:
    repository(project)
    output = tmp_path / "existing"
    output.mkdir()
    sentinel = output / "keep.txt"
    sentinel.write_text("keep", encoding="utf-8")
    with pytest.raises(ValueError, match="output already exists"):
        release.prepare(output, False, project)
    assert sentinel.read_text(encoding="utf-8") == "keep"


def test_draft_requires_matching_remote_tag(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(release, "git", lambda *args: "a" * 40 + "\trefs/tags/v1.0.0")
    with pytest.raises(ValueError, match="another commit"):
        release.draft_preflight(tmp_path, "b" * 40, "v1.0.0")


@pytest.mark.parametrize("existing", ["published", "draft", "later-page", "missing"])
def test_draft_preflight_checks_release_existence(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    existing: str,
) -> None:
    commit = "a" * 40
    monkeypatch.setattr(release, "git", lambda *args: commit + "\trefs/tags/v1.0.0")

    def api(argv: list[str], **kwargs: object) -> str:
        if ".permissions.push" in argv:
            return "true\n"
        assert "--paginate" in argv, "release list must include every page"
        assert any("releases?per_page=100" in arg for arg in argv)
        previous = [f"v0.0.{index}" for index in range(100)] if existing == "later-page" else []
        return "\n".join(previous + ([] if existing == "missing" else ["v1.0.0"]))

    monkeypatch.setattr(subprocess, "check_output", api)
    # The tag endpoint can see a published release while returning 404 for a draft.
    response = subprocess.CompletedProcess(
        [],
        0 if existing == "published" else 1,
        stdout="{}",
        stderr="" if existing == "published" else "gh: Not Found (HTTP 404)",
    )
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: response)
    if existing != "missing":
        with pytest.raises(ValueError, match="already exists"):
            release.draft_preflight(tmp_path, commit, "v1.0.0")
    else:
        release.draft_preflight(tmp_path, commit, "v1.0.0")


def test_prepare_refuses_files_introduced_after_snapshot(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository(project)
    output = tmp_path / "candidate"

    def planted_run(argv: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
        if "pytest" in argv:
            (cwd / "src/boncal/uncommitted_extra.py").write_text("value = 42\n", encoding="utf-8")
        elif "build" in argv:
            artifacts(cwd, Path(argv[argv.index("--outdir") + 1]))

    monkeypatch.setattr(release, "run", planted_run)
    with pytest.raises(ValueError, match="inventory differs"):
        release.prepare(output, False, project)
    assert not output.exists()
    assert not (project / "src/boncal/uncommitted_extra.py").exists()


def test_command_log_handles_legacy_console(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured = io.BytesIO()
    console = io.TextIOWrapper(captured, encoding="cp1252", errors="strict")
    monkeypatch.setattr(sys, "stdout", console)
    environments: list[dict[str, str]] = []

    def child(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        environment = kwargs.get("env")
        assert isinstance(environment, dict)
        environments.append(environment)
        return subprocess.CompletedProcess([], 0)

    monkeypatch.setattr(subprocess, "run", child)
    release.run(["python", "результат with spaces"], tmp_path)
    console.flush()
    assert b"\\u0440" in captured.getvalue()
    assert environments[0]["PYTHONIOENCODING"] == "cp1252:backslashreplace"


def test_smoke_gates_1_1_0_checks_by_version(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert "find_gregorian" in release.SMOKE
    assert "bon.days(" in release.SMOKE
    commands: list[list[str]] = []
    monkeypatch.setattr(release, "run", lambda argv, cwd, env=None: commands.append(argv))
    wheel, sdist = tmp_path / "a.whl", tmp_path / "a.tar.gz"
    wheel.write_bytes(b"")
    sdist.write_bytes(b"")
    release.install_distributions((wheel, sdist), "1.0.0")
    assert not any("--losar" in cmd for cmd in commands)
    commands.clear()
    release.install_distributions((wheel, sdist), "1.1.0")
    losar_110 = [cmd for cmd in commands if "--losar" in cmd]
    assert len(losar_110) == 2 and all("-X" in cmd and "utf8" in cmd for cmd in losar_110)
    commands.clear()
    release.install_distributions((wheel, sdist), "1.1.1")
    losar_111 = [cmd for cmd in commands if "--losar" in cmd]
    assert len(losar_111) == 2 and all("-X" not in cmd for cmd in losar_111)
