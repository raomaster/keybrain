# One processor computer, and background processing where cron can't run

Date: 2026-12-30. Third of the three changes agreed on 2026-12-15/16 (PR A: state outside the vault; PR B: cron run marks; PR C: this one).

## Problem

1. A vault that syncs between computers (Google Drive, OneDrive, iCloud, git) was processed by every computer whose cron ran `process-inbox.sh`. Two computers could classify the same inbox note at once, and the lock can't help: it lives on each computer (since PR A), and a lock on a synced drive is not reliable anyway, because sync is not atomic and can lag by minutes.
2. On macOS, cron can't open files on external disks, iCloud, cloud drives (`~/Library/CloudStorage`) or Documents, Desktop and Downloads (TCC privacy protection). On Ricardo's Mac mini, with the vault on `/Volumes/Externo`, the inbox had not been processed since May. PR B made this visible (exit 126 in the run mark); it did not fix it.

## Decision

### One processor per vault

`<vault>/.keybrain/processor` names the one computer that processes the inbox (`id`, `name`, `since`). The computer id is random, created once in the state root (`computer-id`), so it survives renaming the computer and does not depend on the hostname. The first computer that finds files to process takes the role; the others skip with a log line. `kb processor here` moves it, `kb process --here` processes once anyway (`KB_PROCESS_FORCE=true`).

Why not a lock file on the synced drive: sync clients give no atomic create, so two computers can both "win". Why not a lease with heartbeats: it would write to the vault on every run and churn the sync, and a heartbeat that arrives late through sync looks like a dead processor. Takeover is explicit so nothing changes behind the user's back; `kb doctor` shows who the processor is.

Backward compatible: a vault used on one computer gets the role on its first run with files and behaves as before.

### Background processing from `kb`

Where cron can't reach the vault, `kb` itself starts the inbox run with `nohup` when used from a terminal. Conditions, all required:

- a cron line for this vault's inbox is installed (the user wanted automatic processing);
- this computer is the processor (or none is set yet);
- the vault's real path is in a folder macOS protects from cron, or the run mark shows exit 126/127 or a job that never ran;
- inbox has files, and the last background start was 15 or more minutes ago;
- `KB_BACKGROUND_PROCESS` is not `false`.

Each background run takes 20 files (`KB_PROCESS_BATCH`), oldest first, so a long backlog (311 files on the Mac mini) doesn't become one huge agent run. The prompt lists the batch's files and the agent is told to leave the rest. The run uses the normal lock, logs, inbox copies and run marks.

Alternatives considered:

- Full Disk Access for `/usr/sbin/cron`: works, and is the usual answer on forums, but it opens every file on the Mac to every cron job. KeyBrain documents it and doesn't ask for it.
- A launchd agent: launchd jobs are subject to the same TCC protection for those folders, which is what the Mac mini session found.
- Moving the vault: not KeyBrain's call to make.

## Sources

- Apple, "Control access to files and folders on Mac" (Privacy & Security, Full Disk Access): https://support.apple.com/guide/mac-help/control-access-to-files-and-folders-on-mac-mchld5a35146/mac
- Findings of the Mac mini session, 2026-12-15 (inbox not processed since 2026-05-23, cron and launchd blocked on `/Volumes/Externo`).
