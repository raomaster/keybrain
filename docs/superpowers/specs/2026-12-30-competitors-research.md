# KeyBrain — competitor research (raw notes)

Date: 2026-12-30. Read-only research. Numbers come from each project's GitHub page as served to the fetch tool; that tool served cached copies, so each source lists its retrieval date. Star counts are "as of" that date, not today. "Not verified" means the page didn't show it.

KeyBrain baseline, for comparison: README hero "Persistent memory and research base for AI coding agents. Local-first, open source, yours."; 2 stars; v0.6.0 published 2026-12-30; install is a prompt you paste into your agent (clone + `install.sh`), and cron is set up separately; no GIF, no badges, no comparison table. Source: GitHub API for raomaster/keybrain (README and releases, read 2026-12-30).

## Summary table

| # | Project | Category | Local / cloud | Storage | MCP | Install | Stars (date read) | License / pricing |
|---|---|---|---|---|---|---|---|---|
| 1 | basic-memory | Agent memory (MCP-first) | Local OSS + paid cloud | Plain Markdown + SQLite index | Yes, ~13 tools | `uv tool install` + `claude mcp add` (2 steps) | 4.5k (2026-11-10) | AGPL-3.0; cloud $15–19/mo |
| 2 | qmd (tobi) | Local search engine for Markdown | Local only | SQLite (FTS5 + vectors), GGUF models | Yes, 5 tools, stdio + HTTP | `npm i -g @tobilu/qmd` (1 step) | 30.6k (2026-10-22) | MIT, free |
| 3 | claude-mem | Memory for coding agents | Local DB; observer needs a key, a plan or a paid trial | SQLite + FTS5 + Chroma (not plain notes) | Yes (search, timeline, get_observations…) | `npx claude-mem install` (1 step) | 122.1k (2026-12-07) | Apache-2.0 |
| 4 | claude-obsidian | LLM-wiki for Obsidian (Claude Code plugin) | Local | Plain Markdown vault | Not mentioned | 2 plugin commands + `/wiki` | 16.2k (2026-11-07) | MIT, free |
| 5 | obsidian-second-brain | LLM-wiki / agent memory in Obsidian | Local (Ollama optional) | Plain Markdown vault | Yes (vault MCP server) | Plugin (2 cmds) + env var + init, or curl one-liner | 5.2k (2026-11-06) | MIT, free |
| 6 | Smart Connections | PKM AI plugin (related notes) | Local embeddings by default | Markdown + `.smart-env/` index | Not mentioned | Obsidian Community Plugins | 5.5k (2026-10-28) | Source-available "Smart Plugins License"; Pro for supporters |
| 7 | Obsidian Copilot | PKM AI plugin (chat/agents in Obsidian) | BYOK cloud or local | Markdown vault | Not mentioned | Obsidian Community Plugins | 7.9k (2026-10-29) | AGPL-3.0; Copilot Plus paid |
| 8 | Khoj | AI second brain app | Self-host or cloud | Indexes MD, PDF, Notion, org | Not mentioned | Docker / pip | 37.9k (2026-10-31) | AGPL-3.0; free cloud + enterprise |
| 9 | mem0 / OpenMemory | Agent memory layer (SDK + platform) | OSS + managed cloud | Vector DB (Qdrant on hosted) | OpenMemory MCP (tools not listed on page) | `pip install mem0ai` | 68.1k (2026-10-30) | Apache-2.0; paid platform |
| 10 | Supermemory | Memory/context engine | Cloud + local server | `~/.supermemory` (DB) | Yes, hosted MCP: memory, recall, context | npm/pip SDK or curl install | 31.6k (2026-11-10) | MIT; paid cloud |
| 11 | Cognee | Graph + vector agent memory | Local (keyless mode) + cloud | Graph + vector DBs (Kuzu, LanceDB, PGVector) | Yes (server; tools not listed) | `uv pip install cognee` | 34.1k (2026-12-17) | Apache-2.0 |
| 12 | Graphiti / Zep | Temporal knowledge graph | You run Neo4j/FalkorDB; Zep is cloud | Graph DB | Yes (reference server, no auth) | pip + Docker DB | 32.5k (2026-11-04) | Apache-2.0; Zep paid |
| 13 | Letta (MemGPT) | Stateful agent framework / Letta Code | Local server + Letta Cloud | Not plain files | Not mentioned on page | `npm i -g @letta-ai/letta-code` | 25.4k (2026-11-07) | Apache-2.0 |
| 14 | memtomem | Markdown-first memory for coding agents | Local (ONNX) | Plain `.md` + rebuildable DB | Yes (mem_add, mem_index, mem_do…) | `uv tool install` + `mm init` | 18 (2026-10-18) | Apache-2.0 |
| 15 | 2ndbrain (apresai) | Obsidian AI companion + MCP | Local (Ollama) or Bedrock/OpenRouter | Markdown + SQLite sidecar | Yes, 22 tools (kb_search, kb_ask…) | brew (macOS only) | 3 (2026-10-19) | MIT |
| 16 | mcp-obsidian / obsidian-mcp-server | Obsidian MCP bridges | Local, needs Obsidian running | The vault itself | Yes (7 / 15 tools) | `uvx` / `npx` + REST API plugin + API key | 4.5k / 735 | MIT / Apache-2.0 |
| 17 | Reor | Local AI notes app | Local (Ollama) | Markdown | No | Desktop download | 8.5k | AGPL-3.0, **archived 2026-03-07** |
| 18 | Logseq | Outliner PKM | Local, DB version in beta | Markdown/Org (DB beta) | No | Desktop app | 46.0k (2026-12-20) | AGPL-3.0 |
| 19 | WUPHF | Multi-agent office + shared LLM wiki | Local | Markdown in a Git repo + JSONL facts | Yes (promotion via MCP tools) | not verified | not verified | not verified |

## 1. basic-memory (basicmachines-co)
- Hero: "Your AI never forgets again." Landing: "Every AI agent starts from zero. Yours doesn't have to."
- Category: MCP-first agent memory over a knowledge graph built from Markdown.
- Storage: plain Markdown plus a local SQLite index; Postgres for deployments.
- MCP tools: `bm_write`, `bm_read`, `bm_edit`, `bm_move`, `bm_delete`, `bm_search`, `bm_list`, `bm_find`, `bm_context`, `bm_project`, `bm_schema`, `bm_man`; cloud-only `search`/`fetch`.
- Install: `uv tool install basic-memory`, then `claude mcp add basic-memory -- uvx basic-memory mcp`, or `bm install claude-code`. Also `npx skills add …` and a **Hermes plugin** (`hermes plugins install …`) and an OpenClaw plugin. They cover the Hermes niche KeyBrain targets.
- README: MP4 demo, 9 badges (PyPI, tests, MCP Toplist, DeepWiki…), Cloud-vs-Local comparison table, supported-clients table.
- Community: 4.5k stars; Discord; landing says 4K+ stars and 25K+ downloads/month, plus testimonials.
- Pricing: local free; cloud $15/mo intro ($19 regular, $12.50/mo yearly, 7-day trial).
- Weak spots for KeyBrain: AGPL; the business pushes the paid cloud; no inbox/ingest pipeline (the agent writes notes on its own, with no capture → classify flow); no ADR/decisions structure; README doesn't describe prompt-injection handling for imported content.
- Sources: https://github.com/basicmachines-co/basic-memory (read 2026-11-10), https://basicmemory.com (read 2026-12-30)

## 2. qmd (tobi/qmd)
- Hero: "QMD - Query Markup Documents" / "An on-device search engine for everything you need to remember."
- Category: local hybrid search engine (BM25 FTS5 + vectors + RRF + LLM reranking + query expansion).
- Models: embeddinggemma-300M, qwen3-reranker-0.6b, a 1.7B query-expansion model (GGUF via node-llama-cpp, about 2 GB total).
- MCP: stdio + HTTP; tools `query`, `get`, `multi_get`, `status`, `metadata`.
- Install: `npm install -g @tobilu/qmd` (one step); Claude Code plugin marketplace.
- README: no GIF and no badges, yet 30.6k stars. Distribution came from the author's reach and from being named in Karpathy's gist.
- Weak spots: search only, with no capture, filing, wiki or decisions; heavy model downloads; Node/Bun required. It **complements** KeyBrain more than it competes: KeyBrain could offer it as an optional search backend, or benchmark against it.
- Sources: https://github.com/tobi/qmd (read 2026-10-22); Karpathy gist names qmd: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f

## 3. claude-mem (thedotmack)
- Hero: "Your coding agent forgets everything between sessions. Claude-Mem remembers for it."
- Category: automatic session memory for coding agents (hooks record observations).
- Storage: SQLite `~/.claude-mem/claude-mem.db` with FTS5, plus Chroma for vectors. Not human-readable notes.
- MCP tools: `search`, `timeline`, `get_observations` (3-step workflow), `smart_search`, `smart_outline`, `smart_unfold`, `save_memory`.
- Install: `npx claude-mem install` (one-liner, with `--ide opencode` etc.). Supports Claude Code, Codex, Gemini, Hermes, Copilot, OpenCode, Cursor and "11 more".
- README: preview GIF; badges for Trending Repo of the Day, Awesome Claude Code and star history; sponsor logos.
- Community: 122.1k stars, v17.2.4.
- Weak spots: the observer needs a sign-in plus a 30-day trial that asks for a payment method, your own OpenRouter/Gemini key, or an Anthropic plan; memory is a DB, not files you curate; it captures session exhaust, not research or decisions. The README also promotes a third-party crypto token, a credibility risk KeyBrain can contrast with.
- Source: https://github.com/thedotmack/claude-mem (read 2026-12-07)

## 4. claude-obsidian (AgriciDaniel) — closest direct competitor
- Hero: "Your AI second brain for Obsidian, built for Claude Code."
- Category: the Karpathy LLM-wiki pattern as a Claude Code plugin. Skills `wiki`, `wiki-ingest`, `wiki-query`, `save`, `wiki-lint`, plus autoresearch, canvas, defuddle, wiki-retrieve and more (15 skills).
- Storage: plain Markdown vault with an `inbox/`; originals stored as content-addressed copies.
- Search: local deterministic BM25 (`wiki-retrieve`); reranking or remote models only with explicit consent.
- Safety: SHA-256 fingerprint before read, transactional writes with a journal, conflict stop, approval before anything leaves the machine. **The README doesn't describe defenses against prompt injection inside source documents.**
- MCP: not mentioned.
- Install: 2 commands (`claude plugin marketplace add …`, `claude plugin install …`) then `/claude-obsidian:wiki`; a setup script for Codex, OpenCode, Gemini, Cursor and Windsurf.
- README: illustrated SVG hero and section art, Graph/Canvas screenshots, YouTube channel, badges (tests, Trending Repo of the Day, star history). No GIF.
- Community: 16.2k stars, v3.0.1; Skool community.
- Weak spots: Claude-Code-centric; no semantic or vector search; no MCP; no ADR/decisions; no verified updates.
- Sources: https://github.com/AgriciDaniel/claude-obsidian (read 2026-11-07); topic listing https://github.com/topics/karpathy-llm-wiki (read 2026-10-13)

## 5. obsidian-second-brain (eugeniughelbur)
- Hero: "AI second brain for Obsidian - persistent memory for Claude Code, Codex, Cursor and Grok Bot".
- Features: `/obsidian-ingest` (URL, PDF, docx, audio, images), `/obsidian-health` lint (contradictions, orphans, stale claims, freshness), `/obsidian-connect`, scheduled agents (morning, nightly, weekly), "Crew" shared job log, `CRITICAL_FACTS.md` (~120-token identity).
- MCP: ships a vault MCP server.
- Agents: Claude Code, Codex CLI, Gemini CLI, OpenCode, Antigravity, **Hermes**, Pi, Grok Bot.
- Install: plugin (2 commands) + set `OBSIDIAN_VAULT_PATH` + restart + init; or a `curl | bash` one-liner.
- README: several GIFs ("Real footage, synthetic vault"), DEMOS.md, about 10 badges, sponsor link.
- Safety: background agent runs with `--dangerously-skip-permissions` (tools restricted, never deletes). That is a real attack surface if ingested content is hostile.
- Weak spots: install has several manual steps; search method not specified; no verified updates; unclear handling of untrusted content.
- Source: https://github.com/eugeniughelbur/obsidian-second-brain (read 2026-11-06, page truncated at 100k chars)

## 6. Smart Connections (brianpetro)
- Hero: "Save time linking, tagging, and organizing:".
- Key feature: **Connections view** showing semantically related notes for the current note (the "related notes" feature KeyBrain lacks), plus Lookup semantic search. Local embeddings by default, no API key, works on mobile.
- Install: Obsidian Community Plugins.
- README: GIFs + YouTube walkthrough. Landing https://smartconnections.app.
- License/pricing: source-available Smart Plugins License (restricts competing offerings); Pro features (inline connections, Bases, ranking) for supporters.
- Weak spots: inside Obsidian only (agents can't call it; no MCP mentioned); not OSI open source; semantic-only search can miss exact matches (admitted in README).
- Source: https://github.com/brianpetro/obsidian-smart-connections (read 2026-10-28)

## 7. Obsidian Copilot (logancyang)
- Hero: "Agents for your Obsidian vault".
- BYOK (cloud, local, OpenAI-compatible); Projects, Quick Chat/Ask, local "Miyo" search; Plus/Believer paid tiers.
- Install: Obsidian Community Plugins. Landing www.obsidiancopilot.com.
- Weak spots: chat UI inside Obsidian, not a memory layer for external coding agents; paid tiers for multi-agent; MCP not mentioned.
- Source: https://github.com/logancyang/obsidian-copilot (read 2026-10-29)

## 8. Khoj
- Hero: "Your AI second brain". GIF "See it in action". Discord; landing https://khoj.dev.
- Self-host (Docker/pip) or cloud (app.khoj.dev); Obsidian, Emacs, WhatsApp, desktop and phone clients.
- Weak spots: heavy server stack; chat-app oriented, not coding-agent memory; MCP not mentioned; AGPL.
- Source: https://github.com/khoj-ai/khoj (read 2026-10-31)

## 9. mem0 / OpenMemory
- Hero: "The Memory Layer for AI Agents." Badges: YC S24, Discord, PyPI and npm downloads, Trendshift. Benchmark table (LoCoMo 92.5, LongMemEval 94.4 on the managed platform).
- Defaults to OpenAI gpt-5-mini + text-embedding-3-small, which implies an API key.
- OpenMemory landing: "Make agents code your way with OpenMemory", for Cursor, VS Code, Claude and Windsurf; links to the hosted app and compliance badges (SOC 2, HIPAA). The landing page doesn't say whether it runs locally.
- Weak spots: memories are extracted facts in a vector DB, not files you read; defaults need cloud keys; the business pushes the hosted platform.
- Sources: https://github.com/mem0ai/mem0 (read 2026-10-30), https://mem0.ai/openmemory-mcp, https://mem0.ai/blog/introducing-openmemory-mcp

## 10. Supermemory
- Hero: "State-of-the-art memory and context engine for AI."
- MCP (hosted `https://mcp.supermemory.ai/mcp`): `memory`, `recall`, `context`. A local server exists (`npx supermemory local`, localhost:6767), but URL ingestion still uses a hosted reader, and an API key is required even locally.
- Weak spots: cloud-first; no plain-file notes; key required.
- Source: https://github.com/supermemoryai/supermemory (read 2026-11-10)

## 11. Cognee
- Hero: "Cognee is a free open-source AI memory platform that gives AI agents persistent long-term memory across sessions."
- Demo GIF of Claude Code with the Cognee plugin, plus YouTube. Claude Code and Codex plugins; MCP server (Docker profile); keyless local mode with GLiNER and a local embedder; v1.6.12 (2026-12-04).
- Weak spots: graph and vector DBs, not human-curated Markdown; full experience recommends an LLM key; heavier stack.
- Source: https://github.com/topoteretes/cognee (read 2026-12-17)

## 12. Graphiti / Zep
- Hero: "A Framework for Building Temporal Knowledge Graphs". Two GIFs. MCP reference server ("not a production deployment", no auth).
- Needs Neo4j/FalkorDB/Neptune and an OpenAI key by default. Zep is the managed product.
- Weak spots: infrastructure-heavy; for developers building agents, not for personal knowledge.
- Source: https://github.com/getzep/graphiti (read 2026-11-04)

## 13. Letta (ex-MemGPT)
- Hero: "Build stateful agents with memory that can learn and improve over time."
- Now ships Letta Code (`npm install -g @letta-ai/letta-code`), its own agent harness with memory, and Letta Cloud.
- Weak spots: memory tied to the Letta agent and harness, not shared across your existing agents; no plain files.
- Source: https://github.com/letta-ai/letta (read 2026-11-07)

## 14. memtomem
- Hero: "Markdown-first long-term memory for AI coding agents — your files stay yours, and core usage is hook-free by default."
- Very close to KeyBrain technically: `.md` as source of truth, rebuildable DB, hybrid BM25 + dense + RRF, local ONNX embeddings, plugins for Claude Code/Codex/OpenCode/Kimi, web UI dashboard GIF.
- Install: `uv tool install 'memtomem[all]'` + `mm init`, or a zero-install `claude mcp add … uvx …`.
- Community: 18 stars. Proof that tech parity alone doesn't bring adoption.
- Source: https://github.com/memtomem/memtomem (read 2026-10-18)

## 15. 2ndbrain (apresai)
- Hero: "AI companion for your Obsidian vault with semantic search." 22 MCP tools (`kb_search`, `kb_ask`, `kb_read`, `kb_index`…), hybrid BM25 + vector RRF, brew install, **macOS only**, 3 stars.
- Note: it uses a `kb_` prefix for tool names, so KeyBrain's MCP tool names may collide in user setups.
- Source: https://github.com/apresai/2ndbrain (read 2026-10-19)

## 16. Obsidian MCP bridges
- MarkusPfundstein/mcp-obsidian: "MCP server for Obsidian"; 4.5k stars; tools `list_files_in_vault`, `list_files_in_dir`, `get_file_contents`, `search`, `patch_content`, `append_content`, `delete_file`; needs the Local REST API plugin + API key + Obsidian running; `mcp` pinned below 2.0. Source: https://github.com/MarkusPfundstein/mcp-obsidian (read 2026-10-22)
- cyanheads/obsidian-mcp-server: 735 stars, v3.11.0, 15 tools (get/list/search/write/append/patch/replace/frontmatter/tags/move/delete/open/commands), stdio + Streamable HTTP, `npx -y obsidian-mcp-server`. Source: https://mcpservers.org/servers/cyanheads/obsidian-mcp-server (read 2026-12-29)
- Weak spots: raw CRUD on files with no knowledge structure, no semantic search, Obsidian must be open, delete tools exposed to the agent.

## 17. Reor
- Hero: "Private & local AI personal knowledge management app." Local Ollama, Markdown. **Archived 2026-03-07.** Its 2024 Show HN got 33 points and 8 comments.
- Lesson: standalone editor apps compete with Obsidian and lose; KeyBrain's "use the editor and agent you already have" is the stronger angle.
- Sources: https://github.com/reorproject/reor (read 2026-10-25), https://news.ycombinator.com/item?id=39372159 (via https://rilosarilosarilosa.blogspot.com/2024/02/new-top-story-on-hacker-news-show-hn_14.html)

## 18. Logseq
- Hero: "A privacy-first, open-source platform for knowledge management and collaboration". 46.0k stars; DB version in beta; no AI or MCP features described.
- Source: https://github.com/logseq/logseq (read 2026-12-20)

## 19. Karpathy "LLM Wiki" pattern and projects built on it
- Gist "LLM Wiki" (created 2026-04-04, 5,000+ stars and forks): raw sources (immutable) → LLM-maintained wiki → schema file (CLAUDE.md/AGENTS.md); operations **ingest, query, lint**; `index.md` + append-only `log.md`; names Obsidian and qmd. Quote: "Obsidian is the IDE; the LLM is the programmer; the wiki is the codebase." Source: https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f (read 2026-12-27)
- Topic `karpathy-llm-wiki`: 51 repos; top ones are Understand-Anything (86.1k, code knowledge graph), claude-obsidian (15.5k), obsidian-second-brain (4.7k), BYO-LLM-WIKI (280), vouch (72, agents propose and humans approve). Source: https://github.com/topics/karpathy-llm-wiki (read 2026-10-13)
- balukosuri/llm-wiki-karpathy: 220 stars, clone + open in Cursor + drop files into `raw/` + "ingest". Template only, no tooling. Source: https://github.com/balukosuri/llm-wiki-karpathy
- WUPHF (nex-crm/wuphf): shared Markdown+Git wiki that agents promote facts into ("Nothing is promoted automatically"), BM25-first, lint design. Show HN "A Karpathy-style LLM wiki your agents maintain (Markdown and Git)": 235 points, 110 comments. Sources: https://lilting.ch/en/articles/wuphf-markdown-git-llm-wiki, https://brianlovin.com/hn/47899844
- KeyBrain fit: KeyBrain already implements raw/ + wiki/ + index + inbox ingest, and adds decisions/ADRs, semantic search and multi-agent skills. The missing piece of the pattern is **lint** (link linter, orphans, stale claims), which claude-obsidian and obsidian-second-brain both ship.

## Cross-cutting gaps and opportunities for KeyBrain (derived from the sources above)
1. **Prompt-injection safety for ingested content is a near-empty niche.** None of the READMEs read here describes defenses against instructions hidden inside ingested sources. claude-obsidian covers integrity (hashes, transactions), not injection. obsidian-second-brain runs a background agent with `--dangerously-skip-permissions`. HN commenters raise prompt injection and provenance directly: LocalGPT thread, https://hacker-news-nextjs.vercel.app/item/46930391; memory thread suggesting memories be stored as "notes from <whoever>", https://news.ycombinator.com/item?id=50411467.
2. **Verified updates (SHA256 + attestations) and "update never touches notes"**: no competitor README read here claims this.
3. **One vault for every agent**: claude-mem, memtomem and obsidian-second-brain support many agents, but claude-obsidian is Claude-first, Letta needs its own harness, and Smart Connections and Copilot live inside Obsidian.
4. **No key, no cloud, honestly**: claude-mem (observer), mem0, Supermemory and Graphiti need keys or cloud by default. HN punished LocalGPT's "local-first" label because it still needed an API key (https://hacker-news-nextjs.vercel.app/item/46930391).
5. **Gaps to close**: MCP server (basic-memory, qmd, claude-mem, memtomem, 2ndbrain all have one); related notes (Smart Connections' core feature); lint (claude-obsidian, obsidian-second-brain, Karpathy gist); demo GIF and a one-line install (claude-mem, qmd, memtomem are one command; KeyBrain's install is a multi-step prompt + cron).
6. **Decisions/ADRs as first-class memory** are unique among the projects reviewed.
7. **Hermes**: basic-memory, claude-mem and obsidian-second-brain already list Hermes, so it isn't a moat on its own.

## Launch and README patterns that work (with sources)
1. **Show HN rules**: it must be something people can try now; no sign-up or email gates; no landing-page-only or blog-post submissions; minor releases don't qualify; title starts "Show HN:"; the author stays in the thread; no asking friends to upvote. https://news.ycombinator.com/showhn.html
2. **Structure of a well-received local-first Show HN** (LocalGPT, 311 points, 146 comments): short origin story → one concrete headline claim → bullet features → **one install command** → personal daily use ("the memory compounds") → links + an ask for feedback. Most common criticism: calling it "local-first" while it needs an API key, plus prompt-injection and exfiltration concerns. https://hacker-news-nextjs.vercel.app/item/46930391
3. **The LLM-wiki framing draws attention but also skepticism**: WUPHF's Show HN reached 235 points and 110 comments; commenters attacked "LLM-maintained docs degrade", noise, privacy, and "it's just an Obsidian vault with a plugin". Address these head-on (human review gates, plain files, local). https://lilting.ch/en/articles/wuphf-markdown-git-llm-wiki, https://brianlovin.com/hn/47899844. HN also criticizes posts that read as LLM-written (https://news.ycombinator.com/item?id=50411467). Write the post by hand.
4. **README anatomy**: logo → badges → one-line pitch + subtitle → GIF of it working → key features and what's different → quickstart with as few commands as possible; push long material into docs/; SECURITY.md, a complete GitHub About section (description, website, topics), Releases, good-first-issue labels, issue templates. https://www.daytona.com/blog/how-to-write-4000-stars-github-readme-for-your-project. Observed in leaders: claude-mem (GIF + one-liner + trending badges), basic-memory (demo video + Cloud-vs-Local comparison table), obsidian-second-brain ("Real footage, synthetic vault" GIFs), claude-obsidian (illustrated SVG sections). Sources in sections 1, 3, 4, 5.
5. **Distribution beats README polish**: qmd has 30.6k stars with no GIF or badges; it rode Karpathy's gist mention. memtomem has near-parity features and 18 stars. Get listed where the audience already looks: the Karpathy gist comments, the `karpathy-llm-wiki` GitHub topic, Awesome Claude Code (claude-mem shows that badge), MCP directories (basic-memory shows an MCP Toplist badge). Sources: https://github.com/tobi/qmd, https://github.com/memtomem/memtomem, https://github.com/topics/karpathy-llm-wiki, https://github.com/thedotmack/claude-mem, https://github.com/basicmachines-co/basic-memory
6. **Community rules**: r/LocalLLaMA keeps self-promotion under ~10% of your content (1/10th rule), requires disclosing affiliation, content must relate to local AI, and posting needs 5+ subreddit karma (https://r.datuan.dev/r/LocalLLaMA/wiki/index, a mirror of the subreddit wiki, not verified against reddit.com). The Obsidian community code of conduct expects people to "engage meaningfully before promoting their work", requires content relevant to Obsidian, and puts sharing your own work in Discord `#content-update` (https://obsidian.md/help/community-code-of-conduct); the forum has a Share & showcase → Plugins category (https://forum.obsidian.md/c/share-showcase/plugins/22). I could not read r/ObsidianMD's own rules page.

## Not verified / limits
- The GitHub API was not enabled for repos other than raomaster/keybrain in this session, so stars and releases come from cached page copies (dates noted). Most pages didn't show a latest release date.
- Not checked: Smart Connections MCP add-ons, OpenMemory's current local/self-host status (the landing page doesn't say), Letta's memory-block details, WUPHF's stars and license.
