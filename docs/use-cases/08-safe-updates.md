# Use Case 8: Safe Updates and Backups

**Goal:** Update KeyBrain without risking pending inbox files or local framework changes.

## What can be risky

KeyBrain separates framework files from user content, but two local states need extra care:

- Active files in `inbox/` are user data and are not version-controlled by design
- Uncommitted git changes can be overwritten when framework files are replaced during an update
- Agent-run `git checkout`, `git checkout -- .`, or `git reset --hard` can erase durable `.md` files if the vault or remote is misconfigured

`kb update` now checks both states before it downloads and replaces framework files.

Keep an external backup of the vault with OneDrive, Google Drive, iCloud, Time Machine, git, or another backup system you trust.

## Safe update flow

```bash
kb status
kb update
```

If KeyBrain reports pending inbox files or uncommitted git changes, choose one of the safe options:

- `[1] Create safety backup and continue`
- `[2] Abort update (recommended)`
- `[3] Commit git changes, then re-run safety checks`
- `[4] Continue anyway (risky)`

The risky path requires typing `I UNDERSTAND DATA LOSS RISK`.

## What the backup includes

The built-in safety backup copies:

- `inbox/`, including active pending files
- Current framework files that `kb update` may replace
- Git status plus staged and unstaged diffs when the vault is a git repository

The backup is written next to the vault as:

```bash
Knowledge.backup.YYYYMMDD-HHMMSS
```

## Inbox processing recovery

Before `kb process` delegates work to an agent, it copies active inbox files to:

```bash
inbox/.archive/YYYYMMDD-HHMMSS/
```

Agents and status checks ignore `inbox/.archive/`, so archived originals do not get processed again. Keep this folder if you want a local recovery trail for processed inbox submissions.

## Agent rule

Agents should never run destructive git commands in a KeyBrain vault, including `git checkout`, `git checkout -- .`, and `git reset --hard`. Use `kb update`, `kb status`, and explicit backups instead. See [Agent Safety](../../AGENT_SAFETY.md).
