# KeyBrain Install Prompt

Copy-paste the following to your AI agent (Claude Code, Copilot, Cursor, Gemini CLI):

---

```
I want to install KeyBrain, an AI-powered personal knowledge base.

Please do the following:

1. Ask me where I want my notes if you don't know (default ~/Knowledge).
   Then install KeyBrain with its one-line installer. It downloads the latest
   release, checks its published SHA-256 checksum and runs the installer:
   curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash -s -- -y
   (add --vault-path PATH if I want my notes somewhere other than ~/Knowledge;
   on Windows: iex "& {$(irm https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.ps1)} -Yes")

2. The installer will:
   - Install dependencies (Git, Node.js, Python 3.12, Obsidian, markitdown)
   - Create a Python virtual environment with ChromaDB
   - Set up CLI commands (kb, kb-search-semantic, kb-index)
   - Install the universal KeyBrain agent skill with `npx skills` when available
   - Fall back to copying the skill to known global agent skill directories
   - Configure permissions

3. After installation, please also:
   - Turn on automatic processing: kb cron install
   - Verify the scheduled jobs with: kb cron status
   - If I want to pin a cheaper or more expensive processing model, generate cron with:
     kb cron print --process-model "provider/model"
   - Index the vault: kb index

4. Verify everything works:
   - kb status (should show "Inbox: 0 pending file(s)")
   - kb doctor (should show installation health checks)
   - kb cron status (should show process/dream cron status)
   - kb index (should index the initial content)

That's it! My vault should be ready.
```

---

**For Windows users:** Replace step 2 with:
```
Set-ExecutionPolicy RemoteSigned; .\tmp\keybrain-install\setup\install.ps1
```

**Custom path:** If you want the vault somewhere other than `~/Knowledge`, the installer will ask. Or set before running:
```bash
export KB_VAULT="/path/to/your/vault"
```
