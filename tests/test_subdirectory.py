# SPDX-License-Identifier: Apache-2.0
"""Tests for running gitnl below the repository root, against real git repositories."""

import subprocess
from unittest.mock import patch

import pytest

from gitnl.cli import main


def _run(*argv: str) -> None:
    with patch("sys.argv", ["gitnl", *argv]):
        main()


def _git(repo, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository with an NL file in docs/ that only the repo config marks as NL."""
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GITNL_API_KEY", "test-key")

    root = tmp_path / "repo"
    (root / "docs").mkdir(parents=True)
    (root / ".gitnl").mkdir()
    (root / ".gitnl" / "config").write_text(
        "[llm]\nmodel = repo-model\n[nl]\ndocs/*.rules\n", encoding="utf-8"
    )
    (root / "docs" / "agent.rules").write_text("base\n", encoding="utf-8")
    _git(root, "init", "-b", "main")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "user.email", "test@example.com")
    _git(root, "add", ".")
    _git(root, "commit", "-m", "base")
    return root


@pytest.mark.parametrize("start", [".", "docs"])
def test_diff_from_any_directory(repo, monkeypatch, capsys, start):
    (repo / "docs" / "agent.rules").write_text("changed\n", encoding="utf-8")
    monkeypatch.chdir(repo / start)

    with (
        patch("gitnl.llm.make_client"),
        patch("gitnl.llm.generate_intent", return_value="the intent") as generate,
    ):
        _run("diff")

    out = capsys.readouterr().out
    assert "+changed" in out
    assert "the intent" in out
    _, model, base, changed, diff_text = generate.call_args[0]
    assert (model, base, changed) == ("repo-model", "base\n", "changed\n")
    assert "+changed" in diff_text


@pytest.mark.parametrize("start", [".", "docs"])
def test_merge_from_any_directory(repo, monkeypatch, start):
    path = repo / "docs" / "agent.rules"
    _git(repo, "switch", "-c", "feature")
    path.write_text("theirs\n", encoding="utf-8")
    _git(repo, "commit", "-am", "theirs")
    _git(repo, "switch", "main")
    path.write_text("ours\n", encoding="utf-8")
    _git(repo, "commit", "-am", "ours")
    monkeypatch.chdir(repo / start)

    merged = {"merged_content": "merged\n", "merged_intent": "both"}
    with (
        patch("gitnl.llm.make_client"),
        patch("gitnl.llm.generate_intent", return_value="intent"),
        patch("gitnl.llm.check_intent_compatibility", return_value={"compatible": True}),
        patch("gitnl.llm.generate_merged_intent", return_value=merged),
    ):
        _run("merge", "feature")

    assert path.read_text(encoding="utf-8") == "merged\n"
    assert (repo / ".gitnl" / "merges" / "index").read_text(encoding="utf-8").startswith("docs/agent.rules ")
    assert not (repo / "docs" / ".gitnl").exists()
    assert not (repo / "docs" / "docs").exists()


def test_init_from_subdirectory_uses_the_root(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo / "docs")
    _run("init")
    assert (repo / ".gitnl" / "merges").is_dir()
    assert not (repo / "docs" / ".gitnl").exists()
    assert "gitnl initialized in ../.gitnl/" in capsys.readouterr().out


def test_diff_in_bare_repository(repo, tmp_path, monkeypatch, capsys):
    (repo / "docs" / "agent.py").write_text("x = 1\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "second")
    _git(tmp_path, "clone", "--bare", str(repo), "bare.git")
    monkeypatch.chdir(tmp_path / "bare.git")
    _run("diff", "HEAD~1", "HEAD")
    assert "+x = 1" in capsys.readouterr().out
