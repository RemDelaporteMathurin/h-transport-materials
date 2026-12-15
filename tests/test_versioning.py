"""The repository carries two kinds of tags: software tags (v1.2.0) and
database tags (data-2027.1). The package version must only follow the former,
and the package must say which database version it holds."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import h_transport_materials as htm

ROOT = Path(__file__).resolve().parents[1]


def _git(repo, *args):
    subprocess.run(
        ["git", "-c", "user.name=test", "-c", "user.email=test@example.org", "-c", "commit.gpgsign=false",
         "-c", "tag.gpgsign=false", *args],
        cwd=repo, check=True, capture_output=True,
    )


@pytest.fixture
def tagged_repo(tmp_path):
    """A repository with a software tag, then a later commit with a database tag"""
    if shutil.which("git") is None:
        pytest.skip("needs git")
    _git(tmp_path, "init", "--quiet")
    (tmp_path / "a.txt").write_text("a")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "-m", "software release")
    _git(tmp_path, "tag", "v1.2.0")
    (tmp_path / "b.txt").write_text("b")
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "--quiet", "-m", "database release")
    _git(tmp_path, "tag", "data-2027.1")
    return tmp_path


def _package_version(repo):
    """What setuptools_scm gives in repo with this project's [tool.setuptools_scm] table"""
    pytest.importorskip("setuptools_scm")
    lines = (ROOT / "pyproject.toml").read_text(encoding="utf-8").splitlines()
    start = lines.index("[tool.setuptools_scm]")
    table = [line for line in lines[start:] if not line.startswith("version_file")]
    (repo / "pyproject.toml").write_text(
        "\n".join(['[project]', 'name = "demo"', 'dynamic = ["version"]', "", *table]) + "\n", encoding="utf-8"
    )
    out = subprocess.run(
        [sys.executable, "-m", "setuptools_scm"], cwd=repo, check=True, capture_output=True, text=True
    )
    return out.stdout.strip().splitlines()[-1]


def test_package_version_ignores_database_tags(tagged_repo):
    version = _package_version(tagged_repo)
    # one commit after v1.2.0: a development version of the next software release
    assert version.startswith("1.2.1.dev1"), version
    assert "2027" not in version


def test_package_version_on_a_software_tag(tagged_repo):
    _git(tagged_repo, "tag", "v1.3.0")  # same commit as data-2027.1
    assert _package_version(tagged_repo).startswith("1.3.0")


def test_database_version_is_exposed():
    from h_transport_materials.records import loader

    assert htm.database_version == loader.load()["data_version"]
    assert isinstance(htm.database_version, str) and htm.database_version
