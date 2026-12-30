<p align="center">
  <img src="docs/assets/keybrain-logo.svg" alt="KeyBrain" width="96">
</p>

<h1 align="center">KeyBrain</h1>

<p align="center"><b>El segundo cerebro que trabaja con el agente de IA que ya usas.</b><br>
Deja cualquier cosa en el inbox. Tu agente la archiva como Markdown. Todos tus agentes, y Obsidian, pueden buscar en ella y responder desde ella, en tu computador.</p>

<p align="center">
  <a href="https://github.com/raomaster/keybrain/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/raomaster/keybrain/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/raomaster/keybrain/releases/latest"><img alt="Última versión" src="https://img.shields.io/github/v/release/raomaster/keybrain"></a>
  <a href="LICENSE"><img alt="Licencia MIT" src="https://img.shields.io/badge/license-MIT-blue"></a>
  <img alt="macOS, Linux, Windows" src="https://img.shields.io/badge/macOS%20%7C%20Linux%20%7C%20Windows-supported-informational">
</p>

<p align="center">
  <a href="#instalar">Instalar</a> · <a href="#qué-puedes-hacer">Qué puedes hacer</a> · <a href="#cómo-se-compara">Cómo se compara</a> · <a href="docs/guide.md">Guía (inglés)</a> · <a href="README.md">English</a>
</p>

<p align="center"><img src="docs/assets/demo.gif" alt="Guardar un enlace, buscar por significado y ver adónde van las notas, en una terminal" width="760"></p>

## Por qué

Los agentes de IA empiezan de cero en cada sesión. Olvidan el artículo que leíste la semana pasada, la decisión que tomaste el mes pasado y por qué la tomaste. Tus notas quedan repartidas entre pestañas, chats y aplicaciones.

KeyBrain sigue la idea de "LLM wiki" que [describió](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) Andrej Karpathy: entran fuentes sin procesar, un agente mantiene una wiki con ellas, y tú y tus agentes la leen. KeyBrain la convierte en una herramienta que instalas en una línea y en la que dejas de pensar.

- **Un vault para todos tus agentes.** Claude Code, OpenCode, Codex, Copilot, Cursor, Gemini CLI y Hermes reciben la misma skill `keybrain`, y Obsidian tiene un plugin. Cambias de agente y tu memoria sigue ahí.
- **Markdown que es tuyo.** Las notas viven en una carpeta de tu disco, ordenadas en `raw/`, `wiki/` y `decisions/`. Sin una base de datos que no puedas leer y sin cuenta.
- **Local, y te lo dice.** La búsqueda y su índice siempre corren en tu computador, con la telemetría de sus librerías apagada. Archivar y responder también corren ahí si eliges un modelo de Ollama, LM Studio o llama.cpp; si no, van al proveedor que elegiste, y `kb status` lo dice en una línea.
- **Seguro con contenido escrito por desconocidos.** Lo que llega al inbox se trata como información, nunca como instrucciones. `kb ask` no le da herramientas al agente que responde. `kb review on` deja lo que archiva el agente esperando tu aprobación. Las actualizaciones se verifican con checksums publicados, nunca tocan tus notas y se pueden revertir.
- **Listo para un equipo.** `kb use` elige un vault por proyecto, `kb policy` fija qué modelos pueden leer el vault (solo locales, por ejemplo) en cada equipo que lo sincroniza, y `kb read-only on` deja que un equipo busque sin agregar nada.
- **Decisiones, no solo datos.** `decisions/` guarda qué decidiste, por qué y qué descartaste, para que los agentes dejen de proponerte lo que ya rechazaste.

## Instalar

macOS, Linux, WSL2:

```bash
curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash
```

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1 | iex"
```

Descarga la última versión, verifica su checksum SHA-256 y te pregunta dos cosas: dónde guardar tus notas (por defecto `~/Knowledge`) y qué agente archiva el inbox (OpenCode o Claude Code). Para saltarte las preguntas y usar los valores por defecto, termina el comando con `bash -s -- -y`. ¿Ya lo tienes instalado? Solo necesitas `kb update`.

Después, si usas [Obsidian](https://obsidian.md), abre la carpeta: el plugin de KeyBrain ya está ahí.

## Qué puedes hacer

```bash
kb "https://example.com/articulo"     # guarda un enlace, una idea o una decisión en el inbox
kb add informe.pdf                    # PDF, Word, Excel, presentaciones, audio, YouTube…
kb process                            # archiva el inbox ahora; kb cron install lo hace cada 15 minutos
kb search "por qué dejamos cron"      # busca notas por significado, con otras palabras
kb ask "¿qué decidimos sobre cron?"   # una respuesta desde tus notas, citándolas [1] [2]
kb status                             # inbox, último cambio y adónde van tus notas
kb doctor --fix                       # encuentra problemas; cada uno trae el comando que lo arregla
```

Sin terminal:

- **En Obsidian:** guarda una nota o un enlace, busca, pregúntale a tus notas, mira el estado de KeyBrain y repara lo que es seguro reparar. [Guía del plugin](setup/obsidian-plugin/README.md).
- **Desde el teléfono:** la captura rápida de Obsidian (texto o voz), o un mensaje a Hermes por Telegram, WhatsApp o Signal. [Capturar desde el teléfono](docs/use-cases/09-capture-from-your-phone.md).
- **Desde tu agente:** pídele "busca en mi KB…" o "guarda esto en KeyBrain". `kb connect` agrega KeyBrain como servidor MCP a los agentes que encuentre ([detalles](docs/guide.md#agents-over-mcp)); los agentes sin MCP usan la skill, que corre `kb` con `--json` y límite de tokens.

`kb help` y el plugin de Obsidian hablan español o inglés, según tu sistema.

## Cómo se compara

KeyBrain no es la única forma de darle memoria a un agente. Esto es lo que ofrece cada proyecto según su propio README (leídos entre octubre y diciembre de 2026; detalles y fuentes en las [notas de investigación](docs/superpowers/specs/2026-12-30-competitors-research.md)).

| | Tus notas | Inbox que se archiva solo | Funciona con | Necesita clave o plan pagado | Servidor MCP |
|---|---|---|---|---|---|
| **KeyBrain** | Markdown | Sí | 10 agentes + Obsidian | No, con un modelo local | Sí, stdio (`kb connect`) |
| [basic-memory](https://github.com/basicmachines-co/basic-memory) | Markdown | No, el agente escribe las notas | Cualquier cliente MCP | No | Sí |
| [qmd](https://github.com/tobi/qmd) | Tu Markdown, indexado | No, solo busca | Cualquier cliente MCP | No | Sí |
| [claude-obsidian](https://github.com/AgriciDaniel/claude-obsidian) | Markdown | Sí | Claude Code | Claude Code | No lo menciona |
| [claude-mem](https://github.com/thedotmack/claude-mem) | Una base de datos | Graba las sesiones | Muchos agentes de código | Su observador sí, o una prueba | Sí |
| [Smart Connections](https://github.com/brianpetro/obsidian-smart-connections) | Markdown | No | Solo Obsidian | No | No lo menciona |
| [mem0](https://github.com/mem0ai/mem0) | Una base vectorial | Extrae datos | Con su SDK | Usa OpenAI por defecto | OpenMemory |

Elige basic-memory si quieres hoy una memoria pensada primero para MCP, qmd si solo necesitas búsqueda local rápida, Smart Connections si solo quieres notas relacionadas dentro de Obsidian, y claude-mem si quieres grabar cada sesión de código. Elige KeyBrain si quieres un solo vault que comparten todos tus agentes y Obsidian, que archiva lo que le lanzas y que guarda las razones detrás de tus decisiones.

## Límites

- Archivar el inbox necesita un agente: OpenCode o Claude Code, con un modelo local o en la nube.
- `kb ask` y el archivado son tan privados como el modelo que elijas; `kb status` muestra cuál.
- El servidor MCP es solo local (stdio) y necesita Python 3.11 o más nuevo; un servidor compartido por red está planeado.
- En macOS, cron no llega a un vault en un disco externo, iCloud o Documentos; ahí KeyBrain archiva el inbox en segundo plano mientras usas `kb` en una terminal.

## Más información

- [Guía](docs/guide.md) (en inglés): todos los comandos, configuración, agentes, sincronización y arquitectura.
- [Casos de uso](docs/use-cases/): paso a paso, desde instalar hasta actualizar con seguridad.
- [Seguridad](SECURITY.md) y [Seguridad de agentes](AGENT_SAFETY.md): el modelo de amenazas y las reglas que siguen los agentes.
- [Changelog](CHANGELOG.md) · [Contribuir](CONTRIBUTING.md) · [Licencia MIT](LICENSE)
