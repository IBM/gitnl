# SPDX-License-Identifier: Apache-2.0
"""Tests for gitnl.llm — LLM client with mocked OpenAI."""

import json
from unittest.mock import MagicMock, patch

import pytest

from gitnl.llm import (
    MERGE_SYSTEM_PROMPT,
    check_intent_compatibility,
    generate_intent,
    generate_merged_intent,
    make_client,
    summarize_conflict,
)


def _make_mock_client(content: str) -> MagicMock:
    """Return a mock OpenAI client whose completions return *content*."""
    mock_message = MagicMock()
    mock_message.content = content

    mock_choice = MagicMock()
    mock_choice.message = mock_message

    mock_response = MagicMock()
    mock_response.choices = [mock_choice]

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = mock_response
    return mock_client


# ---------------------------------------------------------------------------
# make_client
# ---------------------------------------------------------------------------


def test_make_client_sets_base_url():
    """base_url is passed through from llm_config["endpoint"]."""
    with patch("gitnl.llm.openai.OpenAI") as mock_openai:
        make_client(
            {"endpoint": "https://custom.example.com/v1", "api_key": "sk-test", "model": "gpt-4o"}
        )
        _, kwargs = mock_openai.call_args
        assert kwargs["base_url"] == "https://custom.example.com/v1"
        assert kwargs["api_key"] == "sk-test"


# ---------------------------------------------------------------------------
# generate_intent
# ---------------------------------------------------------------------------


def test_generate_intent_returns_string():
    """generate_intent returns the stripped string content from the response."""
    expected = "This change shifts the tone toward brevity."
    client = _make_mock_client("  " + expected + "\n")

    result = generate_intent(client, "gpt-4o", "base", "changed", "diff text")

    assert result == expected
    client.chat.completions.create.assert_called_once()


# ---------------------------------------------------------------------------
# check_intent_compatibility
# ---------------------------------------------------------------------------


def test_check_intent_compatibility_parses_json():
    """Returns parsed dict from JSON response."""
    payload = json.dumps({"compatible": True, "reasoning": "Both intents align."})
    client = _make_mock_client(payload)

    result = check_intent_compatibility(client, "gpt-4o", "our intent", "their intent")

    assert result["compatible"] is True
    assert "reasoning" in result


# ---------------------------------------------------------------------------
# summarize_conflict
# ---------------------------------------------------------------------------


def test_summarize_conflict_returns_string():
    """summarize_conflict returns the stripped string content from the response."""
    expected = "One demands full detail; the other demands a single sentence."
    client = _make_mock_client("  " + expected + "\n")

    result = summarize_conflict(client, "gpt-4o", "our intent", "their intent")

    assert result == expected
    client.chat.completions.create.assert_called_once()


# ---------------------------------------------------------------------------
# generate_merged_intent
# ---------------------------------------------------------------------------


def test_generate_merged_intent_parses_json():
    """Returns parsed dict with all required keys."""
    payload = json.dumps(
        {
            "merged_intent": "The merged intent.",
            "reasoning": "Both changes are compatible.",
            "merged_content": "# full merged file content\n",
        }
    )
    client = _make_mock_client(payload)

    result = generate_merged_intent(
        client, "gpt-4o", "base", "ours", "theirs", "our intent", "their intent"
    )

    assert "merged_intent" in result
    assert "reasoning" in result
    assert "merged_content" in result


def test_generate_merged_intent_includes_guidance():
    """Guidance text is included in the user message when provided."""
    payload = json.dumps(
        {"merged_intent": ".", "reasoning": ".", "merged_content": ""}
    )
    client = _make_mock_client(payload)

    generate_merged_intent(
        client,
        "gpt-4o",
        "base",
        "ours",
        "theirs",
        "our intent",
        "their intent",
        guidance="Prefer the concise version.",
    )

    call_kwargs = client.chat.completions.create.call_args
    messages = call_kwargs[1]["messages"]
    user_content = next(m["content"] for m in messages if m["role"] == "user")
    assert "Prefer the concise version." in user_content


# ---------------------------------------------------------------------------
# MERGE_SYSTEM_PROMPT constraint guard
# ---------------------------------------------------------------------------


def test_merge_prompt_contains_no_new_behaviors_constraint():
    """MERGE_SYSTEM_PROMPT must explicitly forbid new behavioral requirements."""
    assert "new behavioral requirements" in MERGE_SYSTEM_PROMPT

# ---------------------------------------------------------------------------
# _extract_json
# ---------------------------------------------------------------------------


def test_extract_json_handles_fenced_response():
    """_extract_json strips ```json fences before parsing."""
    from gitnl.llm import _extract_json

    fenced = '```json\n{"compatible": true, "reasoning": "ok"}\n```'
    result = _extract_json(fenced)
    assert result["compatible"] is True


def test_extract_json_handles_plain_json():
    from gitnl.llm import _extract_json

    result = _extract_json('{"compatible": false, "reasoning": "nope"}')
    assert result["compatible"] is False


def test_extract_json_handles_prose_wrapper():
    """Falls back to brace-span extraction when prose surrounds the JSON."""
    from gitnl.llm import _extract_json

    wrapped = 'Here is my response:\n{"compatible": true, "reasoning": "yes"}\nDone.'
    result = _extract_json(wrapped)
    assert result["compatible"] is True
