# Contributing to gitnl

Our project welcomes external contributions. If you have an itch, please feel
free to scratch it! 

This document describes how to propose changes, set up a
development environment, run the tests, and find your way around the code. For
what gitnl does and how to use it, see the [README](README.md).

- [Contributing in general](#contributing-in-general)
- [Communication](#communication)
- [Development setup](#development-setup)
- [Testing](#testing)
- [Project layout](#project-layout)
- [Coding style guidelines](#coding-style-guidelines)
- [Submitting a pull request](#submitting-a-pull-request)
- [Legal](#legal)

## Contributing in general

To contribute code or documentation, please submit a [pull request](https://github.com/IBM/gitnl/pulls).

A good way to familiarize yourself with the codebase and contribution process is
to look for and tackle low-hanging fruit in the [issue tracker](https://github.com/IBM/gitnl/issues).
Before embarking on a more ambitious contribution, please quickly [get in touch](#communication) with us.

**Note: We appreciate your effort, and want to avoid a situation where a contribution
requires extensive rework (by you or by us), sits in backlog for a long time, or
cannot be accepted at all!**

### Proposing new features

If you would like to implement a new feature, please [raise an issue](https://github.com/IBM/gitnl/issues)
before sending a pull request so the feature can be discussed. This is to avoid
you wasting your valuable time working on a feature that the project developers
are not interested in accepting into the code base.

Please discuss new ideas with the maintainers in a GitHub issue or in
[GitHub Discussions](https://github.com/IBM/gitnl/discussions) and reach consensus on the approach before you start
implementing. Pull requests for features that were not discussed first may be closed.

### Fixing bugs

If you would like to fix a bug, please [raise an issue](https://github.com/IBM/gitnl/issues) before sending a
pull request so it can be tracked.

### Merge approval

The project currently has a single maintainer. A change needs the approval of a maintainer listed in
[MAINTAINERS.md](MAINTAINERS.md) and passing CI and DCO checks.

## Communication

Use [GitHub Issues](https://github.com/IBM/gitnl/issues) for bugs and feature requests and
[GitHub Discussions](https://github.com/IBM/gitnl/discussions) for questions and design discussions. Please discuss new
ideas and reach consensus with the maintainers before implementing them.

To report a security vulnerability, do not open a public issue; follow [SECURITY.md](SECURITY.md) instead.

## Development setup

Prerequisites:

- [uv](https://docs.astral.sh/uv/)
- Python >= 3.11
- Git on `$PATH`

Fork the repository on GitHub, then clone your fork and install the development dependencies:

```bash
git clone https://github.com/<your-username>/gitnl
cd gitnl
uv sync --extra dev
```

This creates a `.venv/` with gitnl installed in editable mode together with the test dependencies.

### Running your local changes

To try the CLI from your working tree, choose one of the following:

- Editable tool install (recommended for CLI testing). Changes to your local source files take effect immediately
  whenever you run `gitnl` on your `$PATH`:

  ```bash
  uv tool install --editable --reinstall .
  ```

  If you installed non-editably, rerun `uv tool install --reinstall .` to pick up the latest local changes.

- Inside the project virtual environment, without touching your global tools:

  ```bash
  uv run gitnl diff
  ```

To exercise commands that call the LLM, configure an endpoint as described in the README
([Configure the LLM](README.md#2-configure-the-llm)). Set `GITNL_DEBUG=1` to get full tracebacks for unexpected
exceptions instead of the generic error message.

## Testing

```bash
uv run pytest tests/ -v
```

The tests are fully mocked and need neither a real git repository nor an LLM endpoint. Add or update tests for every
behavior change. CI runs the same command on Linux, macOS and Windows with Python 3.11, 3.12 and 3.13, and also checks
the SPDX license line (see [Legal](#legal)).

## Project layout

```
src/gitnl/
  cli.py         - entry point: match against supported.toml, dispatch or pass through to git
  supported.toml - declarative list of commands/arguments gitnl extends
  supported.py   - loader and matcher for supported.toml
  config.py      - two-level INI config loader
  classify.py    - NL vs code routing
  git.py         - git subprocess wrappers
  llm.py         - OpenAI-compatible LLM client and prompts
  diff.py        - gitnl diff implementation
  merge.py       - gitnl merge implementation
  artifacts.py   - .gitnl/merges/ persistence
tests/           - unit tests (one file per module)
example/         - demo prompt and instructions (see "Try it" in the README)
```

To make gitnl handle a new git command or argument combination, add it to `src/gitnl/supported.toml` and implement the
handler; anything not listed there is passed through to `git` unchanged.

## Coding style guidelines

- The [README](README.md) is the source of truth for user-visible behavior. Update it in the same change whenever you
  change behavior, CLI surface or configuration. Update this file when you change the development workflow or the
  project layout.
- Write Markdown using ASCII characters only.
- Start every Python and TOML file under `src/` and `tests/` with the SPDX line shown in [Legal](#legal).
- Sign off every commit (`git commit -s`).

## Submitting a pull request

1. Make sure the change was discussed with the maintainers first (see [Contributing in general](#contributing-in-general)).
2. Create a branch in your fork, make your change, and add or update tests.
3. Run `uv run pytest tests/ -v` and make sure it passes.
4. Commit with sign-off (`git commit -s`) and open a pull request against `main`. Fill in the pull request template
   checklist.

## Legal

Each Python and TOML file under `src/` and `tests/` must start with the following SPDX license line:

```
# SPDX-License-Identifier: Apache-2.0
```

We have tried to make it as easy as possible to make contributions. This
applies to how we handle the legal aspects of contribution. We use the
same approach - the [Developer's Certificate of Origin 1.1 (DCO)](https://github.com/hyperledger/fabric/blob/master/docs/source/DCO1.1.txt) - that the Linux(R) Kernel [community](https://elinux.org/Developer_Certificate_Of_Origin)
uses to manage code contributions.

We simply ask that when submitting a patch for review, the developer
must include a sign-off statement in the commit message.

Here is an example Signed-off-by line, which indicates that the
submitter accepts the DCO:

```
Signed-off-by: John Doe <john.doe@example.com>
```

You can include this automatically when you commit a change to your
local git repository using the following command:

```
git commit -s
```
