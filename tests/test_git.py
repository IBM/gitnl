# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.git — subprocess wrappers with mocked subprocess.run."""

import subprocess
from unittest.mock import MagicMock, call, patch

import pytest

from gitnl.git import (
    GitError,
    apply_patch,
    get_changed_files,
    get_diff,
    get_file_at_ref,
    get_merge_base,
    run_git,
)


def _mock_run(returncode=0, stdout="", stderr=""):
    """Return a mock CompletedProcess."""
    result = MagicMock()
    result.returncode = returncode
    result.stdout = stdout
    result.stderr = stderr
    return result


# ---------------------------------------------------------------------------
# run_git
# ---------------------------------------------------------------------------


@patch("gitnl.git.subprocess.run")
def test_run_git_success(mock_run):
    mock_run.return_value = _mock_run(stdout="abc123\n")
    result = run_git("rev-parse", "HEAD")
    assert result == "abc123"
    mock_run.assert_called_once()


@patch("gitnl.git.subprocess.run")
def test_run_git_failure_raises(mock_run):
    mock_run.return_value = _mock_run(returncode=1, stderr="fatal: bad revision")
    with pytest.raises(GitError, match="fatal: bad revision"):
        run_git("log", "--oneline", "bad-ref")


# ---------------------------------------------------------------------------
# get_merge_base
# ---------------------------------------------------------------------------


@patch("gitnl.git.subprocess.run")
def test_get_merge_base(mock_run):
    sha = "deadbeef" * 5
    mock_run.return_value = _mock_run(stdout=sha + "\n")
    result = get_merge_base("main", "feature")
    args_used = mock_run.call_args[0][0]
    assert args_used == ["git", "merge-base", "main", "feature"]
    assert result == sha


# ---------------------------------------------------------------------------
# get_file_at_ref
# ---------------------------------------------------------------------------


@patch("gitnl.git.subprocess.run")
def test_get_file_at_ref_exists(mock_run):
    mock_run.return_value = _mock_run(stdout="file content here")
    result = get_file_at_ref("HEAD", "README.md")
    assert result == "file content here"


@patch("gitnl.git.subprocess.run")
def test_get_file_at_ref_missing(mock_run):
    """Exit code 128 means the path doesn't exist at that ref — return None."""
    mock_run.return_value = _mock_run(returncode=128, stderr="fatal: not found")
    result = get_file_at_ref("HEAD", "nonexistent.md")
    assert result is None


# ---------------------------------------------------------------------------
# get_changed_files
# ---------------------------------------------------------------------------


@patch("gitnl.git.subprocess.run")
def test_get_changed_files(mock_run):
    mock_run.return_value = _mock_run(stdout="README.md\nsrc/main.py\n")
    result = get_changed_files("main", "feature")
    args_used = mock_run.call_args[0][0]
    assert "--name-only" in args_used
    assert "main" in args_used
    assert "feature" in args_used
    assert result == ["README.md", "src/main.py"]


# ---------------------------------------------------------------------------
# apply_patch
# ---------------------------------------------------------------------------


@patch("gitnl.git.os.unlink")
@patch("gitnl.git.subprocess.run")
def test_apply_patch_check_fails(mock_run, mock_unlink):
    """--check failure raises GitError; second git apply call must NOT happen."""
    mock_run.return_value = _mock_run(returncode=1, stderr="patch does not apply")
    with pytest.raises(GitError, match="patch does not apply"):
        apply_patch("--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n")
    # Only one subprocess.run call (the --check), not two
    assert mock_run.call_count == 1


@patch("gitnl.git.os.unlink")
@patch("gitnl.git.subprocess.run")
def test_apply_patch_success(mock_run, mock_unlink):
    """--check passes then git apply runs."""
    # First call (--check) succeeds, second call (apply) succeeds
    mock_run.side_effect = [
        _mock_run(returncode=0),
        _mock_run(returncode=0),
    ]
    apply_patch("--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n")
    assert mock_run.call_count == 2
    first_args = mock_run.call_args_list[0][0][0]
    second_args = mock_run.call_args_list[1][0][0]
    assert "--check" in first_args
    assert "--check" not in second_args


# ---------------------------------------------------------------------------
# is_ref / is_ref_or_range
# ---------------------------------------------------------------------------


@patch("gitnl.git.is_ref")
def test_is_ref_or_range(mock_is_ref):
    mock_is_ref.side_effect = lambda name, cwd=None: name in ("main", "feature")
    from gitnl.git import is_ref_or_range
    assert is_ref_or_range("main") is True
    assert is_ref_or_range("main..feature") is True
    assert is_ref_or_range("main..invalid") is False
    assert is_ref_or_range("invalid..feature") is False
    assert is_ref_or_range("invalid") is False
    assert is_ref_or_range("..") is False


# ---------------------------------------------------------------------------
# merge helpers
# ---------------------------------------------------------------------------


@patch("gitnl.git.subprocess.run")
def test_merge_returns_code_and_output(mock_run):
    from gitnl.git import merge

    mock_run.return_value = _mock_run(returncode=1, stdout="CONFLICT", stderr="err")
    assert merge("feature") == (1, "CONFLICT", "err")
    assert mock_run.call_args[0][0] == ["git", "merge", "feature"]


@patch("gitnl.git.subprocess.run")
def test_is_merge_in_progress(mock_run):
    from gitnl.git import is_merge_in_progress

    mock_run.return_value = _mock_run(returncode=0, stdout="abc\n")
    assert is_merge_in_progress() is True
    assert mock_run.call_args[0][0] == ["git", "rev-parse", "-q", "--verify", "MERGE_HEAD"]
    mock_run.return_value = _mock_run(returncode=1)
    assert is_merge_in_progress() is False


@patch("gitnl.git.subprocess.run")
def test_get_unmerged_files(mock_run):
    from gitnl.git import get_unmerged_files

    mock_run.return_value = _mock_run(stdout="a.py\nb.md\n")
    assert get_unmerged_files() == ["a.py", "b.md"]
    assert mock_run.call_args[0][0] == ["git", "diff", "--name-only", "--diff-filter=U"]
