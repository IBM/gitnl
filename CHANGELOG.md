# Changelog

All notable changes to this project will be documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed
- `gitnl diff`, `gitnl merge` and `gitnl init` now work from any directory inside the repository.

## [0.1.0] - Unreleased

### Added
- `gitnl diff`: standard git diff plus an LLM-generated intent description for natural-language files.
- `gitnl merge`: semantic three-way merge for natural-language files changed on both branches (intent extraction,
  compatibility check, merged content, ours/theirs/guidance resolution); code files are merged by `git merge`.
- Pass-through of every other git command, option and argument to `git`.
- Two-level configuration (`.gitnl/config`, `~/.gitnl/config`) and persisted merge intents under `.gitnl/merges/`.

[unreleased]: https://github.com/IBM/gitnl/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/IBM/gitnl/releases/tag/v0.1.0
