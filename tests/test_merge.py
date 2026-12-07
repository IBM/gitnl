# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.merge — semantic merge workflow."""

import configparser
from unittest.mock import MagicMock, call, patch

import pytest

from gitnl.merge import run_merge


def _make_config():
    cfg = configparser.ConfigParser()
    cfg.add_section("llm")
    cfg.set("llm", "endpoint", "https://api.example.com")
    cfg.set("llm", "model", "gpt-4o")
    return cfg


# Shared mock LLM result — uses merged_content instead of patch
_MERGE_RESULT = {
    "merged_intent": "Merged intent paragraph.",
    "reasoning": "Changes are compatible.",
    "merged_content": "# merged file content\n",
}


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent", return_value=_MERGE_RESULT)
@patch("gitnl.merge.llm.check_intent_compatibility", return_value={"compatible": True})
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff text")
@patch("gitnl.merge.git.get_file_at_ref", return_value="file content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],  # our_changed, their_changed
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_both_changed_compatible(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref,
    mock_diff, mock_make_client, mock_gen_intent, mock_compat,
    mock_merged, mock_path, mock_save, monkeypatch, capsys
):
    """Both branches changed the same NL file -> semantic merge runs, intent persisted, instruction printed."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_merge("feature", _make_config())
    mock_merged.assert_called_once()
    mock_path.return_value.write_text.assert_called_once_with(
        _MERGE_RESULT["merged_content"], encoding="utf-8"
    )
    mock_save.assert_called_once_with("README.md", _MERGE_RESULT["merged_intent"])
    captured = capsys.readouterr()
    assert "Run 'git commit' to complete the merge." in captured.out
    assert "[gitnl] Merging NL file: README.md" in captured.err
    assert "[gitnl]   Analyzing intent for current branch (ours)..." in captured.err
    assert "[gitnl]   Analyzing intent for incoming branch (theirs)..." in captured.err
    assert "[gitnl]   Checking intent compatibility..." in captured.err
    assert "[gitnl]   Synthesizing merged content..." in captured.err


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent")
@patch("gitnl.merge.llm.check_intent_compatibility")
@patch("gitnl.merge.llm.generate_intent")
@patch("gitnl.merge.llm.make_client")
@patch("gitnl.merge.git.get_diff", return_value="")
@patch("gitnl.merge.git.get_file_at_ref", return_value="content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[[], ["README.md"]],  # our_changed=empty, their_changed=README.md
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_only_their_nl_changed(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """NL file changed only on their branch -> git checkout called, no LLM, no instruction printed."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_merge("feature", _make_config())

    # Verify git checkout was called for their file
    checkout_calls = [
        c for c in mock_run_git.call_args_list
        if c[0][0] == "checkout"
    ]
    assert any("README.md" in str(c) for c in checkout_calls)
    mock_gen_intent.assert_not_called()
    mock_save.assert_not_called()
    out = capsys.readouterr().out
    assert "Run 'git commit' to complete the merge." not in out


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent")
@patch("gitnl.merge.llm.check_intent_compatibility")
@patch("gitnl.merge.llm.generate_intent")
@patch("gitnl.merge.llm.make_client")
@patch("gitnl.merge.git.get_diff", return_value="")
@patch("gitnl.merge.git.get_file_at_ref", return_value="content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], []],  # our_changed=README.md, their_changed=empty
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_only_our_nl_changed(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """NL file changed only on our branch -> no LLM call, no checkout, no instruction printed."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_merge("feature", _make_config())

    checkout_calls = [c for c in mock_run_git.call_args_list if c[0][0] == "checkout"]
    assert len(checkout_calls) == 0
    mock_gen_intent.assert_not_called()
    mock_save.assert_not_called()
    out = capsys.readouterr().out
    assert "Run 'git commit' to complete the merge." not in out


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent", return_value=_MERGE_RESULT)
@patch("gitnl.merge.llm.summarize_conflict", return_value="They disagree on detail level.")
@patch(
    "gitnl.merge.llm.check_intent_compatibility",
    return_value={"compatible": False, "reasoning": "conflict"},
)
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref", return_value="content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_both_changed_incompatible_accept_ours(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_summary, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """Incompatible intents + user enters 'O' -> our version kept, no LLM merge call."""
    mock_file_at_ref.side_effect = ["base", "ours content", "theirs content"]
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    monkeypatch.setattr("builtins.input", lambda _: "o")

    run_merge("feature", _make_config())

    captured = capsys.readouterr()
    mock_summary.assert_called_once_with(
        mock_make_client.return_value, "gpt-4o", "our intent", "their intent"
    )
    assert "Conflict detected" in captured.out
    assert "Their intent:\ntheir intent\n\nConflict:\nThey disagree on detail level." in captured.out
    assert "Recommended merged intent" not in captured.out
    mock_merged.assert_not_called()
    mock_path.return_value.write_text.assert_called_once_with("ours content", encoding="utf-8")
    mock_save.assert_called_once_with("README.md", "our intent")


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent", return_value=_MERGE_RESULT)
@patch("gitnl.merge.llm.summarize_conflict", return_value="They disagree on detail level.")
@patch(
    "gitnl.merge.llm.check_intent_compatibility",
    return_value={"compatible": False, "reasoning": "conflict"},
)
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_both_changed_incompatible_accept_theirs(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_summary, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """Incompatible intents + user enters 'T' -> their version taken, no LLM merge call."""
    mock_file_at_ref.side_effect = ["base", "ours content", "theirs content"]
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    monkeypatch.setattr("builtins.input", lambda _: "t")

    run_merge("feature", _make_config())

    mock_merged.assert_not_called()
    mock_path.return_value.write_text.assert_called_once_with("theirs content", encoding="utf-8")
    mock_save.assert_called_once_with("README.md", "their intent")


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent", return_value=_MERGE_RESULT)
@patch("gitnl.merge.llm.summarize_conflict", return_value="They disagree on detail level.")
@patch(
    "gitnl.merge.llm.check_intent_compatibility",
    return_value={"compatible": False, "reasoning": "conflict"},
)
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref", return_value="content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_both_changed_incompatible_guidance(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_summary, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """Incompatible intents + user provides guidance → generate_merged_intent called with guidance."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    inputs = iter(["g", "Prefer the concise version."])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    run_merge("feature", _make_config())

    captured = capsys.readouterr()
    assert "[gitnl]   Applying guidance and synthesizing merged content..." in captured.err

    # generate_merged_intent called once, with guidance (no preliminary recommendation)
    assert mock_merged.call_count == 1
    last_call = mock_merged.call_args
    assert last_call[1].get("guidance") == "Prefer the concise version."


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch("gitnl.merge.llm.generate_merged_intent", return_value=_MERGE_RESULT)
@patch("gitnl.merge.llm.check_intent_compatibility", return_value={"compatible": True})
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref", return_value="content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_write_failure_aborts(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """write_text raises → error printed, save_merged_intent NOT called."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    mock_path.return_value.write_text.side_effect = OSError("disk full")

    run_merge("feature", _make_config())

    captured = capsys.readouterr()
    assert "Error writing merged file" in captured.err
    assert "Run 'git commit' to complete the merge." not in captured.out
    mock_save.assert_not_called()


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch(
    "gitnl.merge.llm.generate_merged_intent",
    return_value={
        "merged_content": "<<<<<<< HEAD\nours\n=======\ntheirs\n>>>>>>> feature\n",
        "merged_intent": "broken",
    },
)
@patch("gitnl.merge.llm.check_intent_compatibility", return_value={"compatible": True})
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref", return_value="clean content")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_rejects_conflict_markers(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_merged, mock_path,
    mock_save, monkeypatch, capsys
):
    """LLM returning conflict markers is rejected without writing, staging, or saving intent."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")

    run_merge("feature", _make_config())

    captured = capsys.readouterr()
    assert "conflict markers" in captured.err
    assert "Run 'git commit' to complete the merge." not in captured.out
    mock_path.return_value.write_text.assert_not_called()
    assert not any(c.args and c.args[0] == "add" for c in mock_run_git.call_args_list)
    mock_save.assert_not_called()


@patch("gitnl.merge.artifacts.save_merged_intent")
@patch("gitnl.merge.Path")
@patch(
    "gitnl.merge.llm.generate_merged_intent",
    return_value={
        "merged_content": "Heading\n=======\nUpdated body\n",
        "merged_intent": "updated heading body",
    },
)
@patch("gitnl.merge.llm.check_intent_compatibility", return_value={"compatible": True})
@patch("gitnl.merge.llm.generate_intent", side_effect=["our intent", "their intent"])
@patch("gitnl.merge.llm.make_client", return_value=MagicMock())
@patch("gitnl.merge.git.get_diff", return_value="diff")
@patch("gitnl.merge.git.get_file_at_ref", return_value="Heading\n=======\nOld body\n")
@patch("gitnl.merge.git.run_git")
@patch(
    "gitnl.merge.git.get_changed_files",
    side_effect=[["README.md"], ["README.md"]],
)
@patch("gitnl.merge.git.get_merge_base", return_value="abc123")
def test_merge_allows_preexisting_marker_lines(
    mock_base, mock_changed, mock_run_git, mock_file_at_ref, mock_diff,
    mock_make_client, mock_gen_intent, mock_compat, mock_merged, mock_path,
    mock_save, monkeypatch
):
    """Lines matching marker syntax that already existed in base/ours/theirs are allowed."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")

    run_merge("feature", _make_config())

    mock_path.return_value.write_text.assert_called_once_with(
        "Heading\n=======\nUpdated body\n", encoding="utf-8"
    )
    mock_run_git.assert_any_call("add", "README.md")
    mock_save.assert_called_once_with("README.md", "updated heading body")
