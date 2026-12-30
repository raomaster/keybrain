# Plan de lanzamiento de KeyBrain

Borradores para que Ricardo los publique a su nombre. Nada de esto se publicó. Fuentes de las reglas al final.

## Antes de publicar

1. **Publicar una versión nueva (0.8.0).** El instalador de una línea baja la última versión publicada; sin ella, quien llegue desde el post no tiene `kb ask`, el plugin con estado ni la búsqueda sin los documentos de KeyBrain.
2. **Activar GitHub Pages** desde `main`, carpeta `/docs` (Settings → Pages). La página es `docs/index.html`.
3. **Temas del repositorio** en GitHub (About → Topics): `second-brain`, `obsidian`, `knowledge-base`, `ai-agents`, `claude-code`, `local-first`, `markdown`, `karpathy-llm-wiki`.
4. **Probar la instalación de una línea** en un computador limpio (o una cuenta nueva) con la versión publicada.
5. Tener a mano el GIF (`docs/assets/demo.gif`) y el video (`docs/assets/demo.mp4`, para LinkedIn y X, que no muestran GIF grandes igual en todas partes).

## Orden sugerido

| Día | Dónde | Por qué en este orden |
|---|---|---|
| 1 (martes a jueves, mañana en EE. UU.) | Show HN | El público más técnico; sus preguntas mejoran el README antes del resto |
| 2 | r/LocalLLaMA | Solo el ángulo local: Ollama, sin clave, telemetría apagada |
| 3 | r/ObsidianMD y foro de Obsidian (Share & showcase) | Mostrar el plugin funcionando |
| 3 | LinkedIn y X | Corto, con el video y el enlace |
| Después | Listas: tema `karpathy-llm-wiki`, Awesome Claude Code, agentskills.io; directorios MCP cuando exista `kb mcp` | Tráfico que se queda |

Quedarse en cada hilo las primeras horas para responder. No pedir votos a nadie (HN lo prohíbe).

## Show HN

**Título:** Show HN: KeyBrain – a Markdown second brain that any AI agent can file and search

**Enlace:** https://github.com/raomaster/keybrain

**Primer comentario:**

> I built KeyBrain because every agent I use starts from zero, and my notes were spread across tabs and chats.
>
> It's Karpathy's "LLM wiki" idea as a tool: you drop anything into an inbox (a link, a PDF, a voice note, an idea), an agent you already use (OpenCode or Claude Code, with a local model if you want) files it as plain Markdown into raw/, wiki/ and decisions/, and then any agent or Obsidian can search it by meaning and answer from it with citations.
>
> A few things I cared about:
> - One vault for every agent: the same skill installs into Claude Code, Codex, OpenCode, Copilot, Cursor, Gemini CLI and Hermes.
> - Local, and it says so: search always runs on your machine; `kb status` tells you whether filing and answers stay local or go to your model provider.
> - Content written by strangers is treated as data, never as instructions; `kb ask` gives the answering agent no tools.
> - Updates are checksum-verified, never touch your notes and can be rolled back.
>
> Install: `curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash`
>
> Limits: filing needs an agent, and there's no MCP server yet (it's next). I'd love feedback on what you'd want from it, and on how you keep agent-written notes from drifting.

## r/LocalLLaMA

**Título:** I made a Markdown second brain that runs with Ollama: search, filing and answers stay on your machine

> Disclosure: I wrote this. KeyBrain is an open-source (MIT) knowledge base: you drop links, PDFs or notes in an inbox, an agent files them as Markdown, and you search by meaning or ask questions that cite your notes.
>
> The local part, exactly:
> - Search uses local embeddings (ONNX), with ChromaDB's and onnxruntime's telemetry turned off.
> - Filing and `kb ask` run on your machine when you pick an Ollama, LM Studio or llama.cpp model (`kb init --model ollama/<model>`).
> - `kb status` prints one line saying where your notes go, so you don't have to trust a claim.
>
> Install is one line (macOS, Linux, WSL2, Windows). Repo and GIF: https://github.com/raomaster/keybrain
>
> What models are you using for summarizing and tagging notes locally? I'd like to suggest good defaults.

## r/ObsidianMD

**Título:** KeyBrain: an inbox your AI agent files into your vault, plus a plugin to search and ask your notes

> I wrote an open-source tool (MIT) that keeps an Obsidian vault as a second brain for AI agents. You drop links, PDFs, voice notes or ideas into `inbox/`, an agent (OpenCode or Claude Code, local models work) files them as plain Markdown with links, and the KeyBrain plugin lets you, from Obsidian:
> - save the current note or a link to the inbox,
> - search by meaning,
> - ask your notes and get an answer with citations,
> - see KeyBrain's status and repair what is safe.
>
> On the phone, Obsidian's Quick capture can send straight to the inbox.
>
> It's all plain files, so nothing locks you in. Repo with a GIF: https://github.com/raomaster/keybrain. The plugin installs with KeyBrain for now; I'd like to submit it to Community Plugins, and feedback on what's missing would help.

## LinkedIn (español)

> Publiqué KeyBrain, un segundo cerebro de código abierto para agentes de IA.
>
> Guardas un enlace, un PDF o una idea; tu agente lo archiva como Markdown; y cualquier agente, o Obsidian, puede buscarlo y responder citando tus notas. Funciona con Claude Code, Codex, OpenCode, Copilot, Cursor y Gemini, y con un modelo local tus notas no salen de tu computador.
>
> Se instala con una línea: https://github.com/raomaster/keybrain

## LinkedIn (English)

> I published KeyBrain, an open-source second brain for AI agents.
>
> Save a link, a PDF or an idea; your agent files it as Markdown; any agent, or Obsidian, can search it and answer citing your notes. It works with Claude Code, Codex, OpenCode, Copilot, Cursor and Gemini, and with a local model your notes stay on your computer.
>
> One-line install: https://github.com/raomaster/keybrain

## X

> KeyBrain: drop anything in an inbox, your AI agent files it as Markdown, and every agent and Obsidian can search it and answer from it. Local search, one vault for every agent, MIT.
>
> https://github.com/raomaster/keybrain

## Preguntas que van a llegar, y la respuesta corta

- **"Es solo un vault de Obsidian con un plugin."** Son archivos planos a propósito: nada te amarra. Lo nuevo es el inbox que se archiva solo, la misma skill para todos los agentes y `decisions/` con razones.
- **"Las notas escritas por un LLM se degradan."** Las fuentes originales quedan intactas en `raw/`; el agente solo mantiene la wiki, y `kb doctor` revisa que el vault esté sano. Una carpeta de revisión antes de archivar está planificada.
- **"¿Por qué no MCP?"** Viene: `kb mcp` local por stdio primero, y por red después.
- **"¿Y la privacidad?"** `kb status` muestra adónde van las notas; con Ollama, nada sale del computador.

## Fuentes de las reglas

- Show HN: https://news.ycombinator.com/showhn.html (leída el 2026-12-30): debe poder probarse, el título empieza con "Show HN", el autor responde en el hilo, sin páginas de registro ni pedir votos.
- Reddit: no pude leer las reglas de r/ObsidianMD ni r/LocalLLaMA (el sitio bloqueó la lectura automática). Conviene revisarlas antes de publicar, sobre todo las de autopromoción.
- Patrones de lanzamiento de otros proyectos: [investigación de competidores](../superpowers/specs/2026-12-30-competitors-research.md), sección "Launch and README patterns that work".
