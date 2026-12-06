# Demo: semantic merge of a prompt

`code-review-skill.md` is a small prompt: a "code review skill" for an AI agent. Three demo branches were created from the
same commit on `main`, and each changes this one file:

| Branch | Change to the prompt |
|---|---|
| `base` | adds security to the focus areas and says "Do not attempt to fix any of the issues you discover." |
| `example1` | asks for a friendly, constructive tone |
| `example2` | tells the agent to fix low risk issues itself and log them |

Why this is interesting:
- Merging `example1` into `base`: plain `git merge` reports a conflict because both branches edited the same line, although
  the changes are compatible.
- Merging `example2` into `base`: plain `git merge` succeeds because the edits touch different lines, and silently produces
  a prompt that contradicts itself ("do not fix" and "fix low risk issues").

`gitnl merge` looks at intent instead of lines. For a file changed on both branches it describes the intent of each change,
asks the LLM whether the two intents are compatible, and then either writes and stages a merged prompt (finish with
`git commit`) or shows both intents with a short conflict summary and asks you to accept ours, accept theirs, or provide
guidance. The branches are designed so that `example1` is compatible with `base` and `example2` is not.

## Run it

You need Git, gitnl (see the main README), and an OpenAI-compatible LLM endpoint.

```bash
git clone https://github.com/IBM/gitnl
cd gitnl
gitnl init
# set [llm] endpoint and model in .gitnl/config, and export GITNL_API_KEY in your shell
git switch base

# 1. Compatible intents
git merge origin/example1          # plain git: CONFLICT in example/code-review-skill.md
git merge --abort
gitnl merge origin/example1        # semantic merge; inspect the result with: git diff --cached
git reset --hard origin/base       # start over

# 2. Conflicting intents
git merge --no-commit origin/example2   # plain git: clean merge, contradictory prompt (see: git diff --cached)
git merge --abort
gitnl merge origin/example2        # semantic check of the two intents
git reset --hard origin/base
```

The verdicts and the merged text come from the LLM, so they can differ between runs and between models.

Known limitation: `gitnl merge` currently runs `git merge` before the semantic step. When plain git merges cleanly, as in
the `example2` case, git commits that merge before gitnl compares the intents, so the semantic step works on the merge
commit. `git reset --hard origin/base` undoes both the commit and anything gitnl staged.

The branches `base`, `example1` and `example2` and the file `example/code-review-skill.md` are fixtures for this demo.
Please do not change them in pull requests.
