<p align="center">
  <img src="docs/assets/keybrain-logo.svg" alt="KeyBrain" width="96">
</p>

<h1 align="center">KeyBrain</h1>

<p align="center"><b>The second brain that works with the AI agent you already use.</b><br>
Drop anything in the inbox. Your agent files it as plain Markdown. Every agent, and Obsidian, can search it and answer from it, on your computer.</p>

<p align="center">
  <a href="https://github.com/raomaster/keybrain/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/raomaster/keybrain/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/raomaster/keybrain/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/raomaster/keybrain"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="macOS, Linux, Windows" src="https://img.shields.io/badge/macOS%20%7C%20Linux%20%7C%20Windows-supported-informational">
</p>

<p align="center">
  <a href="#install">Install</a> · <a href="#what-you-can-do">What you can do</a> · <a href="#how-it-compares">How it compares</a> · <a href="docs/guide.md">Guide</a> · <a href="README.es.md">Español</a>
</p>

<p align="center"><img src="docs/assets/demo.gif" alt="Saving a link, searching by meaning and checking where notes go, in a terminal" width="760"></p>

## Why

AI agents start from zero every session. They forget the article you read last week, the decision you made last month and why you made it. Your notes are scattered across tabs, chats and apps.

KeyBrain follows the "LLM wiki" idea Andrej Karpathy [described](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): raw sources go in, an agent keeps a wiki of them, and you and your agents read it. KeyBrain makes that a tool you install in one line and stop thinking about.

- **One vault for every agent.** Claude Code, OpenCode, Codex, Copilot, Cursor, Gemini CLI and Hermes get the same `keybrain` skill, and Obsidian gets a plugin. Switch agents; keep your memory.
- **Plain Markdown you own.** Notes live in a folder on your disk, organized into `raw/`, `wiki/` and `decisions/`. No database you can't read, no account.
- **Local, and it tells you.** Search and its index always run on your computer, with the search libraries' telemetry off. Filing and answers run on your computer too when you choose an Ollama, LM Studio or llama.cpp model; otherwise they go to the model provider you chose, and `kb status` says so in one line.
- **Safe with content written by strangers.** What lands in the inbox is treated as information, never as instructions. `kb ask` gives the answering agent no tools. `kb review on` holds what the agent files until you approve it. Updates are checked against published checksums, never touch your notes and can be rolled back.
- **Ready for a team.** `kb use` picks a vault per project, `kb policy` sets which models may read the vault (only local ones, for example) on every computer that syncs it, and `kb read-only on` lets a computer search without adding to it.
- **Decisions, not only facts.** `decisions/` keeps what you decided, why, and what you discarded, so agents stop suggesting what you already ruled out.

## Install

macOS, Linux, WSL2:

```bash
curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1 | iex"
```

It downloads the latest release, checks its SHA-256 checksum and asks two things: where to keep your notes (default `~/Knowledge`) and which agent files the inbox (OpenCode or Claude Code). To skip the questions and take the defaults, end the command with `bash -s -- -y`. Already installed? `kb update` is all you need.

Then open the folder in [Obsidian](https://obsidian.md) if you use it: the KeyBrain plugin is already there.

## What you can do

```bash
kb "https://example.com/article"      # save a link, an idea or a decision to the inbox
kb add report.pdf                     # PDF, Word, Excel, slides, audio, YouTube links…
kb process                            # file the inbox now; kb cron install does it every 15 minutes
kb search "why we moved off cron"     # find notes by meaning, in any words
kb ask "what did we decide about cron?"   # an answer from your notes, citing them [1] [2]
kb status                             # inbox, last change, and where your notes go
kb doctor --fix                       # find problems; each one comes with the command that fixes it
```

Without a terminal:

- **In Obsidian:** save a note or link, search, ask your notes, see KeyBrain's status and repair what is safe. [Plugin guide](setup/obsidian-plugin/README.md).
- **From your phone:** Obsidian's Quick capture (text or voice), or a message to Hermes on Telegram, WhatsApp or Signal. [Capture from your phone](docs/use-cases/09-capture-from-your-phone.md).
- **From your agent:** ask "search my KB for…" or "save this to KeyBrain". `kb connect` adds KeyBrain as an MCP server to the agents it finds ([details](docs/guide.md#agents-over-mcp)); agents without MCP use the skill, which runs `kb` with `--json` and token limits.

`kb help` and the Obsidian plugin speak English or Spanish, following your system.

## How it compares

KeyBrain is not the only take on agent memory. Here is where each project stands, from their own READMEs (read October to December 2026; details and sources in the [research notes](docs/superpowers/specs/2026-12-30-competitors-research.md)).

| | Your notes | Inbox that files itself | Works with | Needs a paid key or plan | MCP server |
|---|---|---|---|---|---|
| **KeyBrain** | Markdown | Yes | 10 agents + Obsidian | No, with a local model | Yes, stdio (`kb connect`) |
| [basic-memory](https://github.com/basicmachines-co/basic-memory) | Markdown | No, the agent writes notes | Any MCP client | No | Yes |
| [qmd](https://github.com/tobi/qmd) | Your Markdown, indexed | No, search only | Any MCP client | No | Yes |
| [claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) | Markdown | Yes | Claude Code | Claude Code | Not mentioned |
| [claude-mem](https://github.com/thedotmack/claude-mem) | A database | Records sessions | Many coding agents | Its observer does, or a trial | Yes |
| [Smart Connections](https://github.com/brianpetro/obsidian-smart-connections) | Markdown | No | Obsidian only | No | Not mentioned |
| [mem0](https://github.com/mem0ai/mem0) | A vector database | Extracts facts | Through its SDK | Defaults to OpenAI | OpenMemory |

Pick basic-memory if you want an MCP-first memory today, qmd if you only need fast local search, Smart Connections if you only need related notes inside Obsidian, claude-mem if you want every coding session recorded. Pick KeyBrain if you want one vault that any agent and Obsidian share, that files what you throw at it and that keeps the reasons behind your decisions.

## Limits

- Filing the inbox needs an agent: OpenCode or Claude Code, with a local or cloud model.
- `kb ask` and filing are only as private as the model you choose; `kb status` shows which.
- The MCP server is local only (stdio) and needs Python 3.11 or newer; a shared server over the network is planned.
- On macOS, cron can't reach a vault on an external disk, iCloud or Documents; there KeyBrain files the inbox in the background while you use `kb` in a terminal.

## Learn more

- [Guide](docs/guide.md): every command, configuration, agents, sync and architecture.
- [Use cases](docs/use-cases/): step by step, from installing to safe updates.
- [Security](SECURITY.md) and [Agent safety](AGENT_SAFETY.md): the threat model and the rules agents follow.
- [Changelog](CHANGELOG.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
