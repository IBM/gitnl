# SPDX-License-Identifier: Apache-2.0
"""LLM client for gitnl.

Wraps the OpenAI-compatible chat completions API used for:

- Generating intent descriptions for NL diff output.
- Extracting per-branch intents during semantic merge.
- Determining semantic compatibility of two intents.
- Generating the merged intent and patch during semantic merge.

Configuration (endpoint, model) is read from the user-level config.
API keys must be supplied via environment variables and are never read
from config files.
"""

# this file has been modified with the assistance of IBM Bob

import json
import re

import openai

# ---------------------------------------------------------------------------
# System prompt constants
# ---------------------------------------------------------------------------

INTENT_SYSTEM_PROMPT = (
    "Given a base version of a natural-language artifact, a modified version, "
    "and their diff, state the intent of the change in one or two short sentences "
    "(about 40 words at most). "
    "Say only what behavior changes and why; use plain, direct words. "
    "Do NOT restate file content, use bullet points, or add preamble."
)

COMPATIBILITY_SYSTEM_PROMPT = (
    "You are a semantic merge assistant. "
    "Given two intent descriptions for changes made to the same natural-language "
    "artifact on separate branches, assess whether the two intents can be combined "
    "without contradiction. "
    "Return a JSON object with exactly two keys: "
    '  "compatible": boolean — true if the intents can be combined, false if they conflict. '
    '  "reasoning": string — a brief human-readable explanation of your assessment. '
    "Output raw JSON only — no markdown fences, no preamble, no trailing text."
)

CONFLICT_SUMMARY_SYSTEM_PROMPT = (
    "Two conflicting intents for the same artifact are given. "
    "State each distinct contradiction as one sentence of at most 30 words, "
    "one sentence per line, one line per conflict. "
    "Do NOT mention intents that do not conflict. "
    "Do NOT restate the intents, recommend a resolution, or add preamble."
)

MERGE_SYSTEM_PROMPT = (
    "You are a semantic merge assistant. Your role is strictly to combine changes "
    "from two branches into a coherent merged artifact. "
    "\n\n"
    "Constraints — you MUST NOT do any of the following:\n"
    "  - Introduce new behavioral requirements not present in Base, Ours, or Theirs.\n"
    "  - Introduce new objectives, constraints, or output requirements.\n"
    "  - Perform opportunistic prompt improvements.\n"
    "  - Rewrite unchanged content without necessity.\n"
    "\n"
    "You are ONLY allowed to:\n"
    "  - Combine compatible changes from both branches.\n"
    "  - Preserve accepted edits from each branch.\n"
    "  - Synthesize minimal bridging text required to integrate changes coherently.\n"
    "\n"
    "The semantic content of the merged result must originate exclusively from "
    "accepted changes in Base, Ours, and Theirs.\n"
    "\n"
    "Return a JSON object with exactly three keys:\n"
    '  "merged_intent": string — final semantic intent of the merged artifact '
    "(single concise paragraph, behavioral focus, no file content restatement).\n"
    '  "reasoning": string — brief human-readable explanation of merge decisions.\n'
    '  "merged_content": string — the complete merged file content, ready to write '
    "to disk. Reproduce every line of the file, with the changes from both branches "
    "integrated. Do not add any commentary or markers.\n"
    "Output raw JSON only — no markdown fences, no preamble, no trailing text."
)


# ---------------------------------------------------------------------------
# JSON extraction helper
# ---------------------------------------------------------------------------


def _extract_json(raw: str) -> dict:
    """Parse a JSON dict from *raw*, stripping markdown fences if present.

    Many LLMs wrap JSON in ```json ... ``` even when asked not to.  This
    helper tolerates that and falls back to searching for the first ``{``
    to last ``}`` span when the response contains surrounding prose.
    """
    text = raw.strip()

    # Strip ```json ... ``` or ``` ... ``` fences
    fenced = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()

    # Try parsing directly first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Last resort: extract the first { ... } span
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(text[start : end + 1])

    raise ValueError(f"No valid JSON object found in LLM response:\n{raw[:500]}")


# ---------------------------------------------------------------------------
# Client factory
# ---------------------------------------------------------------------------


def make_client(llm_config: dict) -> openai.OpenAI:
    """Construct an OpenAI-compatible client from *llm_config*.

    Args:
        llm_config: Dict with keys ``endpoint``, ``model``, ``api_key``.

    Returns:
        Configured :class:`openai.OpenAI` instance.
    """
    return openai.OpenAI(
        api_key=llm_config["api_key"],
        base_url=llm_config.get("endpoint") or None,
    )


# ---------------------------------------------------------------------------
# LLM operations
# ---------------------------------------------------------------------------


def generate_intent(
    client: openai.OpenAI,
    model: str,
    base_content: str,
    changed_content: str,
    diff_text: str,
) -> str:
    """Generate a concise intent description for an NL file change.

    Args:
        client:          OpenAI client.
        model:           Model identifier.
        base_content:    Content of the file before the change.
        changed_content: Content of the file after the change.
        diff_text:       Unified diff of the change.

    Returns:
        Intent paragraph as a plain string.
    """
    user_message = (
        f"Base version:\n{base_content}\n\n"
        f"Modified version:\n{changed_content}\n\n"
        f"Diff:\n{diff_text}"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": INTENT_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content.strip()


def check_intent_compatibility(
    client: openai.OpenAI,
    model: str,
    our_intent: str,
    their_intent: str,
) -> dict:
    """Assess whether two branch intents are semantically compatible.

    Args:
        client:      OpenAI client.
        model:       Model identifier.
        our_intent:  Intent description of our branch's change.
        their_intent: Intent description of their branch's change.

    Returns:
        Parsed dict with keys ``compatible`` (bool) and ``reasoning`` (str).
    """
    user_message = (
        f"Our intent:\n{our_intent}\n\n"
        f"Their intent:\n{their_intent}"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": COMPATIBILITY_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )
    return _extract_json(response.choices[0].message.content)


def summarize_conflict(
    client: openai.OpenAI,
    model: str,
    our_intent: str,
    their_intent: str,
) -> str:
    """Produce a very concise description of how two intents conflict.

    Args:
        client:       OpenAI client.
        model:        Model identifier.
        our_intent:   Intent description of our branch's change.
        their_intent: Intent description of their branch's change.

    Returns:
        Short plain-text description of the conflict.
    """
    user_message = (
        f"Our intent:\n{our_intent}\n\n"
        f"Their intent:\n{their_intent}"
    )
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": CONFLICT_SUMMARY_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )
    return response.choices[0].message.content.strip()


def generate_merged_intent(
    client: openai.OpenAI,
    model: str,
    base_content: str,
    our_content: str,
    their_content: str,
    our_intent: str,
    their_intent: str,
    guidance: str | None = None,
) -> dict:
    """Generate the merged artifact and persist-ready intent.

    Args:
        client:        OpenAI client.
        model:         Model identifier.
        base_content:  Common ancestor file content.
        our_content:   Our branch's file content.
        their_content: Their branch's file content.
        our_intent:    Intent of our branch's change.
        their_intent:  Intent of their branch's change.
        guidance:      Optional user guidance for resolving conflicts.

    Returns:
        Parsed dict with keys ``merged_intent``, ``reasoning``,
        ``merged_content``.
    """
    user_message = (
        f"Base content:\n{base_content}\n\n"
        f"Our content:\n{our_content}\n\n"
        f"Their content:\n{their_content}\n\n"
        f"Our intent:\n{our_intent}\n\n"
        f"Their intent:\n{their_intent}"
    )
    if guidance:
        user_message += f"\n\nUser guidance for resolving the conflict:\n{guidance}"

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": MERGE_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
    )
    return _extract_json(response.choices[0].message.content)
