# Errors that name the fix, and Python parts kept up to date

Date: 2026-12-30. Part of "simplify KeyBrain for anyone" (step 1).

## Problem

- `kb update` copies `requirements.txt` but never installs it. When a release
  adds or pins a Python package (0.6.0 pinned `tokenizers<1`, the MCP SDK may
  come next), vaults that update keep the old packages and search can break.
  The only fix was a manual `pip install -r requirements.txt` in the right venv.
- When search tools are missing, `kb search` stopped with a Python traceback.
- `kb doctor` listed problems, but only some said what to run.

## Decisions

1. **Install `requirements.txt` once when it changes.** `bin/kb` (the new
   version's code, so it also works after an update made by an older
   `kb update`) compares the file's SHA-256 with the one recorded in this
   computer's state folder (`requirements.sha256`). When they differ it runs
   `python -m pip install -r requirements.txt` in KeyBrain's venv and records
   the new hash. Same pattern as the skills refresh (`skills-version`).
   - Never touches the system Python: no venv, no install.
   - A failure is recorded (`requirements.sha256.failed`), so cron and every
     command don't retry pip over and over; `kb doctor --fix` retries.
   - `KB_DEPS_SYNC=false` turns it off.
   - The installer records the hash after its own `pip install`, so a new
     install doesn't run pip twice.
2. **Every doctor problem ends with `Fix: <command>`**, and the summary points
   to `kb doctor --fix`. `--fix` gains one safe repair: create the venv when it
   has no Python, and install the Python parts when ChromaDB can't be imported
   or `requirements.txt` changed. It still never deletes or moves a note.
3. **Search and index without ChromaDB** print one line that ends with
   `Fix: kb doctor --fix`, also in `--json`. The old "ChromaDB not initialized"
   text stays at the start of that message for scripts that look for it.

## Sources

- pre-commit decides whether a hook environment must be reinstalled by comparing
  a saved state file (`.install_state_v1`, written atomically after a good
  install) with the hook's current dependencies:
  `pre_commit/repository.py` (`_state`, `_read_state`, `_write_state`,
  `_hook_installed`), as published in pre-commit 4.x.
- `brew doctor` and the GitHub CLI (`To get started with GitHub CLI, please
  run: gh auth login`) end each problem with the command that fixes it; the
  Rust compiler adds a `help:` line under each error.
- KeyBrain's own `kb update-skills --if-needed` (one refresh per version).

## Backward compatibility

Nothing is removed. Old commands keep working, `kb doctor` without `--fix`
still changes nothing (it only reads the recorded hash), and the error text
keeps its old start. Windows (`kb.ps1`) doesn't sync yet; it is listed for the
Windows parity work.
