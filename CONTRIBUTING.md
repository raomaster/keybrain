# Contributing to KeyBrain

Thank you for your interest in contributing! KeyBrain is an open-source framework for AI-powered personal knowledge management.

## How to report bugs

Open an issue with:
- **OS and version** (macOS 15, Ubuntu 24.04, Windows 11, etc.)
- **KeyBrain version** (from `cat $KB_VAULT/VERSION`)
- **Steps to reproduce**
- **Expected vs actual behavior**
- **Relevant logs** (from `$KB_VAULT/logs/`)

## How to propose features

Open an issue with:
- **Problem:** What problem does this solve?
- **Proposed solution:** How should it work?
- **Alternatives considered:** What else did you evaluate?

## How to contribute skills

Portable KeyBrain skills live in `setup/skills/`. Agent-specific integrations live under `setup/integrations/<agent>/`.

Requirements:
- Portable `SKILL.md` files must have YAML frontmatter with `name` and `description`
- Legacy `skill.md` command files must have YAML frontmatter with `description`
- If the description contains `: `, wrap it in double quotes
- Must include a test section with manual verification steps
- Must be in English (translations welcome as separate PRs)

## Pull requests

1. Fork the repo and create a feature branch
2. Write tests for new functionality
3. Ensure all tests pass: `python3 -m pytest tests/ -v`
4. Ensure smoke tests pass: `bash setup/test-install.sh` (on Windows, also `pwsh -File tests\windows\smoke.ps1`)
5. Add a CHANGELOG entry under `[Unreleased]`
6. Submit PR with clear description of changes

## Safety-sensitive changes

Changes touching `kb update`, `process-inbox.sh`, git behavior, or `inbox/` handling must preserve user data by default.

- Do not add destructive git commands such as `git reset --hard`
- Keep `inbox/.archive/` out of pending-file counts, inbox processing and the search index
- Keep `tests/unit/test_update_keeps_knowledge.py` passing: an update must never change a note
- Add tests for dirty git state, pending inbox files, and cancellation paths
- Update [AGENT_SAFETY.md](AGENT_SAFETY.md) when agent-facing safety rules change
- Update [SECURITY.md](SECURITY.md) when a change adds a new risk or removes one
- Keep every `.ps1` plain ASCII (or save it with a UTF-8 BOM): Windows PowerShell 5.1 misreads UTF-8 without one
- Run `ruff check bin tests` and `shellcheck -S warning` on the scripts you changed; CI runs both

## Releases

Bump `VERSION`, move the `[Unreleased]` entries in the CHANGELOG under the new version, tag `vX.Y.Z` and publish the release on GitHub. The `Release assets` workflow then attaches `keybrain-X.Y.Z.tar.gz`, `SHA256SUMS` and a build provenance attestation, which `kb update` checks. It fails if `VERSION` doesn't match the tag. To add the files to a release published before the workflow existed, run the workflow by hand with that tag.

## Code of Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). Please read it before participating.
