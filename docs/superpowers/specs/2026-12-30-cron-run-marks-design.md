# Cron run marks (PR B)

Date: 2026-12-30. Follows the state folder design of 2026-12-16 (PR A).

## Problem

`kb cron status` said "configured" while the inbox job had not run since May on
the Mac mini: the vault sits on an external disk, and macOS keeps cron out of
it, so cron could not even open `process-inbox.sh`. Nothing in KeyBrain could
see that, because the script never started and the cron log was in the vault.

## Decision

Every KeyBrain cron line ends with a run mark:

    ... >> '<state>/cron-process.log' 2>&1; echo $? > '<state>/cron-process.last'

- The file's time is the last run and its content the exit code. The shell
  writes it after the command, so it also records the case where cron could not
  run the script (exit 126 or 127).
- `kb cron install` and the migration write `never` when they add a job, so a
  job that cron never starts shows up as well.
- `kb cron status` and `kb doctor` (`kb_cron_last` in `bin/kb-lib.sh`) report:
  a failed run with the last line of its log, a job not run since it was set up,
  or no run for longer than twice its schedule plus ten minutes. On macOS, exit
  126/127 adds the Full Disk Access hint.
- Existing lines get the mark from `kb-migrate --interactive`, the same step
  that moved their logs in 0.6.0: KeyBrain's own lines only, shown before and
  after, with a copy of the crontab. No manual step.

## Why this way

Cron monitors (healthchecks.io, Cronitor, Dead Man's Snitch) all use a "dead
man's switch": the job reports after it runs, and silence past the expected
interval is the alert. Sources: <https://healthchecks.io/docs/monitoring_cron_jobs/>,
<https://healthchecks.io/docs/configuring_grace_time/>. KeyBrain does the same
with a local file instead of an HTTP ping, so it needs no account or network,
and the check runs where the user already looks (`kb doctor`). A start mark is
not needed: a job that hangs shows up as no new mark.

## Not in this PR

Processing when cron cannot reach the vault is PR C.
