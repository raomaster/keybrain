# Use Case 1: Install KeyBrain from Scratch

**Goal:** Get KeyBrain running on a new computer, and see it file a first note.

## Steps

1. Run the installer.

   macOS, Linux, WSL2:
   ```bash
   curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash
   ```
   Windows (PowerShell):
   ```powershell
   powershell -ExecutionPolicy Bypass -c "irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1 | iex"
   ```
   It downloads the latest release, checks its SHA-256 checksum and asks where to keep your notes (default `~/Knowledge`) and which agent files the inbox (OpenCode or Claude Code).

2. Open a new terminal and choose the model, with an example note if you want to see the result:
   ```bash
   kb init
   ```
   An Ollama, LM Studio or llama.cpp model keeps your notes on this computer; `kb status` says where they go.

3. Save something and file it:
   ```bash
   kb "https://example.com/an-article"
   kb process
   ```

4. File the inbox by itself every 15 minutes:
   ```bash
   kb cron install
   ```
   On a Mac with the vault on an external disk, iCloud or in Documents, cron can't reach it; KeyBrain then files the inbox in the background while you use `kb` in a terminal.

5. Check that everything works. Each problem comes with the command that fixes it:
   ```bash
   kb doctor
   kb doctor --fix    # repairs what is safe to repair
   ```

## Other ways

- **With your agent:** paste [INSTALL-PROMPT.md](../../INSTALL-PROMPT.md) into Claude Code, Copilot or Cursor and it runs the same installer for you.
- **No questions:** end the command with `bash -s -- -y` (or `-Yes` on Windows) to take the defaults.

## Tips
- To keep the vault in a synced folder, give that path when asked (for example `~/Google Drive/Knowledge`). See [Cloud sync](../guide.md#cloud-sync) in the guide.
- Open the vault in [Obsidian](https://obsidian.md) to get the KeyBrain plugin: save, search, ask and status without a terminal.
