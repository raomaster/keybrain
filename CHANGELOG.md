# Changelog

All notable changes to KeyBrain will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]
### Added
- Safety preflight for `kb update`: pending inbox detection, dirty git detection, explicit backup/abort/commit/risky-continue choices, and typed confirmation before replacing framework files.
- `AGENT_SAFETY.md` and safe update documentation for agents and users.
- Inbox safety archives: `kb process` copies active inbox files to `inbox/.archive/<timestamp>/` before delegating processing.
- User and agent warnings to keep external vault backups and avoid destructive update commands such as `git checkout` and `git reset --hard`.
- KeyBrain skills now document how to set the model, variant, effort, and budget used by `kb process`.

### Changed
- `kb status` and inbox processing ignore `inbox/.archive/` so archived originals are not treated as pending work.
- `.gitignore` now keeps active inbox content out of version control while preserving `inbox/.gitkeep`.

## [0.4.1] - 2026-06-16
### Added
- `kb cron status`, `kb cron print`, and `kb cron install` for inspecting and generating process/dream cron entries without changing existing installations by default.
- `kb doctor` for non-destructive installation diagnostics across vault structure, commands, runtime, processor agent, cron, git remotes, and Obsidian settings.
- Optional inbox processor model controls: `KB_PROCESS_MODEL`, `KB_PROCESS_VARIANT`, `KB_PROCESS_EFFORT`, and `KB_PROCESS_MAX_BUDGET_USD`.
- Installer-managed Obsidian ignore filters for framework files (`setup/`, `CLAUDE.md`, `INSTALL-PROMPT.md`) while preserving existing vault settings.

### Changed
- `process-inbox.sh` now passes configured model options to OpenCode or Claude Code and logs the selected model settings.
- New installer runs copy framework files without inheriting the source repo's `.git` metadata; existing vault repositories are left untouched.

## [0.4.0] - 2026-05-23
### Added
- Universal `keybrain` agent skill for natural KB search, durable capture, inbox processing, indexing, and maintenance workflows.
- Installer support for `npx skills@latest` to install the universal skill globally for Claude Code, Codex, OpenCode, GitHub Copilot, Cursor, Gemini CLI, and Antigravity.
- Manual global fallback skill installation for Claude Code, Codex, generic `.agents`, OpenCode, Copilot, Cursor, Gemini CLI, Antigravity 2.0, and Antigravity CLI.
- Unit tests for universal skill manual installation and `npx skills` agent targeting.

### Changed
- Claude Code now receives the transversal `keybrain` skill instead of KeyBrain being modeled primarily as Claude-only slash commands.
- Hermes integration moved under `setup/integrations/hermes/` so `setup/skills/` is a clean portable skills source for `npx skills`.
- OpenClaw and Hermes remain dedicated integrations because their skill/instruction formats are agent-specific.
- `kb update` now falls back to the latest GitHub tag when no GitHub Release is available yet.

## [0.3.2] - 2026-05-01
### Added
- Hermes Agent support: `install_hermes_skills()` installs KeyBrain skills to `~/.hermes/skills/keybrain/` with full SKILL.md including semantic search, inbox management, indexing, dreaming, and framework updates.
- `configure_hermes_soul_md()` injects KeyBrain instructions into `~/.hermes/SOUL.md` idempotently with priority rules, command reference, and typical workflow.
- Installer detection and prompt for Hermes Agent during setup (step 11f).
- Unit tests for Hermes installer functions: skill installation, SOUL.md creation/append/skip, parent dir creation, and content verification.
- Hermes SKILL.md establishes KeyBrain as primary memory source with priority rules: search first, save decisions without asking, fall back to Hermes memory only for session-only context.

## [0.3.1] - 2026-04-27
### Added
- `KB_PROCESS_AGENT` to select the inbox processing backend (`opencode` by default, `claude` optional).
- Installer detection and prompt for OpenCode vs Claude Code during setup.
- `KB_VENV` and `KB_CHROMADB` support to keep runtime artifacts outside synced vaults.

### Changed
- `process-inbox.sh` now uses OpenCode by default for corporate environments where Claude Code is not approved.
- Python wrappers now respect `KB_VENV` and support both Unix `bin/python3` and Windows `Scripts/python.exe` virtual environments.

### Fixed
- `kb process` no longer requires Claude login when OpenCode is configured.
- `process-inbox.sh` re-indexing works when the Python runtime lives outside `$KB_VAULT`.

## [0.3.0] - 2026-04-27
### Added
- `ROADMAP.md` with the planned path for Codex knowledge capture, safer inbox processing, and future multi-agent adapter support.
- Codex support: `configure_codex_agents_md` installs `~/.codex/AGENTS.md` idempotently with KeyBrain instructions, including `--add-dir $KB_VAULT` note for vault search access.
- `KB_AUTO_COMMIT` and `KB_AUTO_PUSH` env vars for `process-inbox.sh`: git operations are fully opt-in — the vault may live in Google Drive, OneDrive, or any backup system that doesn't use git.

### Changed
- Repositioning: KeyBrain framed as persistent memory and research base for AI coding agents (Claude Code, Copilot, Cursor) instead of generic personal knowledge base
- README rewrite: new tagline, new "What is KeyBrain?" section, new "Why KeyBrain?" section with Karpathy reference, install prompt aligned to agent-memory framing
- Repo URL placeholder replaced with actual `raomaster/keybrain`

### Fixed
- `kb-process` skill: removed automatic `git commit && git push` step — vault may live in Google Drive, OneDrive, or any non-git backup system.
- `process-inbox.sh`: removed automatic git commit and push — both are now opt-in via `KB_AUTO_COMMIT=true` and `KB_AUTO_PUSH=true` env vars.
- YouTube URLs in `kb-add` now use markitdown to extract title, description, and transcript directly
- `process-inbox` uses markitdown for YouTube instead of WebFetch/Playwright
- `kb-update` version comparison (strip `v` prefix from git tags)

## [0.1.0] - 2026-04-14
### Added
- Vault structure (inbox, raw, wiki, decisions, conversations)
- `kb` CLI with `KB_VAULT` env var for configurable paths
- install.sh (macOS, Linux, WSL2) + install.ps1 (Windows)
- Platform detection and interactive path selection
- markitdown for multi-format inbox (PDF, Word, Excel, PPT, YouTube)
- ChromaDB for local semantic search
- Multi-agent skills via agentskills.io (7 skills: add, capture, compile, health, permissions, process, search)
- `kb update` with agent notification
- Self-documenting initial content (articles, ADR, wiki index)
- Step-by-step use cases (7 scenarios)
- CI with GitHub Actions (macOS + Ubuntu 24.04)
- CONTRIBUTING.md + CODE_OF_CONDUCT.md
- ChatGPT import tool (`kb-import-chatgpt`)
- Post-commit git hook for automatic commit capture
- Unit tests for CLI, inbox processing, and indexing
