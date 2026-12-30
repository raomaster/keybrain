# Use Case 7: Update KeyBrain

**Goal:** Get the latest framework improvements without losing your content.

## Steps

1. In your terminal:
   ```bash
   kb update
   ```
2. The update checks GitHub for the latest release, falling back to the latest tag
3. If an update is available, it shows what will change and warns you about:
   - Files waiting in `inbox/` (the update doesn't touch them, but you may want to run `kb process` first)
   - Uncommitted changes in framework files, which the update replaces
4. Confirm to update (`kb update --yes` skips the question)
5. Before replacing anything, it checks that the download is a valid KeyBrain release. If not, nothing changes
6. It copies the current framework files and `VERSION` to `update-backup/<timestamp>/` in this computer's KeyBrain state folder (`~/.local/share/keybrain/vaults/<id>/`, or `%LOCALAPPDATA%\KeyBrain\vaults\<id>\` on Windows), outside the vault
7. The update only touches framework files:
   - `bin/`, `setup/`, `templates/`
   - `CLAUDE.md`, `README.md`, `INSTALL-PROMPT.md`
   - `CONTRIBUTING.md`, `CHANGELOG.md`, `requirements.txt`
   - `VERSION`
8. Your content is never touched:
   - `raw/`, `wiki/`, `decisions/`, `inbox/`, `conversations/`, `memory/`, `MEMORY.md`
9. To undo it: `kb update --rollback` restores the framework files from the last backup

## Data safety

Keep an external backup of the whole vault with OneDrive, Google Drive, iCloud, Time Machine, git, or another backup system you trust. KeyBrain stores important `.md` files in `decisions/`, `raw/`, `wiki/`, `conversations/`, and `inbox/`.

Do not let an agent update KeyBrain with `git checkout`, `git checkout -- .`, or `git reset --hard`. Those commands can erase local `.md` files if the vault or remote is misconfigured. Use `kb update` instead. See [Safe updates](08-safe-updates.md) and [Agent Safety](../../AGENT_SAFETY.md).

## What gets updated

| Updated | Not touched |
|---------|-------------|
| CLI scripts | Your articles |
| Install scripts | Your decisions |
| Templates | Your wiki |
| CLAUDE.md | Your inbox |
| Skills | Your conversations |

## Tips
- The agent notifies you when an update is available
- You can always check your version: `cat $KB_VAULT/VERSION`
- If something breaks after updating, check the CHANGELOG or run `kb update --rollback`
- If you edited `CLAUDE.md` in your vault, the update replaces it; your version stays in `update-backup/` of the state folder (`kb doctor` shows where it is)
