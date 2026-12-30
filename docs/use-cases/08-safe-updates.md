# Use Case 8: Safe Updates and Backups

**Goal:** Update KeyBrain and process the inbox without risking your notes.

## What an update can and can't change

`kb update` replaces only framework files: `bin/`, `setup/`, `templates/`, `CLAUDE.md`, `README.md`, `INSTALL-PROMPT.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `requirements.txt` and `VERSION`. It never writes to `raw/`, `wiki/`, `decisions/`, `inbox/`, `conversations/`, `memory/` or `MEMORY.md`. Tests run the current updater, and the one from 0.4.1, against a vault and check that every note comes out byte-identical.

What still needs care:

- Edits you made to framework files, such as your own `CLAUDE.md`, are replaced. `kb update` warns about uncommitted ones and keeps a copy in `update-backup/` of this computer's KeyBrain state folder (`kb doctor` shows where it is).
- Agent-run `git checkout`, `git checkout -- .`, or `git reset --hard` can erase durable `.md` files if the vault or remote is misconfigured. Never update that way.

Keep an external backup of the vault with OneDrive, Google Drive, iCloud, Time Machine, git, or another backup system you trust.

## Safe update flow

```bash
kb status
kb update
```

If something looks wrong afterwards:

```bash
kb update --rollback
```

If the last update was made by KeyBrain older than 0.5.0, there is no backup to restore (those versions didn't keep one). Install the release you had before instead; the current framework files are backed up first and your notes are not touched:

```bash
kb update --to 0.4.1
```

For the most conservative path, commit or copy the vault first:

```bash
cd "${KB_VAULT:-$HOME/Knowledge}"
git add -A
git commit -m "kb: backup before update"
kb update
```

or, without git:

```bash
cp -R "${KB_VAULT:-$HOME/Knowledge}" "$HOME/Knowledge.backup.$(date +%Y%m%d-%H%M%S)"
```

## Inbox processing recovery

Before `kb process` hands the inbox to an agent, it copies the active inbox files to:

```bash
~/.local/share/keybrain/vaults/<id>/inbox-archive/YYYYMMDD-HHMMSS/
```

(`%LOCALAPPDATA%\KeyBrain\vaults\<id>\inbox-archive\` on Windows.) The copies stay on the computer that made them, outside the vault, so they are not synced or shown in Obsidian. KeyBrain 0.5.x kept them in `inbox/.archive/`; from 0.6.0 on, KeyBrain moves them there by itself.

If the agent deletes or rewrites a file by mistake, the original is there. `kb status`, `kb update`, the agent and the search index ignore `inbox/.archive/` too, so the copies are not processed or searched again. They are not deleted automatically: remove old folders when you no longer need them. `KB_PROCESS_ARCHIVE=false` turns the copy off.

## Agent rule

Agents should never run destructive git commands in a KeyBrain vault, including `git checkout`, `git checkout -- .`, and `git reset --hard`. Use `kb update`, `kb status`, and explicit backups instead. See [Agent Safety](../../AGENT_SAFETY.md).
