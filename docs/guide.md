# KeyBrain guide

The full reference: install options, every command, configuration and how KeyBrain works inside. For a quick look, see the [README](../README.md).

## Install

One line. It downloads the latest release, checks it against the release's published SHA-256 checksum (the same check `kb update` makes) and runs the installer from it.

macOS, Linux, WSL2:

```bash
curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1 | iex"
```

It asks two things, where to keep your notes (default `~/Knowledge`) and which agent turns the inbox into notes, and installs the rest. Add `-y` to take the defaults without questions (`... | bash -s -- -y`; on Windows `iex "& {$(irm .../get.ps1)} -Yes"`). Any installer option works the same way, for example `bash -s -- --vault-path "$HOME/Notes"`.

Then `kb cron install` processes the inbox by itself every 15 minutes. Already installed? `kb update` is all you need.

Or copy-paste this prompt to any AI agent (Claude Code, Copilot, Cursor, Gemini CLI):

```
I want to install KeyBrain — persistent memory and research base for my AI coding agents.

1. Run: curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash -s -- -y
   (add --vault-path PATH if I want my notes somewhere other than ~/Knowledge)
2. Turn on automatic processing: kb cron install
3. Check it: kb doctor
```

During installation, KeyBrain detects OpenCode and Claude Code and asks which agent should power `kb process`. OpenCode is the recommended default for corporate environments where Claude is not approved.

To change those choices later, run `kb init`. It asks which vault to use, which agent processes the inbox and with which model, shows every change before saving it, and can add an example note and process it so you see the result. The agent and model go to the KeyBrain lines of your shell profile, with a copy kept in `init-backup/` of this computer's state folder (see [Where KeyBrain keeps its own files](#where-keybrain-keeps-its-own-files)). It never touches your notes. For scripts: `kb init --agent claude --model provider/model --yes`.

**Requirements:** macOS, Linux, or Windows 10/11. Python 3.12+ installed automatically.

On Windows we recommend PowerShell 7 or later (`pwsh`) to run the `kb` command. Windows PowerShell 5.1, which comes with Windows, still works.

### Setting up Obsidian

After the installer runs, open your vault in Obsidian:

1. Install [Obsidian](https://obsidian.md) if not already installed
   - macOS: the installer does this automatically via Homebrew
   - Windows/Linux: download from obsidian.md
2. Open Obsidian
3. Click **Open folder as vault**
4. Navigate to your vault path (default: `~/Knowledge`)
5. Click **Open**

Your knowledge base will appear with all folders and notes organized automatically.

> **Corporate Windows users (Git Bash):** Run `bash setup/install.sh` directly from Git Bash — no PowerShell required. Python 3.12+ must be installed first from [python.org](https://python.org).

### KeyBrain for Obsidian

The installer and `kb update` add the KeyBrain plugin to a vault that Obsidian has opened. From Obsidian you can save a note or link to the inbox, search by meaning, ask your notes, see KeyBrain's status and repair what is safe, without a terminal. Details: [the plugin's README](../setup/obsidian-plugin/README.md).

### From your phone

Obsidian's Quick capture, the plugin on Obsidian mobile, or Telegram, WhatsApp and Signal through Hermes: [Capture from your phone](use-cases/09-capture-from-your-phone.md).

## How it works

```
You                          AI Agent
 │                             │
 │  kb "article URL"           │
 │  kb add document.pdf        │
 │  Obsidian Web Clipper       │
 │         ↓                   │
 │    inbox/                   │
 │         ↓                   │
 │                      process-inbox.sh
 │                             │
 │                      ┌──────┴──────┐
 │                      │ Classifies   │
 │                      │ Archives     │
 │                      │ Links wikis  │
 │                      │ Updates index│
 │                      └──────┬──────┘
 │                             │
 │         ↓                   │
 │  wiki/ + raw/ + decisions/  │
 │         ↓                   │
 │  "search my KB for X"       │
 │  → keybrain agent skill     │
 │  → ChromaDB (milliseconds)  │
```

## Safety Warning

KeyBrain vaults contain user-owned `.md` files in `decisions/`, `raw/`, `wiki/`, `conversations/`, and `inbox/`. Keep an external backup of your vault with OneDrive, Google Drive, iCloud, Time Machine, git, or another system you trust.

Agents must not update KeyBrain by running destructive git commands such as `git checkout`, `git checkout -- .`, or `git reset --hard`. Those commands can erase important local `.md` files if the vault or git remote is not configured exactly right. Use `kb update` instead: it replaces only framework files and keeps a copy of them. See [Agent Safety](../AGENT_SAFETY.md). To report a security problem, and for the threat model, see [Security](../SECURITY.md).

## Commands

| Command | What it does |
|---------|-------------|
| `kb "text or URL"` | Save text or URL to inbox |
| `kb init` | Guided setup: vault, processing agent and model, optional example note. Asks before saving (`--yes` and options for scripts). `kb init some words` is still saved as a note |
| `kb add <file>` | Copy file (PDF, Word, Excel, etc.) to inbox |
| `kb process` | Force inbox processing now. On a computer that isn't this vault's processor it explains and stops; `kb process --here` processes there once anyway |
| `kb processor` | Show which computer processes this vault's inbox; `kb processor here` makes it this one |
| `kb search "<query>"` | Search your notes by meaning (`--json`, `--max-tokens N`, `-n N`, `--unique-files` for agents and scripts). `kb-search-semantic` still works |
| `kb ask "<question>"` | An answer written from your notes, citing them as [1], [2], with the list of notes it used (`--json`, `--sources-only`) |
| `kb index` | Build or refresh the search index (`--force` to rebuild). `kb-index` still works |
| `kb status` | Show pending inbox count, last commit and where your notes go (privacy) |
| `kb status --json` | Same status as JSON for agents: version, vault, pending inbox, last commit, search index, privacy |
| `kb get-note <path>` | Print one note of the vault (`--max-tokens N` to cut it, `--json` for path, title, size and content) |
| `kb doctor` | Check installation health without changing files |
| `kb doctor --fix` | Repair what is safe to repair (missing vault folders, an empty wiki index, commands that lost their executable bit), then check. Never deletes or overwrites a file |
| `kb cron status` | Verify process/dream cron jobs, the configured processing model and each job's last run |
| `kb cron print` | Generate safe cron entries for process/dream jobs |
| `kb update` | Update KeyBrain framework from GitHub. Warns about pending inbox files and uncommitted framework changes, keeps a backup in `update-backup/` of this computer's state folder, and changes nothing if the download fails. From 0.6.0 on it checks the release package against its published SHA-256 checksums and stops if they don't match |
| `kb update --rollback` | Restore the framework files and `VERSION` saved by the last update (your notes are never touched) |
| `kb update --to 0.4.1` | Install a given release, also an older one. Use it to go back when the last update was made by KeyBrain older than 0.5.0, which kept no backup. The current files are backed up first |
| `kb update-skills` | Refresh the KeyBrain skills already installed in your agents |
| `kb eval` | Measure search quality on your own questions (`eval/questions.json`) |
| `kb hermes-memory` | KeyBrain as Hermes' memory provider: `status`, `on` (explains the costs and asks first) or `off`. Off by default |
| `kb obsidian` | Show whether KeyBrain for Obsidian is installed and on; `install` and `remove` |
| `kb review` | Notes the inbox processor filed that wait for your review (`ok <note>`, `ok --all`, `on`, `off`, `status`, `--json`). Off until you run `kb review on` |
| `kb connect` | Add KeyBrain's MCP server to the agents on this computer (`--agent NAME`, `--read-only`, `--remove`, `--dry-run`, `--list`). See [Agents over MCP](#agents-over-mcp) |
| `kb use <vault>` | Use that vault in this folder and the folders below it (writes `.keybrain-vault`). `kb use` alone shows which vault is in use and why; `--clear` removes it. See [Teams](#teams) |
| `kb policy` | The vault's rules for models and review (`set KEY=value`, `unset KEY`, `check`, `--json`). None until someone sets one |
| `kb read-only` | `on` makes this computer only search and read the vault; `off`, `status` |
| `kb mcp` | KeyBrain as an MCP server over stdio, started by your agent (`--read-only`; `--check` says if it works) |
| `kb help` | Every command, in groups (`kb` alone shows the few most people need). In Spanish when your terminal is |
| `kb open` | Open vault in file manager |

### Agent skill

KeyBrain installs a universal `keybrain` skill for coding agents. Ask naturally:

| Prompt | What the agent should do |
|--------|--------------------------|
| "busca en mi kb X" / "search my KB for X" | Run semantic search and answer with vault context |
| "guarda esto en KeyBrain" | Save durable content to the inbox |
| "procesa mi KB" | Run the configured inbox processor |
| "revisa la salud de mi vault" | Check structure, indexes, and pending inbox files |

### Review before you rely on it

An agent files your inbox, and what it reads may come from strangers. If you want to look at what it filed before you count on it, turn on the review step:

```bash
kb review on            # from now on, filed notes wait for your review
kb review               # list them
kb review ok raw/articles/2026-12-30-some-article.md
kb review ok --all      # approve every one
kb review off           # stop marking new notes
```

With review on, every note the processor creates or changes in `raw/`, `decisions/`, `conversations/` or `wiki/` gets `review: pending` in its frontmatter (the wiki index is left out, since every run changes it). In Obsidian it shows as a property; deleting it approves the note, same as `kb review ok`. `kb status` says how many notes wait.

Notes stay where the processor filed them, so links, search and `kb ask` work before and after the review; agents are told to mention when an answer relies on a note that hasn't been reviewed. This follows the inbox tag of [Paperless-ngx](https://docs.paperless-ngx.com/usage/), which marks new documents until you have looked at them, rather than a separate folder that notes would have to move out of. Why: [decision record](superpowers/specs/2026-12-30-review.md).

### Teams

Three switches help when several people, projects or agents share KeyBrain. Each is off until someone turns it on.

**A vault per project.** In a project folder, `kb use ~/Vaults/acme` makes `kb` use that vault there and in every folder below it:

```bash
cd ~/work/acme
kb use ~/Vaults/acme    # writes .keybrain-vault in this folder
kb use                  # which vault is in use, and why
kb use --clear          # back to your usual vault
```

A relative path stays relative (`kb use ../acme-notes`), so a team can commit `.keybrain-vault` in a repo. On another computer the file only counts once that person runs `kb use` for the same vault, which adds it to the trusted list in `~/.config/keybrain/vaults`; until then `kb` warns and keeps the usual vault, so a repo you clone can't send your notes elsewhere.

Each vault has its own search index. If you set `KB_CHROMADB`, that folder belongs to the vault that built it first, and a project vault gets its own index in this computer's state folder, so one vault's notes never show up in another's search.

**Rules of the vault.** `kb policy` keeps rules in `.keybrain/policy`, which syncs and is committed with the vault, so every computer follows them:

```bash
kb policy set local_only=true                    # only Ollama, LM Studio or llama.cpp
kb policy set allowed_models="ollama/*,lmstudio/*"
kb policy set denied_models="openai/*"           # a denied pattern wins
kb policy set review=true                        # filed notes wait for review everywhere
kb policy                                        # show them
kb policy check                                  # may the model set up here run?
```

The inbox processor and `kb ask` check the rules before the agent starts, and stop with the reason and the command that fixes it. Patterns match `provider/model` as you set it in `KB_PROCESS_MODEL` or `KB_ASK_MODEL`, and Claude Code models as `anthropic/<model>`. The rules are an agreement that KeyBrain keeps on every computer, not a lock: anyone who can edit the vault can edit them. For a real boundary, give people read-only access to the folder or repo.

**A computer that only reads.** `kb read-only on` makes this computer search and read the vault without adding to it: saving, adding files and processing say they can't, `kb mcp` leaves out `save` and `kb connect` sets agents up read-only. `kb read-only off` undoes it.

Why: [decision record](superpowers/specs/2026-12-30-team-mode.md).

### Agents over MCP

Agents that speak [MCP](https://modelcontextprotocol.io) can use KeyBrain as a tool instead of running commands. One command sets it up:

```bash
kb connect              # Claude Code, Claude Desktop, Codex, Cursor, Gemini CLI, OpenCode, Copilot CLI, Hermes
kb connect --read-only  # they can search and read, not save
kb connect --remove     # take it out again
kb mcp --check          # start the server once and say if it works
```

`kb connect` only touches agents it finds. It uses each agent's own `mcp add` command where there is one, and otherwise edits its config file after keeping a copy in KeyBrain's state folder (`connect-backup/`). A config file it can't edit safely, such as JSON with comments, is left as it is, and it prints what to add by hand. Restart the agent afterwards.

The agent gets four tools:

| Tool | What it does |
|------|-------------|
| `search` | Find passages by meaning, with path, title and relevance. About 1,500 tokens in total by default (`max_tokens`), at most 20 results |
| `read_note` | Read one `.md` note of the vault by path, cut to about 4,000 tokens by default. Nothing outside the vault |
| `save` | Save text or a link to the inbox as a new file; KeyBrain files it later. Not there with `--read-only` |
| `status` | Version, vault, notes waiting in the inbox, search index and where your notes go |

The server talks over **stdio only**: the agent starts it as a child process and it stops with the agent. It opens no port and leaves nothing running, so there is no network service for a firewall or security tool to flag. It needs Python 3.11 or newer; `kb update` installs the MCP SDK, and with an older Python the `kb` commands and the skill keep working (`kb doctor` says what to do). The skill stays for agents without MCP, and it tells agents to use the MCP tools when they are there. Why and how this was decided: [decision record](superpowers/specs/2026-12-30-mcp.md).

**At work, with an allowlist.** `kb connect --list` prints the exact command the agents run, for example `/Users/you/Knowledge/.venv/bin/python /Users/you/Knowledge/bin/kb_mcp.py`.

- Claude Code: an administrator allows it in managed settings by that exact command, every argument in order:

  ```json
  { "allowedMcpServers": [ { "serverCommand": ["/Users/you/Knowledge/.venv/bin/python", "/Users/you/Knowledge/bin/kb_mcp.py"] } ] }
  ```

  With `--read-only`, add `"--read-only"` at the end of the list. See [Claude Code: managed MCP](https://code.claude.com/docs/en/managed-mcp.md).
- GitHub Copilot with "Registry only": the server must be in your organization's MCP registry under the name `keybrain`. See [MCP allowlist enforcement](https://docs.github.com/en/copilot/reference/enterprise-administrators/mcp-allowlist-enforcement).

## Supported formats

Via [markitdown](https://github.com/microsoft/markitdown):

| Format | Extension |
|--------|-----------|
| PDF | `.pdf` |
| Word | `.docx` |
| Excel | `.xlsx`, `.xls` |
| PowerPoint | `.pptx` |
| Images (OCR) | `.jpg`, `.png` |
| Audio (transcription) | `.mp3`, `.wav` |
| HTML | `.html` |
| CSV/JSON | `.csv`, `.json` |
| YouTube | URLs (extracts title, description, and transcript) |
| EPub | `.epub` |

## Supported agents

KeyBrain works with any AI agent via [agentskills.io](https://agentskills.io). The installer tries `npx skills@latest` first; if npm/npx is unavailable, it copies the `keybrain` skill to known global skill paths.

| Agent | Method |
|-------|--------|
| Claude Code | `~/.claude/skills/keybrain/` |
| Codex | `~/.codex/skills/keybrain/` and `~/.agents/skills/keybrain/` |
| OpenCode | `~/.config/opencode/skills/keybrain/` |
| GitHub Copilot (VS Code) | `~/.copilot/skills/keybrain/` |
| Cursor / Gemini CLI | `~/.cursor/skills/keybrain/`, `~/.gemini/skills/keybrain/` |
| Antigravity 2.0 | `~/.gemini/antigravity/skills/keybrain/` |
| Antigravity CLI | `~/.gemini/antigravity-cli/skills/keybrain/` |
| Claude.ai Projects | Copy-paste SKILL.md to Project instructions |

Hermes and OpenClaw use dedicated integration paths because their skill and memory models need agent-specific setup.

### Hermes memory provider (optional, off by default)

KeyBrain can also be Hermes' memory provider: before each message, Hermes
gets the few most relevant notes from your vault. It only reads the vault.
The installer copies its files into `~/.hermes/plugins/keybrain/` and asks
whether to turn it on; `kb update` keeps the files current and never turns it on.

```bash
kb hermes-memory          # is it on?
kb hermes-memory on       # explains what changes and asks before doing it
kb hermes-memory off      # turns it off and gives Hermes back its previous memory
```

Hermes allows one external memory provider at a time; `on` tells you if
another one is selected and asks before replacing it. Each message then
carries up to about 800 tokens of notes, which go to your model provider with
the message. `KB_HERMES_MEMORY=on|off` overrides the switch, and the budget,
number of notes, minimum relevance and timeout can be changed; see
[`setup/integrations/hermes/memory-provider/keybrain/README.md`](../setup/integrations/hermes/memory-provider/keybrain/README.md).

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `KB_VAULT` | `$HOME/Knowledge` | Vault location. A `.keybrain-vault` written by `kb use` in the current folder or above comes first. When unset, `kb` uses the path in `~/.config/keybrain/vault` (written by the installer), then `$HOME/Knowledge`, then the vault its own script lives in, and stops with a clear error if none is a KeyBrain vault |
| `KB_VENV` | `$KB_VAULT/.venv` | Python virtual environment location. Also read from `~/.config/keybrain/config` |
| `KB_CHROMADB` | `$KB_VAULT/.chromadb` | ChromaDB index location. Also read from `~/.config/keybrain/config` |
| `KB_PROCESS_AGENT` | `opencode` | Agent backend for `kb process` (`opencode` or `claude`) |
| `KB_PROCESS_MODEL` | agent default | Model used by the inbox processing cron |
| `KB_PROCESS_VARIANT` | unset | OpenCode model variant / reasoning effort |
| `KB_PROCESS_EFFORT` | unset | Claude Code effort (`low`, `medium`, `high`, `xhigh`, `max`) |
| `KB_PROCESS_MAX_BUDGET_USD` | unset | Claude Code print-mode spend cap |
| `KB_SEARCH_HYBRID` | `false` | `true` makes `kb-search-semantic` combine meaning-based and exact-word results |
| `KB_EMBED_MODEL` | `default` | `multilingual-e5-small` uses a multilingual model in its own index (see below); also read from `~/.config/keybrain/embed-model` |
| `KB_PROCESS_REVIEW` | `false` | `true` marks every note the inbox processor creates or changes with `review: pending` until you approve it. `kb review on` saves it in this computer's config. See [Review before you rely on it](#review-before-you-rely-on-it) |
| `KB_READ_ONLY` | `false` | `true` makes this computer only search and read the vault. `kb read-only on` saves it in this computer's config. See [Teams](#teams) |
| `KB_PROCESS_PROFILE` | `full` | `safe` runs the inbox agent with no shell, no web and no access outside the vault; processed inbox files are archived in `inbox-processed/` of this computer's state folder instead of deleted |
| `KB_PROCESS_ARCHIVE` | `true` | Before the agent runs, copy the inbox files to `inbox-archive/<timestamp>/` in this computer's state folder so a file the agent deletes or rewrites by mistake can be recovered. `false` turns it off. The copies are not processed or indexed; delete old ones when you no longer need them |
| `KB_OPENCODE_PERMISSION_FLAG` | detected | OpenCode auto-approve flag; detected from `opencode run --help` (`--dangerously-skip-permissions` on older releases, `--auto` on newer ones) |

```bash
# In your shell profile (.zshrc / .bashrc / PowerShell $PROFILE)
export KB_VAULT="$HOME/Google Drive/My Drive/Knowledge"  # cloud sync
export KB_VENV="$HOME/.local/share/keybrain/venv"        # optional runtime outside sync
export KB_CHROMADB="$HOME/.local/share/keybrain/chromadb" # optional index outside sync
export KB_PROCESS_AGENT="opencode"                       # or "claude"
export KB_PROCESS_MODEL="anthropic/claude-sonnet-4-5"    # optional cron model pin
export PATH="$KB_VAULT/bin:$PATH"
```

`kb-dream` is deterministic and does not call an LLM, so model settings only apply to `process-inbox.sh`.

`~/.config/keybrain/config` holds `KB_VENV` and `KB_CHROMADB` for this computer, one `KEY=value` per line, so cron, agents and new terminals use the same folders as your shell. The installer writes it, and `kb` adds there what your terminal sets and the file doesn't have yet. It never changes a value you saved, and a variable set in the environment always wins.

### Where KeyBrain keeps its own files

Backups, logs and safety copies belong to the computer that made them, so KeyBrain keeps them outside the vault, in this computer's state folder:

- `~/.local/share/keybrain/vaults/<id>/` (or `$XDG_DATA_HOME/keybrain/vaults/<id>/`)
- `%LOCALAPPDATA%\KeyBrain\vaults\<id>\` on Windows

It holds `update-backup/`, `skills-backup/`, `init-backup/`, `inbox-archive/`, `inbox-processed/`, `process.log`, the cron logs and `migration.log`. The `<id>` is saved in the vault, in `.keybrain/id`, so every computer that opens the same vault finds its own folder. `kb doctor` shows where it is.

KeyBrain 0.5.x kept these in the vault's `logs/` and `inbox/.archive/`. From 0.6.0 on, KeyBrain moves them by itself after `kb update`: each one is copied, compared and only then removed from the vault, and your notes are never touched. Run from a terminal, `kb` also points KeyBrain's own crontab lines at the new log folder, keeping a copy of the old crontab in `crontab-backup/`. `KB_MIGRATE=false` turns the move off, and `KB_MIGRATE_CRONTAB=false` leaves the crontab alone.

Only one inbox run works at a time: if cron starts a run while another is still processing, the new one logs that and exits.

### Knowing when cron fails

Each KeyBrain cron line ends with `; echo $? > '<state>/cron-<job>.last'`, so the state folder records when each job last ran and how it ended. It is written even when cron could not open the script, for example when macOS keeps cron out of an external disk, iCloud, Google Drive, Documents, Desktop or Downloads. `kb cron status` and `kb doctor` read it and warn when the last run failed (with the last line of its log), when a job never ran after it was set up, or when runs stopped. This is the "ping after the command" that [healthchecks.io](https://healthchecks.io/docs/monitoring_cron_jobs/) and similar monitors use, kept in a local file. Crontab lines from earlier versions get it the next time you run `kb` from a terminal, with a copy of the old crontab.

### One computer processes the inbox

When the vault syncs between computers (Google Drive, OneDrive, iCloud, git), only one of them processes the inbox, so the same note is never classified twice. The first computer that finds files to process takes the role and writes it in `.keybrain/processor`, which syncs with the vault. The others leave the inbox alone: their cron runs log that they skipped. `kb processor` shows which computer it is, and `kb processor here` moves the role to the computer you are on. `kb doctor` shows it too.

### When cron can't reach the vault (macOS)

macOS keeps cron out of external disks, iCloud, Google Drive and other cloud folders, and out of Documents, Desktop and Downloads. There, a cron line for the inbox can't even open the script. On such a computer `kb` processes the inbox itself in the background when you use it from a terminal (any command that adds or reads notes): at most every 15 minutes (`KB_BACKGROUND_EVERY_MIN`) and 20 files at a time (`KB_PROCESS_BATCH`), oldest first, with its log in `background.log` of the state folder. It only does this when a cron line for the inbox is installed, this computer is the vault's processor, and either the vault is in one of those folders or the cron run mark shows that cron can't run the job. `KB_BACKGROUND_PROCESS=false` turns it off. Giving `cron` Full Disk Access in System Settings › Privacy & Security also works, but it opens every file on the Mac to cron, so KeyBrain doesn't ask for it.

### Compact search for agents

`kb-search-semantic` keeps its usual output. These options are for agents that pay per token:

```bash
kb-search-semantic "query" --unique-files --max-tokens 1500   # best chunk per file, ~1500 tokens in total
kb-search-semantic "query" --json                              # machine-readable results
kb-search-semantic "query" --min-score 40                      # drop weak matches (0-100)
```

Then read only the note that matters, within a budget:

```bash
kb get-note wiki/postgres-backups.md --max-tokens 800   # the path comes from the search results
```

### Hybrid search (optional)

`kb-index` also keeps an exact-word index (`keyword.sqlite`, next to ChromaDB) built with SQLite FTS5, which ships with Python, so nothing new to install. It fills itself in on the next `kb-index` run, without re-embedding your notes. Hybrid search combines it with the meaning-based results, which helps with names, codes, error messages and numbers:

```bash
kb-search-semantic "puerto 8443" --hybrid      # or export KB_SEARCH_HYBRID=true
```

Accents are ignored in the exact-word part ("notificacion" finds "notificación"). If the exact-word index isn't there yet, the search says so and shows the usual results. Default search is unchanged.

### Multilingual model (optional)

ChromaDB's built-in model was trained on English. If your notes are in Spanish or mixed languages, you can switch to `multilingual-e5-small` (about 100 languages). It runs on the CPU with `onnxruntime`, which ChromaDB already installs, so it needs no Ollama, no GPU and nothing new to install:

```bash
echo multilingual-e5-small > ~/.config/keybrain/embed-model   # or export KB_EMBED_MODEL=multilingual-e5-small
kb-index                                                      # first run downloads the model and builds its index
```

- The first `kb-index` downloads the model once (about 490 MB, to `~/.cache/keybrain/models/`) and checks each file's checksum. It's slower than the built-in model, so the first index takes longer.
- The model gets its own index next to the old one. Your current index stays as it is, so going back is `KB_EMBED_MODEL=default` (or deleting the config file).
- Until the new index is built, searches say so and keep using the old one.
- Each chunk is indexed with its note's title and section heading in front, which helps short chunks.
- Use the config file rather than only the environment variable, so the inbox job run by cron uses the same model.
- Behind a proxy or without internet, `kb-index` prints the file addresses so you can download them yourself into the model folder.

Compare both on your own questions before you switch for good:

```bash
kb eval --model default
kb eval --model multilingual-e5-small
```

### Measuring search quality

Write 30 to 50 real questions with the file that answers each in `eval/questions.json`:

```json
[
  {"question": "¿Qué puerto abrimos para el ingress?", "expected": ["decisions/firewall.md"]}
]
```

Then `kb eval` shows, for normal and hybrid search, how often the right file comes first, how often it's in the top results, and the average tokens per answer. Run it before and after any change to search.

## Personalizing your agent

KeyBrain installs a `USER.md` template to `~/.claude/USER.md` during setup (Claude Code only). Edit it with your name, role, and preferences — the agent reads it on demand to tailor responses to you.

**Why YAML?** Structured key-value format uses ~30% fewer tokens than prose ([reference](https://dev.to/inozem/structured-prompts-how-yaml-cut-my-llm-costs-by-30-3a56)), keeping your identity file fast to load.

```yaml
---
# USER.md — [Your Name]
# Read on-demand, not every prompt.
---

identity:
  name: [Your Name]
  role: [e.g. "Senior Software Engineer", "Data Scientist"]

expertise: [python, typescript, react]

projects:
  main: [~/Code/myproject]

style:
  expects: [peer-level technical, options with tradeoffs]
  dislikes: [over-explanation, unsolicited refactors]
```

For other agents (Copilot, Cursor, Codex): create the file manually and add an instruction to read it in your agent's config (e.g., `.github/copilot-instructions.md`, `AGENTS.md`).

## Architecture

```
vault/
├── inbox/           ← Entry zone (you add files here)
│   └── .archive/    ← Copies kept by kb process before processing
├── raw/articles/    ← Processed articles
├── raw/courses/     ← Course notes
├── raw/research/    ← Papers and research
├── wiki/            ← Compiled knowledge (agent-maintained)
├── decisions/       ← Architecture Decision Records
├── conversations/   ← Chat exports
├── bin/             ← CLI tools + Python scripts
├── CLAUDE.md        ← Agent instructions (the "magic")
└── .chromadb/       ← Local vector database
```

The "magic" is `CLAUDE.md` — 250+ lines of instructions that tell your AI agent exactly how to classify, organize, and maintain your knowledge. The scripts are thin wrappers.

## Cloud sync

KeyBrain works with any cloud sync provider. If you store your vault inside a synced folder, exclude `.venv/` and `.chromadb/` — they are regenerable and can be hundreds of MB.

| Provider | How to exclude a folder |
|----------|------------------------|
| **Google Drive** | Create an empty `.gdignore` file inside the folder |
| **iCloud** | Rename the folder with a `.nosync` extension (e.g. `.venv.nosync`) |
| **OneDrive** | Rename the folder with a `.nosync` extension |
| **Dropbox** | Use Selective Sync in the Dropbox desktop app |

```bash
# Google Drive example
touch ~/Knowledge/.venv/.gdignore
touch ~/Knowledge/.chromadb/.gdignore
```
