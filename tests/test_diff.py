# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.diff — intent-augmented diff command."""

import sys
from io import StringIO
from unittest.mock import MagicMock, patch

import pytest

import gitnl.diff as diff_mod
from gitnl.diff import run_diff


def _make_config(nl_patterns=None, code_patterns=None, endpoint="", model="gpt-4o"):
    """Return a minimal mock config parser."""
    import configparser

    cfg = configparser.ConfigParser(allow_no_value=True)
    if nl_patterns:
        cfg.add_section("nl")
        for p in nl_patterns:
            cfg.set("nl", p)
    if code_patterns:
        cfg.add_section("code")
        for p in code_patterns:
            cfg.set("code", p)
    cfg.add_section("llm")
    cfg.set("llm", "endpoint", endpoint)
    cfg.set("llm", "model", model)
    return cfg


# ---------------------------------------------------------------------------
# Code file — no intent
# ---------------------------------------------------------------------------


@patch("gitnl.diff.llm.generate_intent")
@patch("gitnl.diff.git.get_file_at_ref")
@patch("gitnl.diff.git.get_diff", return_value="diff output")
@patch("gitnl.diff.git.get_changed_files", return_value=["main.py"])
def test_diff_code_file_no_intent(
    mock_changed, mock_diff, mock_file_at_ref, mock_intent, capsys, monkeypatch
):
    """Code file: diff is printed and LLM is never called."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff([], _make_config())
    out = capsys.readouterr().out
    assert "diff output" in out
    mock_intent.assert_not_called()


# ---------------------------------------------------------------------------
# NL file — with intent
# ---------------------------------------------------------------------------


@patch("gitnl.diff.llm.make_client")
@patch("gitnl.diff.llm.generate_intent", return_value="Change shifts tone to concise.")
@patch("gitnl.diff.git.get_working_tree_file", return_value="file content")
@patch("gitnl.diff.git.get_file_at_ref", return_value="file content")
@patch("gitnl.diff.git.get_diff", return_value="diff output")
@patch("gitnl.diff.git.get_changed_files", return_value=["README.md"])
def test_diff_nl_file_with_intent(
    mock_changed, mock_diff, mock_file_at_ref, mock_working_tree, mock_intent, mock_make_client,
    capsys, monkeypatch
):
    """NL file: diff is printed followed by the intent block, progress in stderr."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff([], _make_config())
    captured = capsys.readouterr()
    assert "diff output" in captured.out
    assert "--- NL Intent ---" in captured.out
    assert "Change shifts tone to concise." in captured.out
    assert "-----------------" in captured.out
    assert "[gitnl] Generating intent for README.md..." in captured.err


# ---------------------------------------------------------------------------
# LLM failure — warning, diff still shown
# ---------------------------------------------------------------------------


@patch("gitnl.diff.llm.make_client", side_effect=Exception("LLM down"))
@patch("gitnl.diff.git.get_working_tree_file", return_value="content")
@patch("gitnl.diff.git.get_file_at_ref", return_value="content")
@patch("gitnl.diff.git.get_diff", return_value="diff output")
@patch("gitnl.diff.git.get_changed_files", return_value=["README.md"])
def test_diff_llm_failure_shows_warning(
    mock_changed, mock_diff, mock_file_at_ref, mock_working_tree, mock_make_client,
    capsys, monkeypatch
):
    """LLM failure: diff is still printed; warning goes to stderr."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff([], _make_config())
    captured = capsys.readouterr()
    assert "diff output" in captured.out
    assert "could not create LLM client (LLM down)" in captured.err


# ---------------------------------------------------------------------------
# No args → HEAD used
# ---------------------------------------------------------------------------


@patch("gitnl.diff.llm.make_client")
@patch("gitnl.diff.llm.generate_intent", return_value="intent")
@patch("gitnl.diff.git.get_file_at_ref", return_value="content")
@patch("gitnl.diff.git.get_diff", return_value="")
@patch("gitnl.diff.git.get_changed_files", return_value=[])
def test_diff_no_args_uses_head(
    mock_changed, mock_diff, mock_file_at_ref, mock_intent, mock_make_client,
    monkeypatch
):
    """No ref args → get_changed_files is called with HEAD as ref_a."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff([], _make_config())
    mock_changed.assert_called_once_with("HEAD", None)


@patch("gitnl.diff.llm.make_client")
@patch("gitnl.diff.llm.generate_intent", return_value="intent")
@patch("gitnl.diff.git.get_file_at_ref", return_value="content")
@patch("gitnl.diff.git.get_diff", return_value="")
@patch("gitnl.diff.git.get_changed_files", return_value=[])
def test_diff_one_branch_arg(
    mock_changed, mock_diff, mock_file_at_ref, mock_intent, mock_make_client,
    monkeypatch
):
    """One branch arg → get_changed_files is called with (branch, None)."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff(["feature"], _make_config())
    mock_changed.assert_called_once_with("feature", None)


@patch("gitnl.diff.llm.make_client")
@patch("gitnl.diff.llm.generate_intent", return_value="intent")
@patch("gitnl.diff.git.get_file_at_ref", return_value="content")
@patch("gitnl.diff.git.get_diff", return_value="")
@patch("gitnl.diff.git.get_changed_files", return_value=[])
def test_diff_range_arg(
    mock_changed, mock_diff, mock_file_at_ref, mock_intent, mock_make_client,
    monkeypatch
):
    """Range arg branch1..branch2 → get_changed_files is called with (branch1, branch2)."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff(["main..feature"], _make_config())
    mock_changed.assert_called_once_with("main", "feature")


@patch("gitnl.diff.llm.make_client")
@patch("gitnl.diff.llm.generate_intent", return_value="intent")
@patch("gitnl.diff.git.get_file_at_ref", return_value="content")
@patch("gitnl.diff.git.get_diff", return_value="")
@patch("gitnl.diff.git.get_changed_files", return_value=[])
def test_diff_two_branch_args(
    mock_changed, mock_diff, mock_file_at_ref, mock_intent, mock_make_client,
    monkeypatch
):
    """Two branch args branch1 branch2 → get_changed_files is called with (branch1, branch2)."""
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    run_diff(["main", "feature"], _make_config())
    mock_changed.assert_called_once_with("main", "feature")
