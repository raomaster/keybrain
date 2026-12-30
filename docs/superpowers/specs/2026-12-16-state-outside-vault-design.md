# Per-computer state outside the vault (PR A, KeyBrain 0.6.0)

Agreed on December 15-16, 2026 and built for 0.6.0. This is the record of what
was decided, why, and where the idea comes from.

## Problem

Up to 0.5.x, KeyBrain kept its own working files inside the vault:
`logs/update-backup/`, `logs/skills-backup/`, `logs/init-backup/`,
`logs/inbox-processed/`, `logs/skills-version`, `logs/process.log`, the cron
logs, the inbox lock and `inbox/.archive/`.

The vault is usually synced between computers (Google Drive, iCloud, git). So:

- One computer's backups and logs travelled to every other computer and filled
  the synced folder.
- The inbox lock was shared through the sync, which is not a reliable lock.
- `inbox/.archive/` showed up in Obsidian and in searches as if it were notes.
- On the Mac mini, with the vault on `/Volumes/Externo`, macOS blocks cron and
  launchd from writing there, so the inbox job had not run since May 23.

## Decision

1. **State folder per computer, per vault**, outside the vault:
   - `${XDG_DATA_HOME:-~/.local/share}/keybrain/vaults/<id>/`
   - `%LOCALAPPDATA%\KeyBrain\vaults\<id>\` on Windows (Git Bash uses
     `cygpath`, Python uses `LOCALAPPDATA`)
   - `KB_STATE_HOME` replaces the folder that holds `vaults/` (tests use it).
2. **The vault id lives in the vault**, in `.keybrain/id` (16 hex characters,
   created atomically the first time it is needed). Every computer that opens
   the same vault finds its own state folder by that id. `.keybrain/` is a
   folder so a future shared `.keybrain/config` fits there. If the id can't be
   written, a stable id from the vault path is used.
3. **What moves**: update, skills and init backups, processed inbox folders,
   `inbox/.archive/` (now `inbox-archive/`), `skills-version`, `process.log`,
   the cron logs and the lock. The search index (`.chromadb`) and the venv stay
   where they are: their default locations don't change.
4. **Migration runs by itself** (`bin/kb-migrate`), with no step beyond
   `kb update`. It is called at the start of `kb`, of the inbox job, of
   `kb-update-skills` and of `kb.ps1`. Because the 0.5.1 updater runs the new
   `kb-update-skills` right after copying the files, the first update from
   0.5.1 already moves everything. Each entry is copied, compared with
   `diff -rq`, and only then removed. A name that already exists gets `-1`,
   `-2`... so nothing is overwritten. While an inbox run holds the lock (old
   place or new), it waits for the next call. Notes are never read or written.
5. **Crontab and settings only from a terminal** (`kb-migrate --interactive`,
   which `kb` uses when stdin and stderr are a terminal). It rewrites only
   KeyBrain's own crontab lines (inbox job and `kb-dream`): logs go to the
   state folder, and the inbox job gets `KB_VENV` and `KB_CHROMADB` when the
   terminal sets them. It keeps a copy of the crontab in `crontab-backup/` and
   prints each line before and after. Cron logs move only once no crontab line
   writes them in the vault.
6. **`~/.config/keybrain/config`**: `KEY=value` lines for `KB_VENV` and
   `KB_CHROMADB`, read by Bash (`kb_load_config`, never `source`) and Python
   (`kb_paths.setting`). Priority: environment, then the file, then the
   default. KeyBrain only adds keys that are missing; it never changes a saved
   value. The old one-line `~/.config/keybrain/vault` stays as it was.
7. **`kb update --rollback`** picks the newest backup from both places, so
   backups made by 0.5.x still work.
8. **`kb doctor`** shows the state folder, what is still left in the vault and
   warns when another folder on this computer has the same id (a copied vault).
   It never merges or changes anything.
9. **One function for the ChromaDB path** (`kb_paths.chromadb_path`). This
   fixed `kb-import-chatgpt`, which ignored `KB_CHROMADB`.

`KB_MIGRATE=false` turns the move off; `KB_MIGRATE_CRONTAB=false` leaves the
crontab alone.

## Why this and not something else

- Per-user application state belongs in the XDG data directory on Linux and
  macOS command-line tools, and in Local AppData on Windows, because Roaming
  AppData and synced folders travel between machines. KeyBrain follows those
  conventions instead of a folder of its own invention.
  - XDG Base Directory Specification: https://specifications.freedesktop.org/basedir-spec/latest/
  - Windows known folders (LocalAppData): https://learn.microsoft.com/en-us/windows/win32/shell/knownfolderid
- An id file inside the synced folder, with state kept per machine, is the
  usual way to tie local state to a synced folder: the id travels, the state
  doesn't.
- Copy, compare, then delete, instead of `mv`, because `mv` across devices is
  a copy plus delete without a check, and a sync client may be reading the
  files at the same time.

## Differences from the first draft

The first draft (written in the Mac session) named the files `kb-paths.sh` and
`kb-migrate-state`. The code uses `bin/kb-lib.sh` (Bash helpers) and
`bin/kb-migrate`; `bin/kb_paths.py` kept its name.

## Later work (not in 0.6.0)

- PR B: a cron marker in the state folder, so `kb doctor` can tell that cron
  stopped running.
- PR C: one "processor" computer per vault and background processing in
  batches of 20 when the vault is somewhere cron can't reach.

## Tests

`tests/unit/test_update_keeps_knowledge.py` checks that the 0.4.1, 0.5.1 and
current updaters, the migration and `--rollback` leave every note
byte-identical, and that everything moved arrives byte-identical in the state
folder. `tests/unit/test_kb_migrate.py` covers the crontab, the settings file,
`kb cron`, `kb doctor`, repeated runs and name clashes.
