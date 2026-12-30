# KeyBrain plugin for Obsidian

Date: 2026-12-30. Status: done (setup/obsidian-plugin, bin/kb-obsidian).

## Problem

Someone who isn't technical hits the terminal on day one: `kb "text"` to save,
`kb search` to find, `kb process` to file the inbox. Most KeyBrain users already
live in Obsidian. The plan for "usable by anyone" (Claude Doc "Usabilidad para
cualquier usuario") asked for "Guardar en KeyBrain" and a search panel inside
Obsidian.

## Decisions

1. **The plugin calls the KeyBrain CLI; it runs no server of its own.**
   Khoj's Obsidian plugin needs a Khoj server URL (self-hosted default
   `http://127.0.0.1:42110`) and an API key. Smart Connections and Obsidian
   Copilot run their AI inside the plugin. KeyBrain already has the CLI with
   `--json`, so the plugin runs `bin/kb search ... --json` and `bin/kb process`
   with `execFile` (no shell). No port, no key, nothing a corporate endpoint
   agent flags, and the same behavior as the terminal. If KeyBrain gets an MCP
   or HTTP server later, the plugin can switch without the user noticing.
2. **Saving works everywhere; search and processing are desktop only.**
   Saving uses Obsidian's vault API, so it works on mobile too, which covers
   capture from the phone with any sync. `child_process` is loaded lazily,
   only when `Platform.isDesktopApp`. So the manifest says `isDesktopOnly:
   false`. If we submit to the community directory and review asks for
   `isDesktopOnly: true`, the cost is losing mobile capture, not breaking anything.
3. **KeyBrain installs and refreshes it; the user's choice wins.**
   Obsidian loads a plugin from `.obsidian/plugins/<id>/` (main.js,
   manifest.json, styles.css) when its id is in `community-plugins.json`.
   KeyBrain copies those three files (never `data.json`, the settings) and adds
   its id once, only in vaults Obsidian has opened. A marker in the state folder
   (`obsidian-plugin`) remembers that: after you turn it off, `kb update` only
   refreshes the files; after `kb obsidian remove`, or deleting the folder, it
   never comes back. Turning on community plugins (Restricted mode) stays a
   one-time click for the user, because it's Obsidian's security switch.
   Obsidian's policy forbids a plugin updating itself; here KeyBrain's updater
   updates it, like any package manager.
4. **Plain JavaScript, no build, no dependencies.** The file that runs is the
   file in the repo, so there is nothing to compile on `kb update` and nothing
   hidden. Tests run with `node --test` on CI's runners.
5. **Following Obsidian's rules from day one** (to make a later submission
   easy): id without "obsidian", command ids without the plugin id, a short
   description that ends with a period, no network or telemetry in the plugin,
   README that says which files and programs it touches.
6. **Apps opened from the Dock don't get the terminal's PATH**, so the plugin
   adds `~/.local/bin`, `~/.opencode/bin`, `/opt/homebrew/bin` and
   `/usr/local/bin` before running `kb`. It sets `KB_VAULT` to the open vault.

## Sources

- Obsidian developer policies: https://docs.obsidian.md/Community+directory/Developer+policies
  (read 2026-12-30): disclosures, no client telemetry, no self-updates.
- Obsidian plugin submission requirements:
  https://docs.obsidian.md/community-directory/submission-requirements-for-plugins
  (read 2026-12-30): description rules, isDesktopOnly with Node APIs, command ids.
- Manual plugin install layout: https://forum.obsidian.md/t/manually-add-a-community-plugin/65053
- Khoj Obsidian client: https://docs.khoj.dev/clients/obsidian (server URL and
  API key, read 2026-12-30).
- Competitor review: /mnt/project-files/keybrain/research/2026-12-30-competitors-raw.md
  (Smart Connections, Obsidian Copilot, Khoj).
- `obsidian` npm package 1.16.0 (`obsidian.d.ts`) for the API used.

## Backward compatibility

New files only (`setup/obsidian-plugin/`, `bin/kb-obsidian`), shipped by
`kb update` because `setup` and `bin` are already copied. The automatic step runs
once per version through `kb-update-skills`, which every update already calls.
`KB_OBSIDIAN_PLUGIN=false` turns it off. Notes are never touched.

## Not done yet

- Related notes panel (Smart Connections' core feature).
- `kb ask` with citations in the plugin, after `kb ask` exists.
- Submission to the Obsidian community directory (needs its own repo with
  manifest.json at the root and GitHub releases).

## Review fixes (Codex, PR 26)

- The inbox folder is fixed to `inbox/`. A setting for it let notes land in a
  folder `kb process` never reads. An old `inboxFolder` in data.json is ignored.
- The Windows installer (install-plugin.ps1) now follows the same rules as
  `kb-obsidian --if-needed` and writes the same state file
  (`%LOCALAPPDATA%\KeyBrain\vaults\<id>\obsidian-plugin`), so turning the
  plugin off or deleting it in Obsidian holds after `kb update` on Windows too.

## Ask your notes (0.2.0)

- New command "Ask your notes": it runs `kb ask --json` and shows the answer
  with the notes it cites, each one a link that opens the note. Same agent,
  model and privacy as `kb ask` (see 2026-12-30-kb-ask.md and
  2026-12-30-private-mode.md).
- The answer is shown as plain text, not rendered as Markdown or HTML,
  because it can quote notes that came from the web.
- Desktop only, like search: it runs a program.


## Status window (0.2.0)

**What.** A click on "KeyBrain: N in inbox" opens a status window instead of starting `kb process`. It shows the notes waiting with a **Process now** button, whether the search index exists, the last saved change, where notes go (from `kb status --json` → `privacy`) and the `[WARN]`/`[FAIL]` lines of `kb doctor`, each with its `Fix:` command. **Repair what is safe** runs `kb doctor --fix`.

**Why.** The profile "no técnico" in the usability plan asks for a simple status window, and the plan says errors must name the command that fixes them. Opening a window on click, rather than running a multi-minute agent, also avoids starting a run by accident. Obsidian is already open, so the window lives there instead of in a separate app; Reor (a standalone notes app) was archived, which supports reusing the editor people already have.

**How mature plugins do it.** Obsidian Git keeps its details in a Source Control view of its own, apart from its commands, and Smart Connections shows its results in a Connections view next to the note. Both keep the editor clean and put details one step away; the status window does the same with a short line in the status bar and details one click away.

**Sources.** Obsidian Git features: https://publish.obsidian.md/git-doc/Features ; Smart Connections: https://github.com/brianpetro/obsidian-smart-connections ; Reor (archived 2026-03-07): https://github.com/reorproject/reor ; competitor notes in `docs/superpowers/specs/2026-12-30-positioning.md` once that document lands.

**Compatibility.** No new `kb` command: the window only calls `kb status --json`, `kb doctor` and `kb doctor --fix`, which exist on macOS, Linux and Windows. If `kb doctor` prints no checks (an older vault), the window shows the rest and skips the problems list.
