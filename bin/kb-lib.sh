#!/usr/bin/env bash
# kb-lib.sh — helpers shared by the KeyBrain shell commands. Sourced, not run.
#
# Per-computer state lives outside the vault, so a vault synced by Google
# Drive, OneDrive or git doesn't carry one computer's backups, logs and locks
# to the others:
#
#   ~/.local/share/keybrain/vaults/<id>/     (XDG_DATA_HOME is respected)
#   %LOCALAPPDATA%\KeyBrain\vaults\<id>\     (Windows, Git Bash)
#
# <id> is created once and kept inside the vault in .keybrain/id, so every
# computer that opens the same vault uses the same id. KB_STATE_HOME replaces
# the folder that holds vaults/ (used by tests).
#
# Settings for this computer live in ~/.config/keybrain/config (XDG_CONFIG_HOME
# is respected), one KEY=value per line. Only the keys in KB_CONFIG_KEYS are
# read, and an environment variable always wins over the file, so cron and
# agents use the same venv and search index as the terminal. The file is read,
# never run. bin/kb_paths.py reads it the same way for Python.

# kb_state_root → folder that holds vaults/<id>/ for this computer.
kb_state_root() {
  if [ -n "${KB_STATE_HOME:-}" ]; then
    printf '%s' "$KB_STATE_HOME"
    return 0
  fi
  case "$(uname -s 2>/dev/null)" in
    MINGW*|MSYS*|CYGWIN*)
      if [ -n "${LOCALAPPDATA:-}" ]; then
        if command -v cygpath >/dev/null 2>&1; then
          printf '%s/KeyBrain' "$(cygpath -u "$LOCALAPPDATA")"
        else
          printf '%s/KeyBrain' "$LOCALAPPDATA"
        fi
        return 0
      fi
      ;;
  esac
  printf '%s/keybrain' "${XDG_DATA_HOME:-$HOME/.local/share}"
}

KB_CONFIG_KEYS="KB_VENV KB_CHROMADB"

# kb_config_file → path of this computer's KeyBrain settings file.
kb_config_file() {
  printf '%s/keybrain/config' "${XDG_CONFIG_HOME:-$HOME/.config}"
}

# kb_config_get <KEY> → the value saved for KEY in the config file, if any.
kb_config_get() {
  local key="$1" file line value
  file=$(kb_config_file)
  [ -f "$file" ] || return 0
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in "$key="*) ;; *) continue ;; esac
    value="${line#*=}"
    # Optional quotes around the whole value.
    case "$value" in
      \"*\") value="${value#\"}"; value="${value%\"}" ;;
      \'*\') value="${value#\'}"; value="${value%\'}" ;;
    esac
    printf '%s' "$value"
  done < "$file"
}

# kb_load_config → export each KB_CONFIG_KEYS value from the config file when
# the environment doesn't set it already.
kb_load_config() {
  local key value
  for key in $KB_CONFIG_KEYS; do
    [ -n "${!key:-}" ] && continue
    value=$(kb_config_get "$key")
    if [ -n "$value" ]; then
      export "$key=$value"
    fi
  done
  return 0
}

# kb_config_save_missing → add to the config file the KB_CONFIG_KEYS that the
# environment sets and the file doesn't have yet. Never changes a saved value
# or another line. Prints the keys it added.
kb_config_save_missing() {
  local file key added="" tmp
  file=$(kb_config_file)
  for key in $KB_CONFIG_KEYS; do
    [ -n "${!key:-}" ] || continue
    case "${!key}" in *$'\n'*) continue ;; esac
    [ -n "$(kb_config_get "$key")" ] && continue
    added="$added $key"
  done
  [ -n "$added" ] || return 0
  mkdir -p "$(dirname "$file")" 2>/dev/null || return 1
  tmp="$file.tmp.$$"
  {
    if [ -f "$file" ]; then
      cat "$file"
      [ -n "$(tail -c 1 "$file" 2>/dev/null)" ] && echo ""
    else
      echo "# KeyBrain settings for this computer. KEY=value; environment variables win."
    fi
    for key in $added; do
      printf '%s=%s\n' "$key" "${!key}"
    done
  } > "$tmp" 2>/dev/null && mv -f "$tmp" "$file" 2>/dev/null || { rm -f "$tmp"; return 1; }
  printf '%s' "${added# }"
}

# kb_random_id → 16 random hex characters.
kb_random_id() {
  local id=""
  if [ -r /dev/urandom ]; then
    id=$(od -An -N8 -tx1 /dev/urandom 2>/dev/null | tr -d ' \n' || true)
  fi
  if [ -z "$id" ]; then
    id=$(printf '%s-%s-%s' "$(date +%s)" "$$" "${RANDOM:-0}" | cksum | cut -d' ' -f1)
  fi
  printf '%s' "$id"
}

# kb_valid_id <text> → true for ids KeyBrain can use as a folder name.
kb_valid_id() {
  [[ "${1:-}" =~ ^[A-Za-z0-9_-]{4,64}$ ]]
}

# kb_vault_id <vault> → the vault's id, created in <vault>/.keybrain/id the
# first time. When the vault can't be written (read-only copy), the id comes
# from the vault's path instead, and nothing is written.
kb_vault_id() {
  local vault="$1" file id new tmp real
  file="$vault/.keybrain/id"
  if [ -f "$file" ]; then
    id=$(head -n 1 "$file" 2>/dev/null | tr -d '[:space:]')
    if kb_valid_id "$id"; then
      printf '%s' "$id"
      return 0
    fi
  fi
  new=$(kb_random_id)
  if mkdir -p "$vault/.keybrain" 2>/dev/null; then
    tmp="$vault/.keybrain/.id.$$"
    if printf '%s\n' "$new" > "$tmp" 2>/dev/null; then
      # Never replace a valid id another process wrote in the meantime.
      if [ -f "$file" ] && ! kb_valid_id "$(head -n 1 "$file" 2>/dev/null | tr -d '[:space:]')"; then
        mv -f "$tmp" "$file" 2>/dev/null
      else
        mv -n "$tmp" "$file" 2>/dev/null
      fi
      rm -f "$tmp"
    fi
    id=$(head -n 1 "$file" 2>/dev/null | tr -d '[:space:]')
    if kb_valid_id "$id"; then
      printf '%s' "$id"
      return 0
    fi
  fi
  real=$(cd -P "$vault" 2>/dev/null && pwd || printf '%s' "$vault")
  printf 'path-%s' "$(printf '%s' "$real" | cksum | cut -d' ' -f1)"
}

# kb_vault_id_peek <vault> → the id saved in the vault, without creating one.
kb_vault_id_peek() {
  local id
  [ -f "$1/.keybrain/id" ] || return 1
  id=$(head -n 1 "$1/.keybrain/id" 2>/dev/null | tr -d '[:space:]')
  kb_valid_id "$id" || return 1
  printf '%s' "$id"
}

# kb_state_dir_peek <vault> → the state folder for <vault> if it exists, without
# creating anything (for read-only commands such as kb doctor).
kb_state_dir_peek() {
  local id dir
  id=$(kb_vault_id_peek "$1") || return 1
  dir="$(kb_state_root)/vaults/$id"
  [ -d "$dir" ] || return 1
  printf '%s' "$dir"
}

# kb_lock_busy <lock_dir> → true while another inbox run holds <lock_dir>: its
# pid is alive, or it has no pid yet and is less than an hour old.
kb_lock_busy() {
  local lock="$1" pid
  [ -d "$lock" ] || return 1
  pid=$(cat "$lock/pid" 2>/dev/null || true)
  if [ -n "$pid" ]; then
    kill -0 "$pid" 2>/dev/null
    return
  fi
  [ -z "$(find "$lock" -maxdepth 0 -mmin +60 2>/dev/null)" ]
}

# kb_state_dir <vault> → this computer's state folder for <vault>, created if
# needed. Prints nothing and fails when it can't be created.
kb_state_dir() {
  local vault="$1" dir real
  dir="$(kb_state_root)/vaults/$(kb_vault_id "$vault")"
  mkdir -p "$dir" 2>/dev/null || return 1
  [ -d "$dir" ] && [ -w "$dir" ] || return 1
  # For people looking at the folder: which vault it belongs to.
  real=$(cd -P "$vault" 2>/dev/null && pwd || printf '%s' "$vault")
  if [ "$(head -n 1 "$dir/vault-path" 2>/dev/null || true)" != "$real" ]; then
    printf '%s\n' "$real" > "$dir/vault-path" 2>/dev/null || true
  fi
  printf '%s' "$dir"
}

# kb_state_or_legacy <vault> → kb_state_dir, or <vault>/logs as before when
# the state folder can't be created. Never fails.
kb_state_or_legacy() {
  local dir
  if dir=$(kb_state_dir "$1") && [ -n "$dir" ]; then
    printf '%s' "$dir"
  else
    printf '%s' "$1/logs"
  fi
}

# kb_unique_path <path> → <path>, or <path>-N when it already exists.
kb_unique_path() {
  local base="$1" path="$1" n=1
  while [ -e "$path" ]; do
    path="$base-$n"
    n=$((n + 1))
  done
  printf '%s' "$path"
}

# ---------------------------------------------------------------------------
# Cron run marks. Each KeyBrain cron line ends with
#   ; echo $? > '<state>/cron-<job>.last'
# the same "ping after the command" that healthchecks.io and Cronitor use, kept
# in a local file: its time is the job's last run and its content the exit
# code. It is written even when cron could not open the script (a vault on a
# disk that macOS keeps cron out of), and a mark that gets old means cron
# stopped. `kb cron install` and the migration write "never" first, so a job
# that has never run shows up too.

# kb_cron_job <line> → process or dream for a KeyBrain cron line.
kb_cron_job() {
  case "$1" in
    *process-inbox.sh*) printf 'process' ;;
    *kb-dream*) printf 'dream' ;;
  esac
}

# kb_cron_mark_suffix <file> → what ends a cron line to record its runs.
kb_cron_mark_suffix() {
  printf "; echo \$? > '%s'" "$1"
}

# kb_cron_mark_of <line> → the run mark file a cron line writes, if any.
kb_cron_mark_of() {
  local re="echo \\\$\\? > '([^']+\\.last)'"
  [[ "$1" =~ $re ]] && printf '%s' "${BASH_REMATCH[1]}"
}

# kb_cron_interval <line> → seconds between runs for the usual schedules.
kb_cron_interval() {
  local m h dom mon dow
  case "$1" in
    @hourly*) printf 3600; return 0 ;;
    @daily*|@midnight*) printf 86400; return 0 ;;
    @weekly*) printf 604800; return 0 ;;
    @*) return 0 ;;
  esac
  read -r m h dom mon dow _ <<< "$1"
  [ "$dom $mon $dow" = "* * *" ] || return 0
  if [ "$h" = "*" ]; then
    [[ "$m" =~ ^\*/([0-9]+)$ ]] && { printf '%s' $(( 10#${BASH_REMATCH[1]} * 60 )); return 0; }
    [ "$m" = "*" ] && { printf 60; return 0; }
    [[ "$m" =~ ^[0-9]+$ ]] && printf 3600
    return 0
  fi
  [[ "$h" =~ ^[0-9]+$ && "$m" =~ ^[0-9]+$ ]] && printf 86400
  return 0
}

# kb_human_age <seconds> → "5 min", "3 h", "2 days".
kb_human_age() {
  local s="$1"
  if [ "$s" -lt 120 ]; then printf '%s s' "$s"
  elif [ "$s" -lt 7200 ]; then printf '%s min' $(( s / 60 ))
  elif [ "$s" -lt 172800 ]; then printf '%s h' $(( s / 3600 ))
  else printf '%s days' $(( s / 86400 ))
  fi
}

# kb_cron_last <line> → "<level>|<message>" about the job's last run, where
# level is ok, warn or info.
kb_cron_last() {
  local line="$1" mark code t now age interval log last msg late=false lock lt
  if ! mark=$(kb_cron_mark_of "$line"); then
    printf 'info|runs are not recorded yet; any kb command from your terminal adds that to this line\n'
    return 0
  fi
  if [ ! -f "$mark" ]; then
    printf 'info|no run recorded yet\n'
    return 0
  fi
  code=$(head -n 1 "$mark" 2>/dev/null | tr -d '[:space:]')
  t=$(date -r "$mark" +%s 2>/dev/null || echo 0)
  now=$(date +%s)
  age=$(( now - t ))
  [ "$age" -lt 0 ] && age=0
  interval=$(kb_cron_interval "$line")
  [ -n "$interval" ] && [ "$age" -gt $(( interval * 2 + 600 )) ] && late=true
  if [ "$code" = "never" ]; then
    if [ "$late" = true ]; then
      printf 'warn|cron has not run this job since it was set up %s ago; check that cron is running on this computer\n' "$(kb_human_age "$age")"
    else
      printf 'info|set up %s ago; no run yet\n' "$(kb_human_age "$age")"
    fi
    return 0
  fi
  # Runs skip while another holds the inbox lock, and each skip ends with 0,
  # so a run that hangs would look fine: check the lock's age too.
  lock="$(dirname "$mark")/.process-inbox.lock"
  if [ "$(kb_cron_job "$line")" = "process" ] && kb_lock_busy "$lock"; then
    lt=$(date -r "$lock" +%s 2>/dev/null || echo "$now")
    if [ $(( now - lt )) -gt $(( ${interval:-3600} * 2 + 600 )) ]; then
      printf 'warn|an inbox run has been working for %s (pid %s), and later runs skip meanwhile; it may be stuck\n' \
        "$(kb_human_age $(( now - lt )))" "$(cat "$lock/pid" 2>/dev/null || echo '?')"
      return 0
    fi
  fi
  if [ "$code" = "0" ]; then
    if [ "$late" = true ]; then
      printf 'warn|last run %s ago, but it should run every %s; cron may have stopped\n' \
        "$(kb_human_age "$age")" "$(kb_human_age "$interval")"
    else
      printf 'ok|last run %s ago, finished fine\n' "$(kb_human_age "$age")"
    fi
    return 0
  fi
  msg="last run $(kb_human_age "$age") ago failed (exit ${code:-?})"
  [ "$late" = true ] && msg="$msg, and cron has not run it since"
  local re=">> '([^']+)'"
  if [[ "$line" =~ $re ]]; then
    log="${BASH_REMATCH[1]}"
    last=$(tail -n 1 "$log" 2>/dev/null | cut -c1-200 || true)
    [ -n "$last" ] && msg="$msg: $last"
  fi
  case "$code" in
    126|127)
      msg="$msg. Cron could not run a command"
      if [ "$(uname -s 2>/dev/null)" = "Darwin" ]; then
        msg="$msg; macOS keeps cron out of external disks, iCloud, Google Drive, Documents, Desktop and Downloads unless cron has Full Disk Access (System Settings > Privacy & Security)"
      fi
      ;;
  esac
  printf 'warn|%s\n' "$msg"
}

# kb_cron_mark_never <file>: a job set up but not run yet (keeps a real result).
kb_cron_mark_never() {
  [ -f "$1" ] && return 0
  mkdir -p "$(dirname "$1")" 2>/dev/null && printf 'never\n' > "$1" 2>/dev/null
  return 0
}

# ── Processor computer ─────────────────────────────────────────────────────
# When the vault syncs between computers (Google Drive, OneDrive, git), only
# one of them processes the inbox, so two computers never classify the same
# note twice. <vault>/.keybrain/processor names that computer; it syncs with
# the vault. The first computer that has inbox files to process takes it, and
# `kb processor here` moves it to another one.

# kb_computer_id → this computer's id, created once in the state root.
kb_computer_id() {
  local file id tmp
  file="$(kb_state_root)/computer-id"
  id=$(head -n 1 "$file" 2>/dev/null | tr -d '[:space:]')
  if ! kb_valid_id "$id"; then
    mkdir -p "$(dirname "$file")" 2>/dev/null || return 1
    tmp="$file.$$"
    printf '%s\n' "$(kb_random_id)" > "$tmp" 2>/dev/null || return 1
    mv -n "$tmp" "$file" 2>/dev/null
    rm -f "$tmp"
    id=$(head -n 1 "$file" 2>/dev/null | tr -d '[:space:]')
    kb_valid_id "$id" || return 1
  fi
  printf '%s' "$id"
}

# kb_computer_name → a name people recognize for this computer.
kb_computer_name() {
  local name=""
  if [ "$(uname -s 2>/dev/null)" = "Darwin" ]; then
    name=$(scutil --get ComputerName 2>/dev/null || true)
  fi
  [ -n "$name" ] || name=$(hostname 2>/dev/null || uname -n 2>/dev/null || echo "this computer")
  printf '%s' "$name" | tr -d '\n\r'
}

# kb_processor_field <vault> <key> → a value from <vault>/.keybrain/processor.
kb_processor_field() {
  local file="$1/.keybrain/processor"
  [ -f "$file" ] || return 1
  sed -n "s/^$2=//p" "$file" 2>/dev/null | head -n 1 | tr -d '\r'
}

# kb_processor_is_me <vault> → true when no computer is set yet or it is this one.
kb_processor_is_me() {
  local who me
  who=$(kb_processor_field "$1" id 2>/dev/null || true)
  [ -n "$who" ] || return 0
  # Read only: a computer with no id yet can't be the one that was chosen.
  me=$(head -n 1 "$(kb_state_root)/computer-id" 2>/dev/null | tr -d '[:space:]')
  [ "$who" = "$me" ]
}

# kb_processor_set <vault> → make this computer the vault's processor.
kb_processor_set() {
  local vault="$1" me tmp
  me=$(kb_computer_id) || return 1
  mkdir -p "$vault/.keybrain" 2>/dev/null || return 1
  tmp="$vault/.keybrain/.processor.$$"
  {
    echo "# The computer that processes this vault's inbox. Change it with: kb processor here"
    echo "id=$me"
    echo "name=$(kb_computer_name)"
    echo "since=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  } > "$tmp" 2>/dev/null && mv -f "$tmp" "$vault/.keybrain/processor" 2>/dev/null \
    || { rm -f "$tmp"; return 1; }
}

# kb_processor_claim <vault> → take the processor role if no computer has it.
# Prints "claimed" when this computer just took it.
kb_processor_claim() {
  [ -z "$(kb_processor_field "$1" id 2>/dev/null || true)" ] || return 0
  kb_processor_set "$1" && echo "claimed"
}

# kb_processor_describe <vault> → one line on who processes the inbox.
kb_processor_describe() {
  local who name since
  who=$(kb_processor_field "$1" id 2>/dev/null || true)
  if [ -z "$who" ]; then
    echo "no computer yet; the first one with inbox files to process takes it"
    return
  fi
  name=$(kb_processor_field "$1" name 2>/dev/null || true)
  since=$(kb_processor_field "$1" since 2>/dev/null || true)
  if kb_processor_is_me "$1"; then
    printf 'this computer (%s), since %s\n' "${name:-?}" "${since:-?}"
  else
    printf '%s, since %s; this computer leaves the inbox to it (kb processor here to change)\n' "${name:-another computer}" "${since:-?}"
  fi
}

# ── Background processing ──────────────────────────────────────────────────
# Some computers can't run the inbox from cron: macOS keeps cron out of
# external disks, iCloud, cloud drives and the Documents, Desktop and
# Downloads folders. There `kb` itself starts the inbox run in the background
# when you use it from a terminal, at most every 15 minutes and 20 files at a
# time. KB_BACKGROUND_PROCESS=false turns it off.

# kb_protected_path <dir> → true when macOS keeps cron out of <dir>.
kb_protected_path() {
  local real
  [ "$(uname -s 2>/dev/null)" = "Darwin" ] || return 1
  real=$(cd -P "$1" 2>/dev/null && pwd || printf '%s' "$1")
  case "$real" in
    /Volumes/*|"$HOME/Library/CloudStorage/"*|"$HOME/Library/Mobile Documents/"*) return 0 ;;
    "$HOME/Documents"|"$HOME/Documents/"*|"$HOME/Desktop"|"$HOME/Desktop/"*|"$HOME/Downloads"|"$HOME/Downloads/"*) return 0 ;;
  esac
  return 1
}

# kb_cron_cannot_run <line> → true when the run mark shows cron can't run the
# inbox job: the script could not be opened (126/127), or it never ran late.
kb_cron_cannot_run() {
  local mark code now t interval
  mark=$(kb_cron_mark_of "$1") || return 1
  [ -f "$mark" ] || return 1
  code=$(head -n 1 "$mark" 2>/dev/null | tr -d '[:space:]')
  case "$code" in
    126|127) return 0 ;;
    never)
      now=$(date +%s)
      t=$(date -r "$mark" +%s 2>/dev/null || echo "$now")
      interval=$(kb_cron_interval "$1" 2>/dev/null || echo 3600)
      [ $(( now - t )) -gt $(( ${interval:-3600} * 2 + 600 )) ]
      return
      ;;
  esac
  return 1
}

# kb_inbox_pending <vault> → number of inbox files waiting to be processed.
kb_inbox_pending() {
  local esc
  esc=$(printf '%s' "$1/inbox" | sed 's/[][*?\\]/\\&/g')
  find "$1/inbox" -type f ! -name '.gitkeep' ! -path "$esc/.archive/*" 2>/dev/null | wc -l | tr -d ' '
}

# kb_background_reason <vault> <process cron line> → why kb should process in
# the background on this computer, or false when it shouldn't.
kb_background_reason() {
  local vault="$1" line="$2"
  case "${KB_BACKGROUND_PROCESS:-auto}" in false|0|no|off) return 1 ;; esac
  [ -n "$line" ] || return 1
  kb_processor_is_me "$vault" || return 1
  if kb_protected_path "$vault"; then
    echo "macOS keeps cron out of the folder this vault is in"
  elif kb_cron_cannot_run "$line"; then
    echo "cron can't run the inbox job on this computer"
  else
    return 1
  fi
}

# kb_background_due <state> → true when the last background start was 15 or
# more minutes ago (KB_BACKGROUND_EVERY_MIN changes it), and marks this start.
kb_background_due() {
  local mark="$1/background.last" now t every
  every="${KB_BACKGROUND_EVERY_MIN:-15}"
  now=$(date +%s)
  if [ -f "$mark" ]; then
    t=$(date -r "$mark" +%s 2>/dev/null || echo 0)
    [ $(( now - t )) -ge $(( every * 60 )) ] || return 1
  fi
  : > "$mark" 2>/dev/null
}

# kb_process_cron_line <vault> → this vault's inbox line in the crontab.
kb_process_cron_line() {
  local text real lines line
  if [ -n "${KB_CRONTAB_FILE:-}" ]; then
    text=$(cat "$KB_CRONTAB_FILE" 2>/dev/null || true)
  else
    text=$(crontab -l 2>/dev/null || true)
  fi
  lines=$(printf '%s\n' "$text" | grep -E 'process-inbox\.sh' | grep -v '^[[:space:]]*#' || true)
  [ -n "$lines" ] || return 1
  real=$(cd -P "$1" 2>/dev/null && pwd || printf '%s' "$1")
  while IFS= read -r line; do
    case "$line" in *"$1/bin/"*|*"$real/bin/"*|*"KB_VAULT='$1'"*|*"KB_VAULT='$real'"*) printf '%s' "$line"; return 0 ;; esac
  done <<< "$lines"
  # One inbox line and no other vault in sight: it is this vault's.
  [ "$(printf '%s\n' "$lines" | wc -l | tr -d ' ')" = "1" ] || return 1
  printf '%s' "$lines"
}

# kb_sha256 <file> → the file's SHA-256, or nothing when no tool can compute it.
kb_sha256() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" 2>/dev/null | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'
  fi
}

# kb_venv_python <venv> → the venv's Python, or nothing when the venv has none.
kb_venv_python() {
  if [ -x "$1/bin/python3" ]; then printf '%s' "$1/bin/python3"
  elif [ -f "$1/Scripts/python.exe" ]; then printf '%s' "$1/Scripts/python.exe"
  fi
}

# kb_deps_mark <vault> → the file that records which requirements.txt was last
# installed (its SHA-256) and in which venv (its real path). Same idea as
# pre-commit's .install_state_v1. It may create the state folder.
kb_deps_mark() {
  printf '%s' "$(kb_state_or_legacy "$1")/requirements.sha256"
}

# kb_deps_mark_peek <vault> → the same file for read-only checks (kb doctor):
# it creates no vault id and no state folder.
kb_deps_mark_peek() {
  local dir
  if dir=$(kb_state_dir_peek "$1"); then
    printf '%s' "$dir/requirements.sha256"
  else
    printf '%s' "$1/logs/requirements.sha256"
  fi
}

# kb_deps_stamp <vault> <venv> → the two lines a mark holds: the hash of the
# vault's requirements.txt and the venv's real path. Empty without a hash.
kb_deps_stamp() {
  local want real
  want=$(kb_sha256 "$1/requirements.txt")
  [ -n "$want" ] || return 0
  real=$(cd -P "$2" 2>/dev/null && pwd || printf '%s' "$2")
  printf '%s\n%s' "$want" "$real"
}

# kb_deps_current <vault> <venv> → true when <venv> has installed this vault's
# requirements.txt (or there is nothing to check). Creates nothing.
kb_deps_current() {
  local stamp
  [ -f "$1/requirements.txt" ] || return 0
  stamp=$(kb_deps_stamp "$1" "${2:-$1/.venv}")
  [ -n "$stamp" ] || return 0
  [ "$(head -n 2 "$(kb_deps_mark_peek "$1")" 2>/dev/null || true)" = "$stamp" ]
}

# kb_deps_record <vault> <venv> → marks this vault's requirements.txt as
# installed in <venv>.
kb_deps_record() {
  local stamp mark
  stamp=$(kb_deps_stamp "$1" "${2:-$1/.venv}")
  [ -n "$stamp" ] || return 0
  mark=$(kb_deps_mark "$1")
  mkdir -p "$(dirname "$mark")" 2>/dev/null || true
  printf '%s\n' "$stamp" > "$mark" 2>/dev/null || true
  rm -f "$mark.failed" 2>/dev/null || true
}

# kb_deps_sync <vault> <venv> [--if-needed] → installs requirements.txt in the
# venv when it changed since the last install, so a `kb update` that brings a
# new or pinned Python package needs no manual pip step. With --if-needed it
# skips quietly when nothing changed, when there is no venv (it never installs
# into the system Python), when KB_DEPS_SYNC=false, or when the same version
# already failed (kb doctor --fix retries). Messages go to stderr.
kb_deps_sync() {
  local vault="$1" venv="$2" if_needed="${3:-}" req py stamp mark log
  req="$vault/requirements.txt"
  [ -f "$req" ] || return 0
  if [ "$if_needed" = "--if-needed" ]; then
    [ "${KB_DEPS_SYNC:-true}" != "false" ] || return 0
    kb_deps_current "$vault" "$venv" && return 0
  fi
  py=$(kb_venv_python "$venv")
  if [ -z "$py" ]; then
    [ "$if_needed" = "--if-needed" ] && return 0
    echo "kb: no Python environment at $venv." >&2
    return 1
  fi
  stamp=$(kb_deps_stamp "$vault" "$venv")
  if [ "$if_needed" = "--if-needed" ] && [ -n "$stamp" ] \
     && [ "$(head -n 2 "$(kb_deps_mark_peek "$vault").failed" 2>/dev/null || true)" = "$stamp" ]; then
    return 0
  fi
  mark=$(kb_deps_mark "$vault")
  mkdir -p "$(dirname "$mark")" 2>/dev/null || true
  log="$(dirname "$mark")/pip-install.log"
  echo "kb: installing KeyBrain's Python parts for this version (once)..." >&2
  if "$py" -m pip install --quiet --disable-pip-version-check -r "$req" > "$log" 2>&1; then
    kb_deps_record "$vault" "$venv"
    return 0
  fi
  [ -n "$stamp" ] && printf '%s\n' "$stamp" > "$mark.failed" 2>/dev/null
  echo "kb: could not install KeyBrain's Python parts (details in $log)." >&2
  echo "    Fix: kb doctor --fix   (it tries again)" >&2
  return 1
}
