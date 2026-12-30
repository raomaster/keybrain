# Positioning: what KeyBrain is the best at

Date: 2026-12-30. Status: decided, open to revision after launch feedback.
Raw research with every source: [2026-12-30-competitors-research.md](2026-12-30-competitors-research.md) (19 projects, read 2026-10 to 2026-12; star counts are as of the date each page was read).

## The decision

**One line:** KeyBrain is the second brain that works with the AI agent you already use. You drop anything in an inbox; your agent files it as plain Markdown; every agent and Obsidian can search it and answer from it, on your computer.

**Category:** the "LLM wiki" pattern Andrej Karpathy described (raw sources → an agent-maintained wiki → a schema file), done as a product: install, inbox, filing, search, answers, updates and safety included.

**What KeyBrain aims to be the best at, and why we can win there:**

| Promise | Why it matters | Who else does it (from the research) |
|---|---|---|
| **One vault for every agent.** Claude Code, OpenCode, Codex, Copilot, Cursor, Gemini, Hermes and Obsidian read the same notes. | People switch agents; memory locked in one harness is lost. | claude-obsidian is Claude-first, Letta needs its own harness, Smart Connections and Copilot live inside Obsidian. claude-mem and obsidian-second-brain cover many agents but store session exhaust or rely on per-agent plugins. |
| **Local for real, and it tells you.** No API key needed with Ollama, telemetry of its search libraries off by default, and `kb status` says in one line where your notes go. | HN punished "local-first" projects that still needed a key (LocalGPT thread). | claude-mem's observer, mem0, Supermemory and Graphiti need keys or cloud by default. None of the READMEs read shows where notes go. |
| **Safe with content written by strangers.** Inbox content is treated as data, the answering agent gets no tools, updates are checksum-verified and never touch notes, with rollback. | An inbox ingests the web: prompt injection and exfiltration are the top concerns raised on HN. | No README read describes injection defenses; obsidian-second-brain runs its background agent with `--dangerously-skip-permissions`. No competitor claims verified updates. |
| **Decisions are first-class memory.** `decisions/` holds the why, not just the what. | Coding agents repeat discarded options when they don't know why something was chosen. | Unique among the 19 projects reviewed. |
| **Usable without a terminal, in English and Spanish.** Obsidian plugin (save, search, ask, status, repair), phone capture through Obsidian Quick capture, errors that name the fix. | The LLM-wiki projects assume a developer. | Smart Connections and Copilot are Obsidian-only and don't feed agents; the wiki projects are CLI/plugin-command driven. |

**What we don't try to be:** a hosted memory API (mem0, Supermemory, Zep), a knowledge-graph framework (Cognee, Graphiti), a note editor (Reor, archived; Logseq) or a session recorder (claude-mem). Obsidian stays the editor; KeyBrain stays the filing, search and memory layer.

## Gaps that still weigh against the leaders

1. **MCP server.** basic-memory, qmd, claude-mem, memtomem and 2ndbrain have one. Proposal under review: `kb mcp`, stdio first, network later with authentication; the CLI stays the core. Tool names avoid the `kb_` prefix that 2ndbrain uses.
2. **Related notes** (Smart Connections' core feature) and **lint** (orphans, broken links, stale claims; claude-obsidian, obsidian-second-brain and Karpathy's gist all have it).
3. **Demo and distribution.** qmd reached 30.6k stars with a plain README because it was named in Karpathy's gist; memtomem has similar features and 18 stars. Getting listed where people already look matters more than polish.

## How we say it

- Lead with the outcome ("drop it in, find it later, from any agent"), then the proof (one install line, a GIF, a comparison table).
- Say "local" only with the exact conditions: search is always local; filing and answers are local with Ollama, LM Studio or llama.cpp; otherwise they go to the model provider you chose, and `kb status` says so.
- Name the limits in the README: it needs an agent to file the inbox; macOS external disks block cron (KeyBrain then processes in the background when you use `kb`); the MCP server isn't there yet.
- Write launch posts by hand, in a personal voice, without professional backstory, and stay in the thread to answer.

## Launch channels (from the research)

- **Show HN:** only when people can try it in one command; title starts "Show HN:"; author answers in the thread; no asking for upvotes. Lead with the concrete claim and the install line; be ready for "it's just an Obsidian vault with a plugin" and "LLM-maintained docs degrade" (answer: plain files, inbox you review, decisions with reasons).
- **r/ObsidianMD and the Obsidian forum (Share & showcase → Plugins):** the code of conduct asks to engage before promoting; show the plugin working.
- **r/LocalLLaMA:** only the local angle (Ollama, no key, telemetry off); disclose that you wrote it; keep self-promotion rare.
- **Listings:** the `karpathy-llm-wiki` GitHub topic, Awesome Claude Code, agentskills.io, MCP directories once `kb mcp` exists.
- **LinkedIn and X:** short, what it does and the link, no career story.

## Sources

All in [2026-12-30-competitors-research.md](2026-12-30-competitors-research.md), sections 1–19 and "Launch and README patterns that work".
