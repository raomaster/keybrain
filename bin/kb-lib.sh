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
