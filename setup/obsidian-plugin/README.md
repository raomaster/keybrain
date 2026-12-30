# KeyBrain for Obsidian

Use KeyBrain from Obsidian, without a terminal.

- **Save to KeyBrain:** the brain icon, or the command "Save a new note or link to the inbox". Paste a link or write a note; KeyBrain files it on the next run.
- **Send the selection:** select text, right-click, "Send the selected text to the inbox".
- **Send a note:** right-click a note in the file list, "Send to KeyBrain inbox".
- **Search your knowledge:** the command "Search your knowledge" searches by meaning, like `kb search`. Pick a result to open it.
- **Ask your notes:** the command "Ask your notes". You get an answer written from your own notes, with the notes it cites; click one to open it. It runs `kb ask`, so it uses the agent and model you chose in `kb init`.
- **See how KeyBrain is doing:** click "KeyBrain: N in inbox" in the status bar, or the command "Show KeyBrain status". It shows the notes waiting in the inbox with a **Process now** button, whether search is ready, where your notes go (on this computer, or to a model's provider) and anything that needs attention, each with the command that fixes it. **Repair what is safe** runs `kb doctor --fix`, which never deletes or moves a note.
- **Process the inbox now:** the command, or **Process now** in the status window.

The plugin speaks English or Spanish, following Obsidian's language.

## Install

KeyBrain installs it for you: the installer and `kb update` copy it to
`.obsidian/plugins/keybrain/` of a vault that Obsidian has opened, and turn it on.
The first time, Obsidian asks you to allow community plugins: **Settings >
Community plugins > Turn on community plugins**.

- `kb obsidian` shows whether it is installed and on.
- `kb obsidian install` installs or refreshes it.
- `kb obsidian remove` turns it off and removes it. KeyBrain won't add it again.

If you turn it off in Obsidian, `kb update` keeps its files current but leaves it off.

## What it touches

- **Files:** it writes new notes only in `inbox/`, the folder `kb process` files and moves a note into the inbox when you send it there.
- **Programs:** search and processing run this vault's `bin/kb` (`bin/kb.ps1` on Windows). Processing starts the agent you chose in `kb init` (OpenCode or Claude Code), which reads and writes your vault and may use the network to reach its model. Search reads KeyBrain's index outside the vault (`~/.local/share/keybrain` or `KB_CHROMADB`).
- **Network:** the plugin itself makes no network requests and has no telemetry.
- **Mobile:** saving to the inbox works on Obsidian mobile. Search, ask, the status checks and processing need the desktop app, because they run programs.

## For developers

Plain JavaScript, no build step and no dependencies: `main.js` is the code that runs.
Tests: `node --test setup/obsidian-plugin/test/*.test.js`.
