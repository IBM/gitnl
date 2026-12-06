# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.classify — NL vs code file classification."""

from gitnl.classify import classify_files, is_nl_file

EMPTY_RULES: dict = {"nl": [], "code": []}


def test_md_is_nl():
    assert is_nl_file("README.md", EMPTY_RULES) is True


def test_txt_is_nl():
    assert is_nl_file("notes.txt", EMPTY_RULES) is True


def test_prompt_is_nl():
    assert is_nl_file("agent.prompt", EMPTY_RULES) is True


def test_py_is_code():
    assert is_nl_file("main.py", EMPTY_RULES) is False


def test_nl_glob_override():
    """A .py file matched by an [nl] pattern is treated as NL."""
    rules = {"nl": ["prompts/*.py"], "code": []}
    assert is_nl_file("prompts/helper.py", rules) is True


def test_code_glob_overrides_nl_glob():
    """[code] glob wins when both [nl] and [code] patterns match."""
    rules = {"nl": ["docs/**"], "code": ["docs/generated/*.md"]}
    assert is_nl_file("docs/generated/output.md", rules) is False


def test_code_glob_overrides_extension():
    """An .md file matched by a [code] glob is classified as code."""
    rules = {"nl": [], "code": ["docs/generated/*.md"]}
    assert is_nl_file("docs/generated/api.md", rules) is False


def test_nl_glob_override_non_default_ext():
    """A .yaml file matched by an [nl] pattern is treated as NL."""
    rules = {"nl": ["docs/agent_specs/*.yaml"], "code": []}
    assert is_nl_file("docs/agent_specs/my_spec.yaml", rules) is True


def test_classify_files_splits_correctly():
    """Mixed list of paths is split into correct nl/code buckets."""
    paths = ["README.md", "main.py", "agent.prompt", "utils.ts"]
    result = classify_files(paths, EMPTY_RULES)
    assert sorted(result["nl"]) == sorted(["README.md", "agent.prompt"])
    assert sorted(result["code"]) == sorted(["main.py", "utils.ts"])
