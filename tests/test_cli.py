# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.cli — argument wiring and gitnl init."""

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# We'll invoke main() by patching sys.argv
from gitnl.cli import main


def _run(argv: list[str]) -> None:
    with patch("sys.argv", ["gitnl"] + argv):
        main()


# ---------------------------------------------------------------------------
# gitnl init
# ---------------------------------------------------------------------------


def test_init_creates_gitnl_dir(tmp_path, monkeypatch):
    """Running `gitnl init` creates .gitnl/config and .gitnl/merges/."""
    monkeypatch.chdir(tmp_path)
    _run(["init"])
    assert (tmp_path / ".gitnl" / "config").exists()
    assert (tmp_path / ".gitnl" / "merges").is_dir()


def test_init_idempotent(tmp_path, monkeypatch):
    """Running `gitnl init` twice does not overwrite the existing config."""
    monkeypatch.chdir(tmp_path)
    _run(["init"])
    config_file = tmp_path / ".gitnl" / "config"
    original = config_file.read_text(encoding="utf-8")

    # Modify the config to confirm it is not overwritten
    config_file.write_text("# custom config\n", encoding="utf-8")
    _run(["init"])
    assert config_file.read_text(encoding="utf-8") == "# custom config\n"


def test_init_prints_message(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _run(["init"])
    assert "gitnl initialized" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# gitnl diff dispatches
# ---------------------------------------------------------------------------


@patch("gitnl.git.is_ref", return_value=True)
@patch("gitnl.cli.cmd_diff")
def test_diff_subcommand_dispatches(mock_cmd_diff, _mock_is_ref):
    """gitnl diff calls cmd_diff with parsed args."""
    with patch("sys.argv", ["gitnl", "diff", "HEAD~1", "HEAD"]):
        main()
    mock_cmd_diff.assert_called_once()
    args = mock_cmd_diff.call_args[0][0]
    assert args.refs == ["HEAD~1", "HEAD"]


# ---------------------------------------------------------------------------
# gitnl merge dispatches
# ---------------------------------------------------------------------------


@patch("gitnl.git.is_ref", return_value=True)
@patch("gitnl.cli.cmd_merge")
def test_merge_subcommand_dispatches(mock_cmd_merge, _mock_is_ref):
    """gitnl merge feature calls cmd_merge with branch='feature'."""
    with patch("sys.argv", ["gitnl", "merge", "feature"]):
        main()
    mock_cmd_merge.assert_called_once()
    args = mock_cmd_merge.call_args[0][0]
    assert args.branch == "feature"


# ---------------------------------------------------------------------------
# ConfigError → exit 1
# ---------------------------------------------------------------------------


@patch("gitnl.git.is_ref", return_value=True)
@patch("gitnl.cli.cmd_diff", side_effect=__import__("gitnl.config", fromlist=["ConfigError"]).ConfigError("api key missing"))
def test_config_error_exits_1(mock_cmd_diff, _mock_is_ref, capsys):
    with patch("sys.argv", ["gitnl", "diff"]):
        with pytest.raises(SystemExit) as exc_info:
            main()
    assert exc_info.value.code == 1
    err = capsys.readouterr().err
    assert "api key missing" in err
