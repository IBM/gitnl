# SPDX-License-Identifier: Apache-2.0
"""Loader and matcher for the declarative gitnl command description.

The description lives in ``supported.toml``.  A command line that matches an
entry is handled by gitnl; anything else is passed through to git.
"""

# this file has been modified with the assistance of IBM Bob

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from importlib import resources
from typing import Callable

_ARG_TYPES = ("any", "ref", "ref_or_range")


@dataclass(frozen=True)
class Rule:
    """One ``[[supported]]`` entry from ``supported.toml``."""

    command: str
    handler: str
    min_args: int
    max_args: int
    arg_type: str


@dataclass(frozen=True)
class Match:
    """A rule together with the arguments it matched."""

    rule: Rule
    args: list[str]


def load_rules() -> list[Rule]:
    """Parse ``supported.toml`` into a list of rules."""
    text = resources.files("gitnl").joinpath("supported.toml").read_text(encoding="utf-8")
    rules = [
        Rule(
            command=entry["command"],
            handler=entry["handler"],
            min_args=entry["min_args"],
            max_args=entry["max_args"],
            arg_type=entry["arg_type"],
        )
        for entry in tomllib.loads(text)["supported"]
    ]
    for rule in rules:
        if rule.arg_type not in _ARG_TYPES:
            raise ValueError(f"Unknown arg_type {rule.arg_type!r} for command {rule.command!r}")
    return rules


def match(
    argv: list[str],
    rules: list[Rule],
    is_ref: Callable[[str], bool],
    is_ref_or_range: Callable[[str], bool] | None = None,
) -> Match | None:
    """Return the first rule matching *argv* (without the program name), or None."""
    if not argv:
        return None
    command, args = argv[0], argv[1:]
    if any(arg.startswith("-") for arg in args):
        return None
    check_ref_or_range = is_ref_or_range if is_ref_or_range is not None else is_ref
    for rule in rules:
        if rule.command != command:
            continue
        if not rule.min_args <= len(args) <= rule.max_args:
            continue
        if rule.arg_type == "ref" and not all(is_ref(arg) for arg in args):
            continue
        if rule.arg_type == "ref_or_range" and not all(check_ref_or_range(arg) for arg in args):
            continue
        return Match(rule, args)
    return None
