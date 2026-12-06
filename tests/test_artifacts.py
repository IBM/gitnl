# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.artifacts — content-addressed merged intent storage."""

import hashlib
from pathlib import Path

import pytest

from gitnl.artifacts import read_merged_intent, save_merged_intent


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# save_merged_intent
# ---------------------------------------------------------------------------


def test_save_creates_intent_file(tmp_path):
    """After save, intent.md exists under the correct SHA directory."""
    intent = "This change shifts the agent toward brevity."
    save_merged_intent("prompts/agent.md", intent, repo_root=str(tmp_path))

    sha = _sha(intent)
    intent_file = tmp_path / ".gitnl" / "merges" / sha / "intent.md"
    assert intent_file.exists()
    assert intent_file.read_text(encoding="utf-8") == intent


def test_save_updates_index(tmp_path):
    """Index contains a correct '<file_path> <sha>' line."""
    intent = "Behavioral shift toward structured responses."
    save_merged_intent("docs/spec.md", intent, repo_root=str(tmp_path))

    sha = _sha(intent)
    index = (tmp_path / ".gitnl" / "merges" / "index").read_text(encoding="utf-8")
    assert f"docs/spec.md {sha}" in index


def test_save_idempotent(tmp_path):
    """Saving the same intent twice does not duplicate the file or index entry."""
    intent = "Idempotent intent text."
    save_merged_intent("README.md", intent, repo_root=str(tmp_path))
    save_merged_intent("README.md", intent, repo_root=str(tmp_path))

    sha = _sha(intent)
    # Only one intent.md should exist
    intent_file = tmp_path / ".gitnl" / "merges" / sha / "intent.md"
    assert intent_file.exists()

    # Only one index line for README.md
    index_lines = (
        (tmp_path / ".gitnl" / "merges" / "index")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    matching = [l for l in index_lines if l.startswith("README.md ")]
    assert len(matching) == 1


def test_read_returns_intent(tmp_path):
    """save then read returns the original text."""
    intent = "Focus on concise, direct responses."
    save_merged_intent("prompts/system.md", intent, repo_root=str(tmp_path))
    result = read_merged_intent("prompts/system.md", repo_root=str(tmp_path))
    assert result == intent


def test_read_unknown_file_returns_none(tmp_path):
    """File path not in index → returns None."""
    result = read_merged_intent("nonexistent.md", repo_root=str(tmp_path))
    assert result is None


def test_save_overwrites_old_sha_in_index(tmp_path):
    """Saving a new intent for the same file path replaces the old index entry."""
    old_intent = "Old intent."
    new_intent = "New and improved intent."

    save_merged_intent("README.md", old_intent, repo_root=str(tmp_path))
    save_merged_intent("README.md", new_intent, repo_root=str(tmp_path))

    new_sha = _sha(new_intent)
    old_sha = _sha(old_intent)

    index_lines = (
        (tmp_path / ".gitnl" / "merges" / "index")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    matching = [l for l in index_lines if l.startswith("README.md ")]
    assert len(matching) == 1
    assert matching[0] == f"README.md {new_sha}"
    assert old_sha not in matching[0]

    # Confirm the new intent is read back
    result = read_merged_intent("README.md", repo_root=str(tmp_path))
    assert result == new_intent
