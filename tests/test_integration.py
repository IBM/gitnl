# SPDX-License-Identifier: Apache-2.0
"""Integration tests that run gitnl against real temporary git repositories.

The LLM is never called here: these scenarios only use code-file diffs and
NL files that need no semantic merge. No endpoint or API key is required.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from gitnl.cli import main


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")
    (tmp_path / ".gitnl").mkdir()
    (tmp_path / ".gitnl" / "config").write_text(
        "[llm]\nendpoint = https://example.invalid\nmodel = test-model\n", encoding="utf-8"
    )
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    return tmp_path


def _run(repo: Path, monkeypatch: pytest.MonkeyPatch, *args: str) -> None:
    monkeypatch.chdir(repo)
    monkeypatch.setattr(sys, "argv", ["gitnl", *args])
    main()


def test_diff_of_code_file_from_root(repo: Path, monkeypatch, capsys) -> None:
    """A changed code file produces a normal git diff without an LLM."""
    source = repo / "main.py"
    source.write_text("print('base')\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    source.write_text("print('changed')\n", encoding="utf-8")

    _run(repo, monkeypatch, "diff")

    out = capsys.readouterr().out
    assert "print('changed')" in out


def test_passthrough_keeps_git_exit_code(repo: Path, monkeypatch) -> None:
    """Commands gitnl does not handle keep git's exit code."""
    monkeypatch.chdir(repo)
    monkeypatch.setattr(sys, "argv", ["gitnl", "rev-parse", "--verify", "missing-ref"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code != 0


def test_merge_refusal_leaves_worktree_untouched(repo: Path, monkeypatch, capsys) -> None:
    """Local changes make git refuse the merge; nothing is changed."""
    (repo / "main.py").write_text("base\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "checkout", "-qb", "feature")
    (repo / "main.py").write_text("theirs\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "theirs")
    _git(repo, "checkout", "-q", "-")
    (repo / "main.py").write_text("local edit\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exc:
        _run(repo, monkeypatch, "merge", "feature")

    assert exc.value.code == 1
    assert "Your local changes" in capsys.readouterr().err
    assert not (repo / ".git" / "MERGE_HEAD").exists()
    assert (repo / "main.py").read_text(encoding="utf-8") == "local edit\n"


def test_merge_accepts_nl_file_changed_only_on_incoming_branch(
    repo: Path, monkeypatch
) -> None:
    """An NL file changed only on the incoming branch is merged without an LLM."""
    (repo / "README.md").write_text("base\n", encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-qm", "base")
    _git(repo, "checkout", "-qb", "feature")
    (repo / "README.md").write_text("incoming\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "incoming")
    _git(repo, "checkout", "-q", "-")

    head_before = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    _run(repo, monkeypatch, "merge", "feature")

    assert (repo / "README.md").read_text(encoding="utf-8") == "incoming\n"
    head_after = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=repo, text=True
    ).strip()
    assert head_after != head_before
