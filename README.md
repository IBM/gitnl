# gitnl

**Git for natural language.** A CLI wrapper around Git that adds semantic diff and merge for prompt files and other natural-language (NL) artifacts, while leaving standard Git behavior completely intact for code.

[![CI](https://github.com/IBM/gitnl/actions/workflows/ci.yml/badge.svg)](https://github.com/IBM/gitnl/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)

---

## Why

Git's line-based diff and merge work well for source code. They work poorly for prompts. When two branches each rewrite the same paragraph of a system prompt, `git merge` produces conflict markers - but no understanding of what each change was trying to achieve or whether the two intents are even compatible.

gitnl solves this by routing NL files through an LLM-assisted workflow that reasons about *intent*, not line positions.

---

## What it does

| Scenario | gitnl behaviour |
|---|---|
| `gitnl diff` on a code file | Standard `git diff` output |
| `gitnl diff` on an NL file | Standard diff **+** LLM-generated one-paragraph intent description |
| `gitnl merge` - code files | Delegated entirely to `git merge` |
| `gitnl merge` - NL file, only one branch changed | Fast-forward to that version |
| `gitnl merge` - NL file, both branches changed | Full semantic merge: extract intents, check compatibility, generate merged file, persist intent |
| Incompatible NL intents | Interactive: show both intents, then accept ours, accept theirs, or provide guidance |

The LLM is a merge *assistant*, not an author. It cannot introduce new behavioral requirements, constraints, or objectives - only combine accepted changes from the two branches.

### Drop-in replacement for git

`gitnl` accepts any git command. The command line is matched against the declarative description in [`src/gitnl/supported.toml`](src/gitnl/supported.toml), which lists the commands and argument combinations gitnl extends. Anything that does not match (other commands, options such as `--stat`, global flags such as `-C`, path arguments, unexpected argument counts) is passed to `git` unchanged, with inherited stdio and the same exit code.

---

## Requirements

- Python >= 3.12
- Git on `$PATH`
- An OpenAI-compatible LLM endpoint (OpenAI, Azure OpenAI, Ollama, vLLM, LiteLLM, etc.)

---

## Installation

```text
# Recommended: install as an isolated uv tool, straight from GitHub
uv tool install git+https://github.com/IBM/gitnl

# Or from a clone
git clone https://github.com/IBM/gitnl
cd gitnl
uv tool install .
```

After installation, `gitnl` is available on `$PATH`.

---

## Quick start

### 1. Initialise a repository

```bash
cd your-repo
gitnl init
```

This creates `.gitnl/config` (with a commented template) and `.gitnl/merges/`.

### 2. Configure the LLM

Edit `.gitnl/config` (repository-level) or `~/.gitnl/config` (user-level):

```ini
[llm]
endpoint = https://api.openai.com/v1
model = gpt-4o
```

Set your API key - **never in a config file**:

```bash
# In your shell
export GITNL_API_KEY=sk-...

# Or in a .env file at the repo root (gitignore it)
echo "GITNL_API_KEY=sk-..." >> .env
```

gitnl loads `.env` automatically via `python-dotenv`. A shell-set variable always wins over `.env`.

### 3. Diff with intent

```bash
gitnl diff                  # working tree vs HEAD
gitnl diff feature          # working tree vs branch
gitnl diff main..feature    # branch1 vs branch2 range syntax
gitnl diff main feature     # two refs
```

For NL files you'll see the standard diff followed by:

```
--- NL Intent ---
This change shifts the agent toward collecting missing information before
answering and prioritises concise responses over exhaustive explanations.
-----------------
```

### 4. Merge with semantic resolution

```bash
gitnl merge feature
```

- Code files: handled by `git merge` as normal.
- NL files changed only on one branch: accepted automatically.
- NL files changed on both branches: the semantic merge workflow runs (status updates are shown on `stderr`).

If the intents are compatible, the merge completes without interaction. If they conflict:

```
[gitnl] Merging NL file: prompts/system.md
[gitnl]   Analyzing intent for current branch (ours)...
[gitnl]   Analyzing intent for incoming branch (theirs)...
[gitnl]   Checking intent compatibility...
[gitnl]   Summarizing conflict...

Conflict detected in: prompts/system.md

Our intent:
The change requires the agent to always include exact pricing information.

Their intent:
The change strips all detail to a single sentence per option.

Conflict:
Ours requires exact pricing details, while theirs limits each option to one sentence.

Accept [O]urs / accept [T]heirs / provide [G]uidance:
```

The `Conflict:` line is a very concise LLM-generated description of the conflict, shown to help you decide. Type `o` to keep our version, `t` to take their version, or `g` to provide freeform guidance, after which gitnl generates the merged file using that guidance.

The output of `git merge` is shown as usual. If `git merge` refuses to run (for example because of uncommitted local changes, unrelated histories, or a merge already in progress), gitnl prints git's error, exits with a non-zero status, and does not touch any files.

When the merge finishes, gitnl lists any paths that are still unmerged (code conflicts left by `git merge` and NL files whose semantic merge failed) and exits with status 1, so you can resolve them, `git add` them, and run `git commit`. Only when nothing is left unmerged does gitnl report that all merges are resolved and staged, and instruct you to run `git commit` to complete the merge. If the merged output still contains new git conflict markers (`<<<<<<< `, `>>>>>>> `, or `=======`), gitnl reports an error for that file and leaves it unresolved and unstaged.

---

## Try it: the demo branches

This repository has three demo branches, `base`, `example1` and `example2`, that each change the same small prompt,
[example/code-review-skill.md](example/code-review-skill.md). Plain git gets both merges wrong: merging `example1` into
`base` gives a line conflict although the changes are compatible, and merging `example2` into `base` succeeds cleanly but
produces a prompt that contradicts itself. Run the same merges with gitnl to compare:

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

See [example/README.md](example/README.md) for details.

---

## File classification

By default:

| Extension | Classification |
|---|---|
| `.prompt`, `.md`, `.txt` | NL |
| Everything else | Code |

Override with glob patterns in `.gitnl/config`:

```ini
[nl]
prompts/**
docs/agent_specs/*.yaml

[code]
docs/generated/*.md
```

Precedence (highest first): `[code]` globs -> `[nl]` globs -> extension defaults.

---

## Configuration reference

### `.gitnl/config` (repository) and `~/.gitnl/config` (user)

Both files use INI format. Repository values override user values for the same keys.

```ini
[llm]
endpoint = https://api.openai.com/v1   # base URL of OpenAI-compatible API
model    = gpt-4o

[nl]
prompts/**                             # treat as NL regardless of extension
docs/agent_specs/*.yaml

[code]
docs/generated/*.md                    # treat as code regardless of extension
```

**Secrets must never be stored in config files.** Use `GITNL_API_KEY` env var or `.env`.

### Environment variables

| Variable | Purpose |
|---|---|
| `GITNL_API_KEY` | API key for the LLM endpoint |
| `GITNL_DEBUG=1` | Re-raise unexpected exceptions instead of printing a generic error |

---

## Persisted merge artifacts

After each semantic merge gitnl writes:

```
.gitnl/
  merges/
    index               <- one line per merged file: "<path> <sha>"
    <sha>/
      intent.md         <- the merged intent paragraph
```

The SHA is a content hash of the intent text - identical intents share storage. Whether `.gitnl/` is committed or gitignored is the team's choice (same as `.vscode/`).

---

## Non-goals (v1)

- Prompt quality assessment or validation
- Automatic prompt improvement
- Section-level analysis within a single file
- Verification that merged prompts achieve their intended behaviour
- Provider-specific integrations (the `base_url` parameter is the only customisation point)

---

## Contributing

Bug reports, ideas, discussions, and contributions are welcome. Every pull request from a contributor who is not a maintainer must be
linked to an [issue](https://github.com/IBM/gitnl/issues); for a substantive change, open the issue and wait for maintainer
feedback before you start implementing. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
contribution process, including the policy on AI-assisted contributions, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) for
the code of conduct. The project maintainers are listed in [MAINTAINERS.md](MAINTAINERS.md).

## Security

To report a security vulnerability, see [SECURITY.md](SECURITY.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).
