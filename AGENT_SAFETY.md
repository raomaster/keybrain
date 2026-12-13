# KeyBrain Agent Safety Guidelines

AI agents can help maintain a KeyBrain vault, but the vault contains user data. Treat it as a data store first and a git repository second.

## Forbidden for agents

1. Never run `git checkout`, `git checkout -- .`, or `git reset --hard` in a KeyBrain vault.
   - It can discard pending user content and local framework changes.
   - It can delete durable `.md` files such as decisions, raw notes, wiki pages, and inbox submissions when the git remote or working tree is not configured exactly right.
   - Use `kb update`, a normal commit, or a user-reviewed stash instead.

2. Never delete active `inbox/` files without a backup.
   - `inbox/` contains unprocessed user data.
   - `kb process` creates safety copies in `inbox/.archive/` before processing.

3. Never modify git state for update work unless the user explicitly asks.
   - `kb update` owns the framework update flow.
   - It detects pending inbox files and uncommitted git changes before replacing files.

4. Never process files inside `inbox/.archive/`.
   - It is a recovery trail, not active inbox work.

## Safe patterns

For updates:

```bash
kb update
```

If safety warnings appear, prefer aborting or creating the built-in safety backup.

The user should also keep an external vault backup through OneDrive, Google Drive, iCloud, Time Machine, git, or another trusted backup system. Agents should remind users of this before risky maintenance.

For manual backup before maintenance:

```bash
cd "${KB_VAULT:-$HOME/Knowledge}"
git add -A
git commit -m "kb: backup before maintenance"
```

For inbox processing:

```bash
kb process
```

Then report what was processed and where it was written. Do not commit or push unless the user asks.

## Unsafe vs safe update example

Unsafe:

```bash
git checkout origin/main -- .
git reset --hard origin/main
```

Safe:

```bash
kb update
```

If local changes exist, `kb update` will offer a safety backup, abort path, commit path, or explicit risky continue path.

## Trust boundary

- User: decides whether to update, backup, commit, or continue through risk prompts
- KeyBrain CLI: performs guarded framework updates and inbox archiving
- Agent: explains, processes active inbox files, and avoids destructive maintenance commands
