# Use Case 7: Update KeyBrain

**Goal:** Get the latest framework improvements without losing your content.

## Steps

1. In your terminal:
   ```bash
   kb update
   ```
2. The update checks GitHub for the latest release, falling back to the latest tag
3. If an update is available, it runs safety checks before downloading framework files
4. If `inbox/` has pending files or git has uncommitted changes, choose one of the safe options:
   - Create a safety backup and continue
   - Abort the update
   - Commit git changes, then re-run safety checks
   - Continue anyway by typing the explicit risk phrase
5. Type `update` to confirm the framework update
6. The update only touches framework files:
   - `bin/`, `setup/`, `templates/`
   - `CLAUDE.md`, `README.md`, `INSTALL-PROMPT.md`
   - `CONTRIBUTING.md`, `CHANGELOG.md`, `requirements.txt`
7. Your content is never touched:
   - `raw/`, `wiki/`, `decisions/`, `inbox/`, `conversations/`
   - `VERSION` (updated only on confirmation)

## Data safety warning

`inbox/` contains user-supplied content and is intentionally not version-controlled beyond `.gitkeep`. `kb process` now keeps safety copies in `inbox/.archive/`, but you should still treat pending inbox files as valuable user data.

Keep an external backup of the whole vault with OneDrive, Google Drive, iCloud, Time Machine, git, or another backup system you trust. KeyBrain stores important `.md` files in `decisions/`, `raw/`, `wiki/`, `conversations/`, and `inbox/`.

Do not let an agent update KeyBrain with `git checkout`, `git checkout -- .`, or `git reset --hard`. Those commands can erase local `.md` files if the vault or remote is misconfigured. Use `kb update` instead.

Before updating, KeyBrain checks for:

- Pending active files in `inbox/` (excluding `.gitkeep` and `inbox/.archive/`)
- Uncommitted git changes in the vault

If either exists, `kb update` stops and asks you to choose an explicit action. The recommended choice is aborting or creating a safety backup before continuing.

## Safe update pattern

When you want the most conservative path:

```bash
cd "${KB_VAULT:-$HOME/Knowledge}"
git add -A
git commit -m "kb: backup before update"
kb update
```

If your inbox has pending files, choose the backup option in `kb update` before continuing.

## Backup strategies

- Git: commit tracked vault changes before updating
- KeyBrain: use the built-in safety backup option when prompted
- Cloud sync: keep the vault in a synced folder, but exclude `.venv/` and `.chromadb/`
- Manual: copy the vault before risky maintenance:
  ```bash
  cp -R "${KB_VAULT:-$HOME/Knowledge}" "$HOME/Knowledge.backup.$(date +%s)"
  ```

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
- If something breaks after updating, check the CHANGELOG
- Agents should not run `git checkout`, `git checkout -- .`, `git reset --hard`, or other destructive git commands in a KeyBrain vault. See [Agent Safety](../../AGENT_SAFETY.md).
