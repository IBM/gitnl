# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.supported - declarative command matching."""

from gitnl.supported import load_rules, match

RULES = load_rules()


def _yes(_name: str) -> bool:
    return True


def _no(_name: str) -> bool:
    return False


def test_load_rules_has_expected_commands():
    assert {r.command for r in RULES} == {"init", "diff", "merge"}


def test_empty_argv_does_not_match():
    assert match([], RULES, _yes) is None


def test_init_without_args_matches():
    m = match(["init"], RULES, _yes)
    assert m is not None and m.rule.handler == "init"


def test_init_with_args_does_not_match():
    assert match(["init", "dir"], RULES, _yes) is None


def test_diff_zero_one_two_refs_match():
    for args in ([], ["a"], ["a", "b"]):
        m = match(["diff", *args], RULES, _yes)
        assert m is not None and m.args == args


def test_diff_range_syntax_matches():
    m = match(["diff", "branch1..branch2"], RULES, _yes, _yes)
    assert m is not None and m.args == ["branch1..branch2"]


def test_diff_three_args_does_not_match():
    assert match(["diff", "a", "b", "c"], RULES, _yes) is None


def test_diff_non_ref_does_not_match():
    assert match(["diff", "some/file.txt"], RULES, _no, _no) is None


def test_option_argument_does_not_match():
    assert match(["diff", "--stat"], RULES, _yes) is None
    assert match(["merge", "--abort"], RULES, _yes) is None


def test_leading_option_does_not_match():
    assert match(["-C", "dir", "diff"], RULES, _yes) is None


def test_merge_requires_one_ref():
    assert match(["merge"], RULES, _yes) is None
    assert match(["merge", "a", "b"], RULES, _yes) is None
    assert match(["merge", "a"], RULES, _no) is None
    m = match(["merge", "a"], RULES, _yes)
    assert m is not None and m.rule.handler == "merge"


def test_unknown_command_does_not_match():
    assert match(["status"], RULES, _yes) is None
