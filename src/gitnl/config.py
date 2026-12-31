# SPDX-License-Identifier: Apache-2.0
"""Configuration loading for gitnl.

Responsible for reading and merging the repository-level configuration
(.gitnl/config) and the user-level configuration (~/.gitnl/config), both
stored in INI format.  Exposes a unified Config dataclass consumed by all
other modules.
"""

# this file has been modified with the assistance of IBM Bob

import configparser
import os
from pathlib import Path


class ConfigError(Exception):
    """Raised for configuration-related failures."""


def load_config(repo_root: str = ".") -> configparser.ConfigParser:
    """Return a merged ConfigParser from user and repo config files.

    User config (~/.gitnl/config) is read first; repo config
    (<repo_root>/.gitnl/config) is read second so its values override.
    Missing files are silently ignored — not an error.
    """
    parser = configparser.ConfigParser(allow_no_value=True)

    user_config = Path.home() / ".gitnl" / "config"
    repo_config = Path(repo_root) / ".gitnl" / "config"

    # read() silently skips files that don't exist
    parser.read([str(user_config), str(repo_config)], encoding="utf-8")

    return parser


def get_llm_config(config: configparser.ConfigParser) -> dict:
    """Return LLM connection settings as a dict.

    Keys:
        endpoint: str — base URL of the OpenAI-compatible API.
        model: str    — model name/identifier.
        api_key: str  — value of the GITNL_API_KEY environment variable.

    Raises:
        ConfigError: if GITNL_API_KEY is not set in the environment.
    """
    section = "llm"
    endpoint = (config.get(section, "endpoint", fallback="") or "").strip()
    model = (config.get(section, "model", fallback="") or "").strip()
    api_key = os.environ.get("GITNL_API_KEY")
    if not api_key:
        raise ConfigError(
            "GITNL_API_KEY environment variable is not set. "
            "Export your LLM API key before running gitnl."
        )

    if not model:
        raise ConfigError(
            "No LLM model configured. Set [llm] model in .gitnl/config "
            "or ~/.gitnl/config before running gitnl."
        )
    return {"endpoint": endpoint, "model": model, "api_key": api_key}


def get_classification_rules(config: configparser.ConfigParser) -> dict:
    """Return glob pattern lists for NL and code overrides.

    Returns:
        {"nl": list[str], "code": list[str]}
        Each list contains the option *keys* from the respective section,
        which represent one glob pattern per line in the INI file.
        Returns empty lists for absent sections.
    """
    nl_patterns: list[str] = []
    code_patterns: list[str] = []

    if config.has_section("nl"):
        nl_patterns = [key for key, _ in config.items("nl")]

    if config.has_section("code"):
        code_patterns = [key for key, _ in config.items("code")]

    return {"nl": nl_patterns, "code": code_patterns}
