#!/usr/bin/env bash
# process-inbox.sh — Called by cron every 15 minutes
# 1. Checks if inbox has new files
# 2. Calls the configured agent to classify and archive them
# 3. Re-index ChromaDB
#
# Git is opt-in — the vault may live in Google Drive, OneDrive, or any other
# backup system. Set env vars to enable:
#   KB_PROCESS_AGENT=opencode  use OpenCode for inbox processing (default)
#   KB_PROCESS_AGENT=claude    use Claude Code for inbox processing
#   KB_PROCESS_MODEL=provider/model  model for the inbox processor cron
#   KB_PROCESS_VARIANT=minimal|low|high|max  OpenCode model variant (optional)
#   KB_PROCESS_EFFORT=low|medium|high|xhigh|max  Claude Code effort (optional)
#   KB_PROCESS_MAX_BUDGET_USD=0.25  Claude Code print-mode budget cap (optional)
#   KB_PROCESS_ARCHIVE=true  copy the inbox files to inbox-archive/<timestamp>/
#                         in this computer's state folder before the agent runs
#                         (default; false turns it off)
#   KB_AUTO_COMMIT=true   commit changes locally after processing
#   KB_AUTO_PUSH=true     also push to remote (requires KB_AUTO_COMMIT=true)
#   KB_PROCESS_PROFILE=full|safe  agent permissions (default: full, same as before)
#       full  the agent may use the shell and the web, and deletes processed
#             files from inbox/ itself (behavior of every earlier version)
#       safe  no shell, no web access, no files outside the vault; the agent
#             only reads and writes notes, and this script archives the
#             processed inbox files in inbox-processed/ of the state folder
#             instead of deleting them
#   KB_PROCESS_BATCH=20   process at most this many inbox files in one run and
#                         leave the rest for the next one (default: all)
#   KB_PROCESS_REVIEW=true  mark the notes this run creates or changes with
#                         "review: pending" until you approve them (kb review);
#                         also read from ~/.config/keybrain/config (kb review on)
#   KB_PROCESS_FORCE=true process here even when another computer is this
#                         vault's processor (see `kb processor`)
#   KB_OPENCODE_PERMISSION_FLAG  override the OpenCode auto-approve flag that is
#       detected from `opencode run --help` (set it empty to pass no flag)
#
# Logs, the lock and the copies of inbox files live in this computer's state
# folder, ~/.local/share/keybrain/vaults/<id>/ (see bin/kb-lib.sh), not in the
# vault. KB_VENV and KB_CHROMADB also come from ~/.config/keybrain/config, so
# cron uses the same as your terminal.

set -euo pipefail

# Vault: KB_VAULT, else ~/.config/keybrain/vault, else $HOME/Knowledge,
# else the vault this script lives in. Never fall back to a folder that
# isn't a KeyBrain vault.
resolve_vault() {
  local candidate config
  if [ -n "${KB_VAULT:-}" ]; then
    printf '%s' "$KB_VAULT"; return 0
  fi
  config="${XDG_CONFIG_HOME:-$HOME/.config}/keybrain/vault"
  if [ -f "$config" ]; then
    candidate=$(head -n 1 "$config" 2>/dev/null || true)
    if [ -n "$candidate" ] && [ -d "$candidate/inbox" ]; then
      printf '%s' "$candidate"; return 0
    fi
  fi
  if [ -d "$HOME/Knowledge/inbox" ]; then
    printf '%s' "$HOME/Knowledge"; return 0
  fi
  candidate=$(cd -P "$(dirname "$0")/.." 2>/dev/null && pwd || true)
  if [ -n "$candidate" ] && [ -d "$candidate/inbox" ]; then
    printf '%s' "$candidate"; return 0
  fi
  return 1
}

# glob_escape <path> → <path> with find -path wildcards ([ ] * ? \) escaped,
# so a vault folder such as "Knowledge [personal]" matches literally.
glob_escape() {
  printf '%s' "$1" | sed 's/[][*?\\]/\\&/g'
}

if ! VAULT=$(resolve_vault); then
  echo "process-inbox: no KeyBrain vault found. Set KB_VAULT to your vault path." >&2
  exit 1
fi
if [ ! -d "$VAULT/inbox" ]; then
  echo "process-inbox: '$VAULT' has no inbox/ folder, so it doesn't look like a KeyBrain vault." >&2
  echo "    Set KB_VAULT to your vault path." >&2
  exit 1
fi
export KB_VAULT="$VAULT"
# kb read-only on: this computer only searches and reads the vault, so a run
# that cron or the background start begins here files nothing.
kb_read_only_setting() {
  local value="${KB_READ_ONLY:-}" config
  if [ -z "$value" ]; then
    config="${XDG_CONFIG_HOME:-$HOME/.config}/keybrain/config"
    [ -f "$config" ] && value=$(grep '^KB_READ_ONLY=' "$config" 2>/dev/null | tail -n 1 | cut -d= -f2- || true)
  fi
  value=$(printf '%s' "$value" | tr -d "\"'" | tr '[:upper:]' '[:lower:]')
  case "$value" in true|1|yes|on) return 0 ;; esac
  return 1
}
if kb_read_only_setting; then
  echo "process-inbox: this computer only reads the vault (kb read-only), so nothing was processed. Fix: kb read-only off" >&2
  exit 0
fi
LIB="$(cd "$(dirname "$0")" && pwd)/kb-lib.sh"
STATE="$VAULT/logs"
if [ -f "$LIB" ]; then
  # Move what older versions kept in the vault first, so this run already
  # writes to the new places. It waits while another inbox run is working.
  [ -f "$(dirname "$LIB")/kb-migrate" ] && bash "$(dirname "$LIB")/kb-migrate" || true
  # shellcheck source=kb-lib.sh
  . "$LIB"
  kb_load_config
  STATE=$(kb_state_or_legacy "$VAULT")
fi
VENV="${KB_VENV:-$VAULT/.venv}"
LOG="$STATE/process.log"
KB_PROCESS_AGENT="${KB_PROCESS_AGENT:-opencode}"
OPENCODE_BIN="${OPENCODE_BIN:-$(command -v opencode 2>/dev/null || echo "$HOME/.opencode/bin/opencode")}"
CLAUDE_BIN="${CLAUDE_BIN:-$(command -v claude 2>/dev/null || echo "$HOME/.local/bin/claude")}"
KB_PROCESS_MODEL="${KB_PROCESS_MODEL:-}"
KB_PROCESS_VARIANT="${KB_PROCESS_VARIANT:-}"
KB_PROCESS_EFFORT="${KB_PROCESS_EFFORT:-}"
KB_PROCESS_MAX_BUDGET_USD="${KB_PROCESS_MAX_BUDGET_USD:-}"
KB_PROCESS_ARCHIVE="${KB_PROCESS_ARCHIVE:-true}"
KB_AUTO_COMMIT="${KB_AUTO_COMMIT:-false}"
KB_AUTO_PUSH="${KB_AUTO_PUSH:-false}"
KB_PROCESS_PROFILE="${KB_PROCESS_PROFILE:-full}"
LOCK_DIR="$STATE/.process-inbox.lock"
# Where KeyBrain 0.5.x kept the lock: a run of that version may still be working.
LEGACY_LOCK_DIR="$VAULT/logs/.process-inbox.lock"
PROCESS_PROMPT="Process the active files in inbox/ following exactly the instructions in CLAUDE.md. Ignore .gitkeep and inbox/.archive/. For each active file: classify it, create the destination file with correct frontmatter and full content, update wiki/_index.md, and delete only the active source file from inbox/ (leave .gitkeep and inbox/.archive/ intact). When done, report what you processed and where each file was placed."

log() {
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG" 2>/dev/null || echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"
}

SAFE_PROCESS_PROMPT="Process the files in inbox/ following the instructions in CLAUDE.md, including the section on untrusted content. Ignore .gitkeep and inbox/.archive/. For each file: classify it, create the destination file with correct frontmatter and full content, and update wiki/_index.md. You have no shell and no web access in this run: do NOT delete files from inbox/ (the processing script archives them after you finish), and if a file only contains a URL, create the note from the URL and the text you have, set status: raw, and add the tag needs-fetch. When done, report what you processed and where each file was placed."

# Ensure log dir exists
mkdir -p "$STATE"

# After an update, refresh the agents' skills once for the new version, also
# when an older `kb update` did the update and nobody has run `kb` since.
if [ -f "$VAULT/bin/kb-update-skills" ]; then
  KB_VAULT="$VAULT" bash "$VAULT/bin/kb-update-skills" --if-needed >> "$LOG" 2>&1 \
    || log "WARNING: could not refresh agent skills; run 'kb update-skills' to retry."
fi

case "$KB_PROCESS_PROFILE" in
  full|safe) ;;
  *)
    log "ERROR: unsupported KB_PROCESS_PROFILE: $KB_PROCESS_PROFILE (use full or safe)"
    exit 1
    ;;
esac

# One run at a time: cron may start a new run while a slow one is still working.
# mkdir is atomic on every platform KeyBrain supports (flock is not on macOS).
acquire_lock() {
  local pid
  if [ "$LEGACY_LOCK_DIR" != "$LOCK_DIR" ] && declare -F kb_lock_busy >/dev/null \
     && kb_lock_busy "$LEGACY_LOCK_DIR"; then
    return 1
  fi
  if mkdir "$LOCK_DIR" 2>/dev/null; then
    echo $$ > "$LOCK_DIR/pid"
    return 0
  fi
  pid=$(cat "$LOCK_DIR/pid" 2>/dev/null || true)
  if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
    return 1
  fi
  # No pid yet: another run may be between mkdir and writing its pid.
  # Only treat the lock as stale once it is older than an hour.
  if [ -z "$pid" ] && [ -z "$(find "$LOCK_DIR" -maxdepth 0 -mmin +60 2>/dev/null)" ]; then
    return 1
  fi
  rm -rf "$LOCK_DIR"
  mkdir "$LOCK_DIR" 2>/dev/null || return 1
  echo $$ > "$LOCK_DIR/pid"
}

# Pick the OpenCode flag that auto-approves permissions. Older releases use
# --dangerously-skip-permissions; current ones document --auto. When the help
# can't be read, keep the flag earlier KeyBrain versions always passed.
opencode_permission_flag() {
  local help
  if [ -n "${KB_OPENCODE_PERMISSION_FLAG+x}" ]; then
    printf '%s' "$KB_OPENCODE_PERMISSION_FLAG"
    return
  fi
  help=$("$OPENCODE_BIN" run --help 2>&1 || true)
  if printf '%s\n' "$help" | grep -q -- '--dangerously-skip-permissions'; then
    printf '%s' "--dangerously-skip-permissions"
  elif printf '%s\n' "$help" | grep -Eq -- '(^|[^[:alnum:]-])--auto([^[:alnum:]-]|$)'; then
    printf '%s' "--auto"
  else
    printf '%s' "--dangerously-skip-permissions"
  fi
}

# Check if inbox has real files (not just .gitkeep)
FILE_COUNT=$(find "$VAULT/inbox" -type f ! -name '.gitkeep' ! -path "$(glob_escape "$VAULT/inbox")/.archive/*" 2>/dev/null | wc -l | tr -d ' ')

if [ "$FILE_COUNT" -eq 0 ]; then
  exit 0
fi

# Stop with a clear message when the agent isn't installed.
case "$KB_PROCESS_AGENT" in
  opencode) AGENT_BIN="$OPENCODE_BIN"; AGENT_VAR="OPENCODE_BIN" ;;
  claude) AGENT_BIN="$CLAUDE_BIN"; AGENT_VAR="CLAUDE_BIN" ;;
  *) AGENT_BIN="" ;;
esac
if [ -n "$AGENT_BIN" ] && [ ! -x "$AGENT_BIN" ] && ! command -v "$AGENT_BIN" >/dev/null 2>&1; then
  log "ERROR: $KB_PROCESS_AGENT not found (looked for $AGENT_BIN)."
  log "  Install it, set $AGENT_VAR to its path, or choose the other agent with KB_PROCESS_AGENT=opencode or KB_PROCESS_AGENT=claude."
  log "  Fix: kb init   (it finds the agents you have and lets you pick one)"
  log "  The $FILE_COUNT file(s) stay in inbox/."
  exit 127
fi

# Only one computer processes a vault that syncs between computers. The first
# one with files to process takes the role; the others leave the inbox to it.
if declare -F kb_processor_is_me >/dev/null && [ "${KB_PROCESS_FORCE:-false}" != "true" ]; then
  if ! kb_processor_is_me "$VAULT"; then
    log "Inbox left to $(kb_processor_field "$VAULT" name 2>/dev/null || echo 'another computer'), the computer that processes this vault; skipping. Run 'kb processor here' to process it on this computer instead."
    exit 0
  fi
  if [ "$(kb_processor_claim "$VAULT" 2>/dev/null || true)" = "claimed" ]; then
    log "This computer ($(kb_computer_name)) now processes this vault's inbox."
  fi
fi

if ! acquire_lock; then
  log "Another inbox run is still active (lock: $LOCK_DIR); skipping this one."
  exit 0
fi
trap 'rm -rf "$LOCK_DIR"' EXIT

# Files present now; in the safe profile only these are archived afterwards.
INBOX_FILES=()
while IFS= read -r -d '' f; do
  INBOX_FILES+=("$f")
done < <(find "$VAULT/inbox" -type f ! -name '.gitkeep' ! -path "$(glob_escape "$VAULT/inbox")/.archive/*" -print0 2>/dev/null)

# A batch takes the oldest files first; the rest wait for the next run.
KB_PROCESS_BATCH="${KB_PROCESS_BATCH:-}"
BATCH_NOTE=""
if [[ "$KB_PROCESS_BATCH" =~ ^[1-9][0-9]*$ ]] && [ "${#INBOX_FILES[@]}" -gt "$KB_PROCESS_BATCH" ]; then
  SORTED=()
  while IFS= read -r -d '' f; do
    [ "${#SORTED[@]}" -lt "$KB_PROCESS_BATCH" ] || break
    SORTED+=("$f")
  done < <(printf '%s\0' "${INBOX_FILES[@]}" | sort -z)
  BATCH_NOTE=" (batch of ${#SORTED[@]}; $(( FILE_COUNT - ${#SORTED[@]} )) wait for the next run)"
  INBOX_FILES=("${SORTED[@]}")
fi

PYTHON_VENV="$VENV/bin/python3"
[ ! -f "$PYTHON_VENV" ] && PYTHON_VENV="$VENV/Scripts/python.exe"

# Team rules (.keybrain/policy, see bin/kb_policy.py): stop before the agent
# sees any note when the rules don't allow its model. With rules and no Python
# to read them, stop too, rather than send notes the team kept local.
if [ -f "$VAULT/.keybrain/policy" ]; then
  POLICY_PYTHON="$PYTHON_VENV"
  [ -f "$POLICY_PYTHON" ] || POLICY_PYTHON=$(command -v python3 || true)
  if [ -z "$POLICY_PYTHON" ] || [ ! -f "$VAULT/bin/kb_policy.py" ]; then
    log "ERROR: this vault has team rules (.keybrain/policy), but there is no Python or bin/kb_policy.py to check them. Nothing was processed. Fix: kb update"
    exit 1
  fi
  set +e
  POLICY_OUT=$(KB_VAULT="$VAULT" KB_PROCESS_AGENT="$KB_PROCESS_AGENT" KB_PROCESS_MODEL="$KB_PROCESS_MODEL" \
    "$POLICY_PYTHON" "$VAULT/bin/kb_policy.py" check --for process 2>&1)
  POLICY_CODE=$?
  set -e
  if [ "$POLICY_CODE" -ne 0 ]; then
    log "ERROR: nothing was processed. ${POLICY_OUT//$'\n'/ }"
    exit 1
  fi
fi

log "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
log "Processing ${#INBOX_FILES[@]} file(s) in inbox with $KB_PROCESS_AGENT$BATCH_NOTE..."
[ "$KB_PROCESS_PROFILE" = "safe" ] && log "Profile: safe (no shell, no web, inbox archived by this script)"
[ -n "$KB_PROCESS_MODEL" ] && log "Model: $KB_PROCESS_MODEL"
[ -n "$KB_PROCESS_VARIANT" ] && log "OpenCode variant: $KB_PROCESS_VARIANT"
[ -n "$KB_PROCESS_EFFORT" ] && log "Claude effort: $KB_PROCESS_EFFORT"
[ -n "$KB_PROCESS_MAX_BUDGET_USD" ] && log "Claude max budget: \$$KB_PROCESS_MAX_BUDGET_USD"

# Keep a copy of every inbox file before the agent touches it, so a file the
# agent deletes or rewrites by mistake can still be recovered.
if [ "$KB_PROCESS_ARCHIVE" = "true" ]; then
  if [ "$STATE" = "$VAULT/logs" ]; then
    ARCHIVE_COPY_BASE="$VAULT/inbox/.archive/$(date '+%Y%m%d-%H%M%S')"
  else
    ARCHIVE_COPY_BASE="$STATE/inbox-archive/$(date '+%Y%m%d-%H%M%S')"
  fi
  ARCHIVE_COPY_DIR="$ARCHIVE_COPY_BASE"
  n=1
  while [ -e "$ARCHIVE_COPY_DIR" ]; do ARCHIVE_COPY_DIR="$ARCHIVE_COPY_BASE-$n"; n=$((n + 1)); done
  COPIED=0
  for f in ${INBOX_FILES[@]+"${INBOX_FILES[@]}"}; do
    [ -f "$f" ] || continue
    rel="${f#"$VAULT/inbox/"}"
    mkdir -p "$ARCHIVE_COPY_DIR/$(dirname "$rel")"
    cp -p "$f" "$ARCHIVE_COPY_DIR/$rel"
    COPIED=$((COPIED + 1))
  done
  [ "$COPIED" -gt 0 ] && log "Copied $COPIED inbox file(s) to ${ARCHIVE_COPY_DIR#"$VAULT/"}/ before processing"
else
  log "Inbox copy before processing turned off (KB_PROCESS_ARCHIVE=$KB_PROCESS_ARCHIVE)"
fi

# Review (off by default): remember which notes exist now, so the ones this
# run creates or changes can be marked "review: pending" afterwards.
REVIEW_SNAPSHOT=""
if [ -f "$PYTHON_VENV" ] && [ -f "$VAULT/bin/kb_review.py" ] \
   && KB_VAULT="$VAULT" "$PYTHON_VENV" "$VAULT/bin/kb_review.py" enabled 2>/dev/null; then
  REVIEW_SNAPSHOT="$STATE/review-snapshot.json"
  if ! KB_VAULT="$VAULT" "$PYTHON_VENV" "$VAULT/bin/kb_review.py" snapshot "$REVIEW_SNAPSHOT" 2>> "$LOG"; then
    log "WARNING: couldn't record the notes before the run, so this run's notes won't be marked for review."
    REVIEW_SNAPSHOT=""
  fi
fi

EXIT_CODE=0
PROMPT="$PROCESS_PROMPT"
[ "$KB_PROCESS_PROFILE" = "safe" ] && PROMPT="$SAFE_PROCESS_PROMPT"
if [ -n "$BATCH_NOTE" ]; then
  PROMPT="$PROMPT

In this run, process only these files and leave every other file in inbox/ untouched for the next run:"
  for f in "${INBOX_FILES[@]}"; do PROMPT="$PROMPT
- inbox/${f#"$VAULT/inbox/"}"; done
fi

case "$KB_PROCESS_AGENT" in
  opencode)
    OPENCODE_ARGS=(run --dir "$VAULT")
    if [ "$KB_PROCESS_PROFILE" = "safe" ]; then
      # Explicit allow/deny rules: nothing is left to ask, so no auto-approve flag.
      export OPENCODE_PERMISSION='{"*":"allow","bash":"deny","webfetch":"deny","websearch":"deny","external_directory":"deny"}'
    else
      PERMISSION_FLAG=$(opencode_permission_flag)
      [ -n "$PERMISSION_FLAG" ] && OPENCODE_ARGS+=("$PERMISSION_FLAG")
    fi
    OPENCODE_ARGS+=(--title "KeyBrain inbox processing")
    [ -n "$KB_PROCESS_MODEL" ] && OPENCODE_ARGS+=(--model "$KB_PROCESS_MODEL")
    [ -n "$KB_PROCESS_VARIANT" ] && OPENCODE_ARGS+=(--variant "$KB_PROCESS_VARIANT")
    set +e
    "$OPENCODE_BIN" "${OPENCODE_ARGS[@]}" "$PROMPT" >> "$LOG" 2>&1
    EXIT_CODE=$?
    set -e
    ;;
  claude)
    # Claude Code has no --cwd option: it works in the directory it starts in.
    # The prompt goes through stdin: --allowedTools/--disallowedTools take a
    # variable number of values and would swallow a prompt passed after them.
    CLAUDE_ARGS=(--print)
    if [ "$KB_PROCESS_PROFILE" = "safe" ]; then
      CLAUDE_ARGS+=(
        --allowedTools "Read,Write,Edit,Glob,Grep"
        --disallowedTools "Bash,WebFetch,WebSearch"
      )
    else
      CLAUDE_ARGS+=(--allowedTools "Read,Write,Edit,Bash,Glob,Grep,WebFetch")
    fi
    [ -n "$KB_PROCESS_MODEL" ] && CLAUDE_ARGS+=(--model "$KB_PROCESS_MODEL")
    [ -n "$KB_PROCESS_EFFORT" ] && CLAUDE_ARGS+=(--effort "$KB_PROCESS_EFFORT")
    [ -n "$KB_PROCESS_MAX_BUDGET_USD" ] && CLAUDE_ARGS+=(--max-budget-usd "$KB_PROCESS_MAX_BUDGET_USD")
    set +e
    (cd "$VAULT" && printf '%s\n' "$PROMPT" | "$CLAUDE_BIN" "${CLAUDE_ARGS[@]}") >> "$LOG" 2>&1
    EXIT_CODE=$?
    set -e
    ;;
  *)
    log "ERROR: unsupported KB_PROCESS_AGENT: $KB_PROCESS_AGENT"
    exit 1
    ;;
esac

# Mark what the agent wrote, also when it failed halfway.
if [ -n "$REVIEW_SNAPSHOT" ]; then
  KB_VAULT="$VAULT" "$PYTHON_VENV" "$VAULT/bin/kb_review.py" mark "$REVIEW_SNAPSHOT" >> "$LOG" 2>&1 || true
  rm -f "$REVIEW_SNAPSHOT"
fi

if [ $EXIT_CODE -ne 0 ]; then
  log "ERROR: $KB_PROCESS_AGENT exited with code $EXIT_CODE"
  log "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  exit $EXIT_CODE
fi

log "$KB_PROCESS_AGENT processing complete."

# Safe profile: the agent can't delete, so move what it processed out of inbox/.
# Archived, not deleted, so a file the agent skipped can still be recovered.
if [ "$KB_PROCESS_PROFILE" = "safe" ]; then
  ARCHIVE_DIR="$STATE/inbox-processed/$(date '+%Y%m%d-%H%M%S')"
  ARCHIVED=0
  for f in ${INBOX_FILES[@]+"${INBOX_FILES[@]}"}; do
    [ -f "$f" ] || continue
    rel="${f#"$VAULT/inbox/"}"
    mkdir -p "$ARCHIVE_DIR/$(dirname "$rel")"
    mv "$f" "$ARCHIVE_DIR/$rel"
    ARCHIVED=$((ARCHIVED + 1))
  done
  [ "$ARCHIVED" -gt 0 ] && log "Archived $ARCHIVED inbox file(s) in ${ARCHIVE_DIR#"$VAULT/"}"
fi

# Git sync (opt-in)
if [ "$KB_AUTO_COMMIT" = "true" ]; then
  cd "$VAULT"
  git add -A
  if ! git diff --cached --quiet; then
    COMMIT_MSG="kb: auto-processed $(date '+%Y-%m-%d %H:%M')"
    git commit -m "$COMMIT_MSG"
    log "Committed locally: $COMMIT_MSG"
    if [ "$KB_AUTO_PUSH" = "true" ]; then
      if git push 2>> "$LOG"; then
        log "Pushed to remote."
      else
        log "WARNING: Push failed. Commit saved locally."
      fi
    fi
  else
    log "No changes to commit."
  fi
fi

# Re-index ChromaDB
if [ -f "$PYTHON_VENV" ]; then
  log "Re-indexing ChromaDB..."
  "$PYTHON_VENV" "$VAULT/bin/kb-index.py" >> "$LOG" 2>&1
  log "ChromaDB updated."
fi

log "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
