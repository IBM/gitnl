# gitnl

This repo implements the `gitnl` tool. Refer to the README.md to understand what it does, and to CONTRIBUTING.md for the development setup, testing, and the overall repo structure.

## General instructions

Generate Markdown using only ASCII characters. Do not use Unicode symbols, emoji, decorative bullets, smart quotes, em dashes, checkmarks, arrows, box-drawing characters, or any non-ASCII characters. Use standard Markdown syntax only (-, *, 1., #, etc.).

## Keeping documentation up to date

The README.md is the source of truth for user-visible behavior, so it must stay in sync with the code. Whenever you change behavior, CLI surface, configuration, or the files gitnl writes (such as `.gitnl/`), update the README.md in the same change. The README is for users only: put development setup, testing, and source layout in CONTRIBUTING.md, and update CONTRIBUTING.md whenever you change the development workflow or the source layout. If the README contradicts the code, fix the README (or flag the discrepancy to the user if the intended behavior is unclear). Do not finish a task until the README reflects the final state.

## Contributions

Every Python and TOML file under `src/` and `tests/` must start with the line `# SPDX-License-Identifier: Apache-2.0`. Commits must be signed off (`git commit -s`).
