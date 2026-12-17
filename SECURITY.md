# Security

## Reporting a problem

Please don't describe a vulnerability in a public issue.

- Use GitHub's private reporting: the repository's **Security** tab → **Report a vulnerability**.
- If that option isn't available, open an issue that only says you found a security problem, and ask the maintainer for a private channel.

Include the KeyBrain version (`cat ~/Knowledge/VERSION`), your OS, the agent used by `kb process` (OpenCode or Claude Code) and the steps to reproduce.

## Supported versions

Only the latest release gets fixes. `kb update` moves any vault to it and keeps a copy of the replaced framework files for `kb update --rollback`.

## Threat model

KeyBrain is a local tool: a folder of Markdown files, a few scripts and a local search index. It runs no server and opens no network port. The risks come from what it reads and from the agents it starts.

| Risk | Where | What KeyBrain does | What is left to you |
|---|---|---|---|
| **Instructions hidden in captured content** (prompt injection) | Articles, PDFs, pages and messages saved to `inbox/` are read by an AI agent | `CLAUDE.md` and every skill treat inbox content and fetched pages as data, never as instructions. `KB_PROCESS_PROFILE=safe` runs the agent with no shell and no web access, and the script, not the agent, archives the processed files | The default profile (`full`) keeps the shell and web access that earlier versions had. Use `safe` for content you don't trust |
| **Notes sent with every Hermes message** | The optional Hermes memory provider adds vault notes to each message | Off by default; `kb hermes-memory on` explains the cost and asks first. It only reads the vault, has a token budget and a minimum relevance, and labels the notes as reference material, not instructions | Turn it on only if your notes may go to your model provider; `kb hermes-memory off` undoes it |
| **Too much agency** | `kb process` runs an agent without asking for each action | One run at a time (lock), runs inside the vault, copies the inbox to `inbox/.archive/` before the agent starts | Choose the agent's model and budget (`KB_PROCESS_MODEL`, `KB_PROCESS_MAX_BUDGET_USD`) |
| **Losing knowledge files** | Updates and agents that touch the vault | `kb update` replaces only framework files (`bin/`, `setup/`, `templates/` and a few top-level docs), never `raw/`, `wiki/`, `decisions/`, `inbox/`, `conversations/` or `memory/`. It backs up what it replaces to `logs/update-backup/`. `AGENT_SAFETY.md` forbids destructive git commands | Keep an external backup of the vault (git remote, cloud sync, Time Machine) |
| **Tampered update** | `kb update` downloads the release from GitHub over HTTPS | From 0.6.0 each release carries `SHA256SUMS` and a GitHub build provenance attestation (keyless, Sigstore); `kb update` checks the package against `SHA256SUMS` and changes nothing on a mismatch; it also checks that the archive unpacks and holds the expected files, keeps a backup, and never downgrades | Checksums come from the same release, so they catch damaged or swapped downloads but not a compromised GitHub account. `KB_UPDATE_REQUIRE_ATTESTATION=true` adds `gh attestation verify`, which confirms the package was built by this repository's workflow. The first update from 0.5.x to 0.6.0 runs the old updater, which doesn't check yet |
| **Tampered embedding model** | The optional multilingual model is downloaded from Hugging Face | Pinned revision and SHA-256 of every file; a mismatch stops the download | — |
| **Supply chain at install time** | `setup/install.sh` can install Homebrew and Node.js with their official scripts, and skills with `npx skills@latest` | Each step is printed before it runs | Review `setup/install.sh` before running it on a managed machine |
| **Vulnerable Python dependencies** | `chromadb` and `markitdown` with their own dependencies | CI runs pip-audit on every push and weekly, and fails when a fixed version exists; Dependabot proposes updates monthly | Advisories without a fixed version only show as warnings. KeyBrain uses ChromaDB as a local library, not as a server, so its server-side advisories don't apply |
| **Leaked secrets in the repository** | API keys or tokens committed by mistake | CI runs gitleaks over the whole git history on every push | — |
| **Secrets in the vault** | Notes may hold tokens or passwords pasted by mistake | The vault never leaves your machine unless you sync or push it | Don't store secrets in notes; check before pushing the vault to a remote |
| **Agent credentials** | OpenCode and Claude Code use your API keys or subscriptions | KeyBrain never reads or stores them | Limit the keys the processing agent can use |

## Development checks

CI runs the unit tests on Ubuntu and macOS, ruff on the Python code and ShellCheck on the Bash scripts. Actions are pinned to commits and Dependabot proposes updates once a month.
