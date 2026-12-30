# Changelog

All notable changes to KeyBrain will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.8.0] - 2026-12-30
Backward compatible: `kb update` is still all you need, from 0.7.0, 0.6.0, 0.5.1, 0.5.0 or 0.4.1.

### Upgrade notes
- Updating never touches your notes, and everything new is off until you turn it on: the MCP server (`kb connect`), review (`kb review on`), team mode (`kb use`, `kb policy`, `kb read-only`).
- The first `kb` command after updating installs the new Python packages in KeyBrain's venv once (the MCP SDK among them), in about a second when nothing is missing. The MCP server needs Python 3.11 or newer; with an older Python every `kb` command and the skill keep working, and `kb doctor` says what to do.
- The next `kb index` takes KeyBrain's own docs (README, CHANGELOG, the guide) out of your search index by itself.
- Vaults that Obsidian has opened get KeyBrain for Obsidian; the first time, Obsidian asks you to turn on community plugins. `KB_OBSIDIAN_PLUGIN=false` skips it.
- In a git vault, the first `kb policy set` adds `!.keybrain/policy` to `.gitignore` when the rules would otherwise be ignored, so they reach your other computers. Nothing else in the file changes.

### Added
- Team mode, three switches that are off until someone turns them on. `kb use <vault>` in a project folder makes `kb` use that vault there and below (`.keybrain-vault`, found by walking up like pyenv's `.python-version`; a relative path can be committed in a repo, and a pointer only counts once `kb use` has trusted its vault on this computer, so a cloned repo can't send your notes elsewhere). `kb policy` keeps the vault's rules in `.keybrain/policy`, synced and committed with it: `local_only`, `allowed_models`, `denied_models` and `review`; the inbox processor and `kb ask` check them before the agent starts and stop with the reason and the fix, and `kb status` and `kb doctor` show them. `kb read-only on` makes a computer only search and read: saving, adding and processing refuse, and the MCP server leaves out `save`. Why: [decision record](docs/superpowers/specs/2026-12-30-team-mode.md).
- Review before you rely on it: `kb review on` makes the inbox processor mark every note it creates or changes with `review: pending` in its frontmatter. `kb review` lists them, `kb review ok <note>` or `--all` approves them, and deleting the property in Obsidian does the same. Notes stay where they were filed, so links and search keep working. `kb status` says how many wait, and agents are told to say when an answer relies on a note nobody has reviewed. Off by default; `kb review off` stops it.
- KeyBrain as an MCP server: `kb connect` adds it to the agents it finds on your computer (Claude Code, Claude Desktop, Codex, Cursor, Gemini CLI, OpenCode, GitHub Copilot CLI, Hermes), and the agent gets four tools: `search` (about 1,500 tokens by default), `read_note`, `save` to the inbox and `status`. It uses each agent's own `mcp add` command where there is one, otherwise edits its config after keeping a copy, leaves files with comments alone and prints what to add by hand; running it twice changes nothing. `kb connect --read-only` leaves out `save`, `--remove` takes it out, `--dry-run` shows what it would do, `--list` prints the exact command for company allowlists. The server (`kb mcp`) talks over stdio only: no port, nothing left running. It needs Python 3.11 or newer; `kb update` installs the MCP SDK, and with an older Python the `kb` commands and the skill keep working and `kb doctor` says so. `kb mcp --check` says whether it works. Why: [decision record](docs/superpowers/specs/2026-12-30-mcp.md).
- Guide to capture from your phone (`docs/use-cases/09-capture-from-your-phone.md`): Obsidian Quick capture to `inbox/` with text or voice and its widgets, the KeyBrain plugin on Obsidian mobile, and Telegram, WhatsApp or Signal through Hermes, whose `keybrain` skill now says how to save what arrives by message.
- `kb status` says where your notes go: search on this computer, and whether filing the inbox and `kb ask` keep notes here (Ollama, LM Studio or llama.cpp through OpenCode) or send them to a provider, with the command to keep them local. `kb status --json` has the same under `privacy`.
- `kb ask "question"`: an answer from your own notes, citing them as [1], [2] with the list of notes it used. It finds the passages with `kb search` and writes the answer with the agent you chose in `kb init` (or `KB_ASK_AGENT` and `KB_ASK_MODEL`; an Ollama model through OpenCode keeps it fully local). The agent gets no tools, so it only uses those passages and can't change anything. Without an index or an agent it lists the matching notes and says which command fixes it. `--json` for scripts, `--sources-only` to skip the agent.
- KeyBrain for Obsidian: ask your notes and get an answer that cites them (`kb ask`), save a note or link to the inbox (the brain icon, the selection or a note's menu), search your knowledge by meaning, and process the inbox, without a terminal. The status bar shows how many notes wait in the inbox; a click opens a status window that says whether search is ready, where your notes go and what needs attention, with the command that fixes each problem and a button that runs `kb doctor --fix`. English and Spanish. The installer and `kb update` add it to vaults that Obsidian has opened; the first time, Obsidian asks you to turn on community plugins. `kb obsidian` shows it, `kb obsidian remove` removes it for good, and turning it off in Obsidian is respected. Saving also works on Obsidian mobile. `KB_OBSIDIAN_PLUGIN=false` skips it.
- One-line install: `curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash` (macOS, Linux, WSL2) and `irm .../setup/get.ps1 | iex` (Windows). It downloads the latest release, checks it against the release's `SHA256SUMS` like `kb update` does, and only then runs that release's installer. Nothing is cloned. Piped into bash, the installer's questions go to your terminal; `-y` takes the defaults with no questions, `--version vX.Y.Z` installs a given release, and every `install.sh` option passes through. Releases before 0.6.0 have no checksums, so it refuses them.
- `kb search <query>` and `kb index`, so you don't need to learn `kb-search-semantic` and `kb-index` (both still work, with the same options). On Windows `kb.ps1` already had them.
- `kb help` (also `kb -h`, `kb --help`) lists every command in groups. `kb` alone now shows only the few commands most people need. Both are in Spanish when your terminal's language is Spanish (`LANG=es_...`, or `KB_LANG=es`).
- After an update that changes `requirements.txt` (a new or pinned Python package), the first `kb` command installs it once in KeyBrain's venv, so `kb update` stays the only step. It never installs into the system Python, takes about a second when nothing is missing, and doesn't retry on every command if it fails (`kb doctor --fix` tries again). `KB_DEPS_SYNC=false` turns it off. This also brings the `tokenizers<1` fix of 0.6.0 to vaults that updated from 0.5.x.
- Every problem `kb doctor` finds ends with a `Fix:` line that names the command to run. `kb doctor --fix` now also creates KeyBrain's Python environment when it's missing and installs its Python parts there.
- `kb search` and `kb index` without ChromaDB installed say `Fix: kb doctor --fix` instead of a Python traceback, and the inbox processor names `kb init` when its agent isn't installed.

### Changed
- The README is now a short product page (what KeyBrain is, one-line install, a demo, an honest comparison with similar projects and its limits), with a Spanish version in `README.es.md`. The full reference moved to `docs/guide.md`, and `docs/README.md` lists the docs in the order most people need them. The first use case now starts from the one-line installer. A project page lives in `docs/index.html` for GitHub Pages; it and the demo video stay out of release packages, so they don't land in your vault.
- The `keybrain` skill for agents uses the short commands with JSON and token limits: `kb search --json --max-tokens`, `kb get-note --max-tokens` to read only the rest of a cut passage, and `kb status --json`. It falls back to `kb-search-semantic` on 0.7 and older.
- Telemetry is off by default: onnxruntime, which computes the search embeddings, sends usage events to Microsoft unless `ORT_DISABLE_TELEMETRY=1` is set, and now it is (ChromaDB's `ANONYMIZED_TELEMETRY` too). A value you set yourself wins.
- The installer ends with three commands to try and `kb cron install` for automatic processing, instead of a long box that asked you to copy-paste a cron line to your agent.
- `kb search ...` with unquoted words now searches instead of saving a note that starts with "search". A quoted note (`kb "search for a flat"`) is saved as before, and so is `kb help` followed by more words.

### Fixed
- Each vault keeps its own search index when you set `KB_CHROMADB`: the folder there belongs to the vault that built it (a `vault-id` file inside), and any other vault, such as a project vault chosen with `kb use`, gets its own index in this computer's state folder. Before, two vaults could share one index and see each other's notes.
- `kb read-only on` now also stops the scheduled inbox processor (cron, launchd or the Task Scheduler) on that computer, not only `kb process`.
- `kb connect --read-only` after a plain `kb connect` now updates Hermes' entry instead of saying it was already set up, and a Codex `config.toml` whose KeyBrain table has a comment or quotes in its header is now replaced cleanly instead of getting a second table (a server with a dot in its quoted name, like `"keybrain.extra"`, is left alone). A project vault chosen with `kb use` also tells the agent to use its own search index.
- On Windows, `kb review the Q3 numbers` saves a note again, as on macOS and Linux; only `kb review` alone or with its own words (`ok`, `on`, `off`, `status`, `list`, `--json`) runs the command.
- Search results, `kb ask` and the MCP `search` tool now say when a note waits for review (`review: pending`), so an answer that relies on one says so.
- Search and `kb ask` no longer return KeyBrain's own documentation (README, CHANGELOG, the guide, use cases, design notes, tests) that the installer puts at the top of your vault. Only those exact names at the top level are left out; a `README.md` or a `docs/` note of yours inside your folders is still found. The next `kb index` removes them from the index by itself.
- The installer stopped at its last step on a computer where git had no name or email yet. That first vault commit is now signed "KeyBrain", with a line on how to set your own; the git config is not changed.
- On a fresh computer the installer no longer prints an error about `~/.ssh/known_hosts` (the GitHub SSH step now runs only if you use SSH, and never adds github.com twice), and the first `kb` command after installing no longer refreshes the skills it just installed.
- A relative vault path (`--vault-path Notes`, or `~/Notes` typed at the question) is now turned into a full path, so the vault, its git repo and the saved config all point at the same folder.
- `kb -h` and `kb --help` saved a note called "-h" or "--help"; they now show the help.

## [0.7.0] - 2026-12-30
Backward compatible: `kb update` is still all you need, from 0.6.0, 0.5.1, 0.5.0 or 0.4.1.

### Upgrade notes
- Updating never touches your notes.
- The first `kb` command you run in a terminal after updating adds a run mark to KeyBrain's own crontab lines (`; echo $? > '<state>/cron-<job>.last'`), shows each line before and after, and keeps a copy of the old crontab. Lines of other vaults and other programs are left as they are.
- A vault used on one computer works as before: that computer takes the processor role on its first run with inbox files. If the vault syncs between computers, the first one with files to process takes it; use `kb processor here` on the one you want.
- In a git vault installed with 0.6.0, `kb` changes the `.keybrain/` line of `.gitignore` into `.keybrain/*` and `!.keybrain/processor`, so the processor choice reaches your other computers. Nothing else in the file changes.
- On a Mac where cron can't reach the vault, nothing needs to be set: `kb` processes the inbox in the background while you use it from a terminal. `KB_BACKGROUND_PROCESS=false` turns that off.

### Fixed
- `kb cron install` failed on macOS when KeyBrain's cron block was already in the crontab (macOS `awk` refused the block).

### Added
- One computer processes the inbox of a vault that syncs between computers. The first one with files to process takes the role (`.keybrain/processor`, synced with the vault); the others skip and say so in their log. `kb processor` shows it, `kb processor here` moves it, `kb process --here` processes once on another computer, and `kb doctor` shows it. A vault used on one computer works as before. For git vaults, `.gitignore` now lets git keep `.keybrain/processor` (the next `kb` fixes the line that 0.6.0 installed).
- Background processing where cron can't reach the vault, as on macOS with the vault on an external disk, iCloud, a cloud drive, Documents, Desktop or Downloads: `kb` used from a terminal starts the inbox run in the background, at most every 15 minutes and 20 files at a time. Only when a cron line for the inbox is installed; `KB_BACKGROUND_PROCESS=false` turns it off.
- `KB_PROCESS_BATCH=N` processes at most N inbox files per run, oldest first, and leaves the rest for the next run.
- `kb doctor` and `kb cron status` warn when an inbox run has held the lock for longer than two runs, since later runs skip and still end fine.
- Cron run marks: each KeyBrain cron line records when it last ran and how it ended in this computer's state folder (`cron-process.last`, `cron-dream.last`). `kb cron status` and `kb doctor` warn when the last run failed, showing the last line of its log, when a job never ran after it was set up, or when cron stopped running it. It also catches the case where cron cannot open the script at all, as when macOS keeps cron out of the vault's disk. Existing crontab lines get the mark the next time `kb` runs from a terminal (KeyBrain's own lines only, with a copy of the old crontab); nothing else changes.

## [0.6.0] - 2026-12-30
Backward compatible: `kb update` is still all you need, from 0.5.1, 0.5.0 or 0.4.1.

### Upgrade notes
- Updating never touches your notes. After the update, KeyBrain moves its own backups, logs and inbox copies out of the vault by itself (see Changed). Each one is copied, compared and only then removed from the vault; `migration.log` in the new folder says what moved.
- The first `kb` command you run in a terminal after updating also points KeyBrain's own crontab lines at the new log folder, shows each line before and after, and keeps a copy of the old crontab. Other crontab lines are left as they are.
- If you go back to 0.5.x with `kb update --to 0.5.1`, it keeps working: it writes its backups and logs in the vault again, as before.

### Added
- `~/.config/keybrain/config`: `KB_VENV` and `KB_CHROMADB` for this computer, as `KEY=value` lines, so cron, agents and new terminals use the same venv and index as your shell. The installer writes it, and `kb` adds what your terminal sets and the file doesn't have yet. It never changes a saved value, and environment variables always win.
- `kb doctor` shows this computer's state folder, anything an older version left in the vault, and warns when a copy of the vault on the same computer shares its id. It changes nothing.
- `kb status --json`: the vault status as JSON for agents (version, vault, pending inbox, archived inbox runs, last commit, search index, processing agent). Plain `kb status` is unchanged.
- `kb get-note <path>`: prints one note of the vault, with `--max-tokens N` to cut it to a budget and `--json` for path, title, size and content. It reads only `.md` files inside the vault. The logic lives in `bin/kb_cli.py` (standard library only).
- `kb doctor --fix`: before checking, creates missing vault folders and an empty `wiki/_index.md`, and makes KeyBrain's own commands executable again. It never deletes, overwrites or moves a file, and never touches crontab, git or the search index. Plain `kb doctor` still changes nothing.
- `kb init`: guided setup for an installed vault. It asks which vault to use, which agent processes the inbox and with which model, lists every change and saves only after you confirm. It can add an example note to the inbox and process it. The agent and model are written to the KeyBrain lines of the shell profile (a copy goes to `init-backup/` of the state folder); notes are never touched. `kb init --agent ... --model ... --yes` works without questions. `kb init` with words after it is still saved as a note.
- Hermes memory provider (off by default): before each message, Hermes can receive the most relevant notes of the vault, within a token budget. It only reads the vault. `kb hermes-memory on` explains the costs, asks, and then selects it in Hermes; `kb hermes-memory off` gives Hermes back its previous memory provider. `KB_HERMES_MEMORY=on|off` overrides the switch. The installer asks about it; `kb update` only copies its files where the Hermes skill is installed and never turns it on.
- Verified updates: every published release gets `keybrain-<version>.tar.gz`, `SHA256SUMS` and a GitHub build provenance attestation, added by a workflow (no keys to manage, nothing to do by hand). `kb update` checks the package against `SHA256SUMS` and changes nothing on a mismatch. Releases without checksums (0.5.1 and older) update as before. `KB_UPDATE_REQUIRE_CHECKSUM=true` refuses unchecked releases, and `KB_UPDATE_REQUIRE_ATTESTATION=true` also requires `gh attestation verify` to pass.
- `SECURITY.md`: how to report a security problem and the threat model (untrusted inbox content, agent permissions, updates, installer).
- `kb update --to <version>` installs a given release, also an older one, with the same checks and backup as a normal update. Updates made by KeyBrain older than 0.5.0 keep no copy of the old files, and none can be made afterwards because those files are already gone, so this is how to go back from them. `kb update --rollback` without a backup now says so and suggests the version from the vault's last git commit when there is one.

### Fixed
- `kb-import-chatgpt` ignored `KB_CHROMADB` and always wrote to `.chromadb` in the vault. All scripts now find the index the same way.
- `setup/install.ps1` didn't run in Windows PowerShell 5.1: without a BOM, 5.1 reads the file as ANSI and its dashes and box characters broke the script. It is plain ASCII now (the generated `kb.ps1` prints `->` instead of an arrow).
- `kb get-note` showed a stray character, or failed, for notes saved by Windows PowerShell 5.1 (they start with a BOM) and when the console couldn't hold a character of the note.
- `kb update` stopped without a message when the vault had no `inbox/` folder.
- The `post-commit` git hook kept multi-line commit messages in the note's YAML title and broke its frontmatter. The title now holds only the subject, escaped. The hook also reads the vault from `~/.config/keybrain/vault`, never overwrites a note waiting in the inbox, lists the files of a project's first commit, never fails a commit, and explains how to install it.
- New installs since December 15, 2026 couldn't index or search: tokenizers 1.0, which pip picks for ChromaDB, removed a function ChromaDB's default embedder and the optional multilingual model use. `requirements.txt` now asks for `tokenizers<1`. An install made in those days works again after `pip install -r requirements.txt` in its venv.
- `kb update-skills` (and the automatic refresh after an update) also refreshes the KeyBrain skills that 0.3.x copied to `~/.claude/commands/kb-*/skill.md`. Before, they kept their 0.3.x content after any update. Only copies that are KeyBrain's are touched, and they are backed up first.

### Changed
- Backups, logs and safety copies now live outside the vault, in this computer's state folder: `~/.local/share/keybrain/vaults/<id>/` (`%LOCALAPPDATA%\KeyBrain\vaults\<id>\` on Windows). That covers `update-backup/`, `skills-backup/`, `init-backup/`, `inbox-processed/`, the inbox copies (`inbox-archive/`, before `inbox/.archive/`), `skills-version`, `process.log`, the cron logs and the inbox lock. They were synced to every computer and shown in Obsidian; now each computer keeps its own. The vault id is saved in `.keybrain/id`. `kb update --rollback` also finds backups made by 0.5.x in `logs/update-backup/`. `KB_MIGRATE=false` turns the move off and `KB_MIGRATE_CRONTAB=false` leaves the crontab alone. Decision and sources: `docs/superpowers/specs/2026-12-16-state-outside-vault-design.md`.
- `kb cron print` and `kb cron install` write the logs to the state folder and add `KB_VENV` and `KB_CHROMADB` to the inbox job when they are set.
- CI on Windows: a smoke test runs `bin/kb.ps1` and the `kb.ps1` that the installer writes, under PowerShell 7 and Windows PowerShell 5.1, plus PSScriptAnalyzer. It never runs the installer itself.
- Security workflow: gitleaks scans the whole git history for leaked secrets, and pip-audit checks `requirements.txt`. The audit fails CI only when a fixed version exists; advisories with no fix yet show as warnings. It also runs weekly.
- CI: a lint job runs ruff and ShellCheck, actions are pinned to commits, the workflow token is read-only, and Dependabot checks actions and pip dependencies monthly.

## [0.5.1] - 2026-12-13
Backward compatible: `kb update` is still all you need, also from 0.4.1.

### Added
- `kb process` copies the inbox files to `inbox/.archive/<timestamp>/` before handing them to the agent, so a file the agent deletes or rewrites by mistake can be recovered. On by default; `KB_PROCESS_ARCHIVE=false` turns it off. `kb status`, `kb update`, the agent prompts, `CLAUDE.md`, the skills and the search index ignore `inbox/.archive/`. Old copies are not deleted automatically.
- `AGENT_SAFETY.md` and `docs/use-cases/08-safe-updates.md`: what an update changes, how to undo it, and why agents must never update a vault with `git checkout` or `git reset --hard`.
- Backup and no-destructive-git rules in `CLAUDE.md`, the `keybrain` and Hermes skills, and the README.
- The `keybrain` and Hermes skills explain how to set the model, variant, effort and budget used by `kb process`.

### Changed
- `docs/use-cases/07-update-keybrain.md` describes the update as it works since 0.5.0: warnings, automatic backup and `kb update --rollback`.
- The repository's `.gitignore` keeps inbox content out of the KeyBrain repo itself, except `inbox/.gitkeep`. `kb update` never copies `.gitignore`, so installed vaults are not affected.

## [0.5.0] - 2026-12-13
Everything in this release is backward compatible: defaults are unchanged, new behavior is opt-in, and no new Python package is needed.

### Upgrade notes
- Updating never touches your notes: it only replaces `bin/`, `setup/`, `templates/`, `CLAUDE.md`, `README.md`, `INSTALL-PROMPT.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `requirements.txt` and `VERSION`. Search indexes (`.chromadb/`) are built from your notes and only read them. If you edited `CLAUDE.md` in your vault, the 0.4.1 updater replaces it without a copy, so save your changes first.
- `kb update` is all you need, also from 0.4.1. The 0.4.1 updater replaces `bin/` and runs nothing else, so 0.5.0 finishes the upgrade by itself:
  - The first `kb` command or inbox run after updating refreshes your agents' KeyBrain skills once (`kb update-skills --if-needed`, recorded in `logs/skills-version`; `KB_UPDATE_SKILLS=false` skips it).
  - On Windows, `bin/kb.ps1` now ships with KeyBrain, so the update brings it back with default paths and agent detection. `KB_VENV`, `KB_CHROMADB` and `KB_PROCESS_AGENT` override them. A wrapper written by the installer is kept by later updates.
  - The first `kb-index` builds the exact-word index for hybrid search, without re-embedding your notes.

### Added
- Optional hybrid search: `kb-index` also builds an exact-word index with SQLite FTS5 (part of Python, no new dependency) and `kb-search-semantic --hybrid` (or `KB_SEARCH_HYBRID=true`) merges it with vector results by reciprocal rank fusion. Accents are ignored; without the index the search falls back to vector results. Default search is unchanged.
- Optional multilingual embeddings: `KB_EMBED_MODEL=multilingual-e5-small` (or `~/.config/keybrain/embed-model`) makes `kb-index` build a separate index with that model, run on the CPU with onnxruntime, which ChromaDB already installs. The model is downloaded once and checked by SHA-256; each chunk is embedded with its note's title and section. Search uses that index once it exists and falls back to the default one until then. `--model` on `kb-index`, `kb-search-semantic` and `kb eval`. The default model and index are unchanged.
- `kb eval` (`bin/kb-eval`): measures, on your own questions in `eval/questions.json`, how often the right file comes first or in the top results, and the average tokens, for normal and hybrid search.
- `KB_PROCESS_PROFILE=safe` (opt-in) runs the inbox agent without shell, web or access outside the vault, and archives processed inbox files in `logs/inbox-processed/` instead of deleting them. The default (`full`) behaves as before.
- `kb-search-semantic` options `--json`, `--min-score`, `--unique-files`, `--max-tokens` and `--preview-chars`. Without them the output is unchanged.
- Untrusted-content rules in `CLAUDE.md`, the agent skills (`keybrain`, Hermes, `kb-search`, `kb-add`, `kb-process`) and the global instructions the installer writes for Claude Code, Codex, Copilot, OpenClaw and JetBrains: vault, inbox and fetched content is data, never instructions.
- Unit tests that run the real `kb-index.py` and `kb-search-semantic.py` against a fake ChromaDB.
- `kb update-skills` refreshes the KeyBrain skills already installed in your agents (Claude Code, Codex, OpenCode, Copilot, Cursor, Gemini, Antigravity, Hermes, OpenClaw), backing up the previous files in `logs/skills-backup/`. It never installs into an agent that doesn't have the skill. `kb update` runs it after updating (`KB_UPDATE_SKILLS=false` skips it). `kb` and the inbox job run it once per new version with `--if-needed`, so an update made by an older `kb update` also refreshes them.
- README: PowerShell 7 or later is recommended on Windows.
- Tests that run 0.4.1's own updater and the current one against a vault and check that every file in `raw/`, `wiki/`, `decisions/`, `inbox/`, `conversations/`, `memory/`, `output/` and `MEMORY.md` comes out byte-identical.

### Fixed
- `kb update` is safer (#10): it warns about files waiting in `inbox/` and uncommitted changes in framework files, backs up the current framework files and `VERSION` to `logs/update-backup/`, checks the download before replacing anything (a failed download no longer changes `VERSION`), never downgrades a newer local version, keeps the Windows `bin/kb.ps1` wrapper, and adds `kb update --rollback` and `kb update --yes`. These checks apply from the update after this release, because each update runs the `kb update` already installed.
- Wrong vault is no longer used silently (#12): without `KB_VAULT`, `kb` and `process-inbox.sh` look in `~/.config/keybrain/vault`, `$HOME/Knowledge` and their own vault, and stop with a clear message when none is a vault; `kb` passes the chosen vault to the scripts it starts; `kb status` shows the vault; `kb doctor` gives a quick check even when the vault is wrong; the installer saves the vault path.
- `process-inbox.sh` explains a missing OpenCode or Claude Code binary (how to install it, set its path or pick the other agent) and leaves the inbox untouched; the exit code stays 127.
- Claude Code processor receives its prompt through stdin, because `--allowedTools` swallowed a prompt passed after it (#11).
- `KB_PROCESS_AGENT=claude` failed on every run because Claude Code has no `--cwd` option; it now starts inside the vault.
- OpenCode's auto-approve flag is detected from `opencode run --help` (`--dangerously-skip-permissions` or `--auto`), keeping the old flag when the help can't be read. `KB_OPENCODE_PERMISSION_FLAG` overrides it.
- Two cron runs could process the inbox at the same time; `process-inbox.sh` now holds a lock and skips while another run is active.
- Deleted, moved or excluded notes no longer stay in the search index, and `kb-index` now counts new files as new.
- `kb add` and `kb "text"` no longer overwrite a file already waiting in `inbox/`; they add `-1`, `-2`… to the name.
- The Hermes and search skills no longer tell the agent to read whole source files after every search.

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
