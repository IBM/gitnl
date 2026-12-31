# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.config — two-level INI config loading."""

import os
import configparser
from pathlib import Path

import pytest

from gitnl.config import (
    ConfigError,
    get_classification_rules,
    get_llm_config,
    load_config,
)


def test_load_config_missing_files(tmp_path):
    """No config files present → returns an empty parser without raising."""
    config = load_config(repo_root=str(tmp_path))
    assert isinstance(config, configparser.ConfigParser)
    assert config.sections() == []


def test_repo_config_overrides_user_config(tmp_path, monkeypatch):
    """Repo config values take precedence over user config values."""
    # Point home to a tmp directory so we can write a user config
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    user_gitnl = fake_home / ".gitnl"
    user_gitnl.mkdir()
    (user_gitnl / "config").write_text(
        "[llm]\nendpoint = https://user.example.com\nmodel = user-model\n",
        encoding="utf-8",
    )

    # Write a repo config that overrides `model`
    repo_root = tmp_path / "repo"
    repo_root.mkdir()
    repo_gitnl = repo_root / ".gitnl"
    repo_gitnl.mkdir()
    (repo_gitnl / "config").write_text(
        "[llm]\nmodel = repo-model\n",
        encoding="utf-8",
    )

    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setenv("USERPROFILE", str(fake_home))

    # Patch Path.home() so it returns our fake home
    monkeypatch.setattr(Path, "home", staticmethod(lambda: fake_home))

    config = load_config(repo_root=str(repo_root))
    assert config.get("llm", "model") == "repo-model"
    assert config.get("llm", "endpoint") == "https://user.example.com"


def test_get_llm_config_reads_env_var(monkeypatch):
    """GITNL_API_KEY env var is returned in the llm config dict."""
    monkeypatch.setenv("GITNL_API_KEY", "test-secret-key")
    config = configparser.ConfigParser()
    config.read_string("[llm]\nendpoint = https://api.example.com\nmodel = gpt-4o\n")

    result = get_llm_config(config)

    assert result["api_key"] == "test-secret-key"
    assert result["endpoint"] == "https://api.example.com"
    assert result["model"] == "gpt-4o"


def test_get_llm_config_missing_key_raises(monkeypatch):
    """Missing GITNL_API_KEY env var raises ConfigError with a helpful message."""
    monkeypatch.delenv("GITNL_API_KEY", raising=False)
    config = configparser.ConfigParser()

    with pytest.raises(ConfigError, match="GITNL_API_KEY"):
        get_llm_config(config)


def test_get_classification_rules_empty():
    """No [nl]/[code] sections → returns empty lists."""
    config = configparser.ConfigParser()
    result = get_classification_rules(config)
    assert result == {"nl": [], "code": []}


def test_get_classification_rules_populated():
    """Both sections present → correct pattern lists returned."""
    config = configparser.ConfigParser(allow_no_value=True)
    config.read_string(
        "[nl]\nprompts/**\ndocs/agent_specs/*.yaml\n\n[code]\ndocs/generated/*.md\n"
    )

    result = get_classification_rules(config)

    assert "prompts/**" in result["nl"]
    assert "docs/agent_specs/*.yaml" in result["nl"]
    assert "docs/generated/*.md" in result["code"]


def test_get_llm_config_empty_model_raises(monkeypatch):
    monkeypatch.setenv("GITNL_API_KEY", "test-key")
    config = configparser.ConfigParser()
    config.read_string("[llm]\nendpoint = https://api.example.com\nmodel =\n")
    with pytest.raises(ConfigError, match="No LLM model configured"):
        get_llm_config(config)
