# Simpler first use: one-line install, `kb search`, short help

Date: 2026-12-30 · Status: implemented in branch `simplificar-primer-uso`

## Problem

A new user had to learn too much before the first search:

| Step before | Count |
|---|---|
| Install: clone the repo, run `setup/install.sh`, then copy-paste a cron line to an agent | 3 steps, git needed |
| Search and index: `kb-search-semantic`, `kb-index` (separate commands, not under `kb`) | 2 extra names |
| `kb` alone printed 15 lines; `kb -h` saved a note called "-h" | |
| Windows `kb.ps1` already had `kb search` and `kb index`; bash `kb` did not | inconsistent |

## Decisions

### 1. One-line installer that verifies before running (`setup/get.sh`, `setup/get.ps1`)

- **What:** `curl -fsSL .../setup/get.sh | bash` and `irm .../setup/get.ps1 | iex`. They download the latest release package and `SHA256SUMS` (published since 0.6.0 by `release-assets.yml`), compare the SHA-256, extract to a temp folder and run that release's own installer. Releases without checksums are refused.
- **Why:** one step and no git, like the leaders (claude-mem and qmd install with one command). Running a release, not `main`, means a new user gets the same tested, checksummed files that `kb update` installs. The checksum logic is the same as `bin/kb-update` (only `https://github.com/raomaster/keybrain/releases/download/` URLs are accepted unless a mirror is set).
- **Piped stdin:** under `curl | bash`, stdin is the script, so `read` would eat it. Like rustup's `rustup-init.sh` (it reruns the installer with `< /dev/tty` when stdin isn't a terminal and asks for `-y` when there is none), `get.sh` sends the installer's questions to `/dev/tty`, and says to use `-y` when there is no terminal (agents, CI).
- **Partial downloads:** all code is inside `main()` and the last line calls it, the usual pattern of rustup and nvm, so a cut download runs nothing.
- **Windows:** the documented forms of uv (`powershell -ExecutionPolicy ByPass -c "irm .../install.ps1 | iex"`) and Scoop (`iex "& {$(irm get.scoop.sh)} -RunAsAdmin"` to pass options). Errors use `throw`, not `exit`, because `exit` inside `iex` closes the user's window. `tar.exe` (Windows 10 1803+) extracts the same `.tar.gz`.
- **Not done:** a hosted short URL (`keybrain.sh/install`) waits for the project page; the raw GitHub URL works today. Turning on automatic processing during install is left to the processing work (processor computer and background processing); the installer now ends with `kb cron install`.

### 2. `kb search` and `kb index`

- **What:** subcommands that run `kb-search-semantic` and `kb-index` with every option passed through. Both old commands keep working.
- **Why:** git, docker and npm keep everything under one command; Windows already had these two.
- **Compatibility:** `kb search foo bar` used to save a note "search foo bar". It now searches. A quoted note (`kb "search ..."`) is saved as before.

### 3. Short help, full help, Spanish

- **What:** `kb` alone shows 7 commands and "All commands: kb help". `kb help`, `-h`, `--help` (alone) show every command in three groups. Spanish when `LANG`/`LC_ALL`/`LC_MESSAGES` start with `es`, or `KB_LANG=es`.
- **Why:** progressive disclosure, as in `gh` and `git` (short list, `help` for the rest). `kb help` followed by more words is still a note.

## Sources

- rustup-init.sh, tty handling: https://raw.githubusercontent.com/rust-lang/rustup/master/rustup-init.sh
- uv installation: https://docs.astral.sh/uv/getting-started/installation/
- Scoop installer: https://github.com/ScoopInstaller/Install
- KeyBrain `bin/kb-update` checksum check and `.github/workflows/release-assets.yml`
- Competitor install patterns (claude-mem, qmd): in the competitor analysis that goes with the launch docs

## Tests

- `tests/unit/test_get_installer.py`: verified install, options passed through, wrong checksum and missing checksums refused, piped without terminal asks for `-y`, answers read from the terminal, `--version`, only GitHub download URLs trusted.
- `tests/unit/test_kb_simple_commands.py`: `kb search` and `kb index` delegate with options, help in English and Spanish, notes still saved.
- `tests/windows/smoke.ps1`: `get.ps1` against a fake release served on 127.0.0.1 (good and tampered checksum), PowerShell 7 and 5.1.
