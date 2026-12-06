## Contributing In General
Our project welcomes external contributions. If you have an itch, please feel
free to scratch it.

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

## Communication
Use [GitHub Issues](https://github.com/IBM/gitnl/issues) for bugs and feature requests and
[GitHub Discussions](https://github.com/IBM/gitnl/discussions) for questions and design discussions. Please discuss new
ideas and reach consensus with the maintainers before implementing them.

## Setup
Install [uv](https://docs.astral.sh/uv/) and Python 3.11 or newer, then run `uv sync --extra dev`. To
try the CLI from your working tree, run `uv tool install --editable --reinstall .`.

## Testing
Run `uv run pytest tests/ -v`. The tests are fully mocked and need neither a real git repository
nor an LLM endpoint. Add or update tests for every behavior change.

## Coding style guidelines
Keep README.md in sync with behavior changes. Write Markdown using ASCII characters
only. Start every Python and TOML file under `src/` and `tests/` with the SPDX line shown above. Sign off every commit.
