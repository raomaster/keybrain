#!/usr/bin/env bash
# ============================================================
# KeyBrain — one-line installer (macOS / Linux / WSL2)
# ============================================================
#   curl -fsSL https://raw.githubusercontent.com/raomaster/keybrain/main/setup/get.sh | bash
#
# Downloads the latest KeyBrain release, checks it against the release's
# SHA256SUMS (the same check `kb update` makes) and runs setup/install.sh from
# it. Nothing is cloned and nothing is run before the checksum matches.
#
# Options (after `bash -s --` when piped):
#   -y, --yes            No questions: default vault ($HOME/Knowledge) and the
#                        processing agent found on this computer
#   --version vX.Y.Z     Install that release instead of the latest
#   anything else        Passed to setup/install.sh (for example
#                        --vault-path PATH, --skip-obsidian, --process-agent claude)
#
#   curl -fsSL .../get.sh | bash -s -- -y
#   curl -fsSL .../get.sh | bash -s -- --vault-path "$HOME/Notes"
#
# Environment (for tests and mirrors):
#   KEYBRAIN_VERSION     Same as --version
#   KB_GET_API_BASE      Release API base (default: GitHub's API for this repo)
#   KB_GET_TTY           Terminal to read answers from when piped (default /dev/tty)
# ============================================================

# Everything runs inside main, so a download cut short runs nothing.
main() {
  set -euo pipefail

  local repo="raomaster/keybrain"
  local api_base="${KB_GET_API_BASE:-https://api.github.com/repos/$repo}"
  local tty="${KB_GET_TTY:-/dev/tty}"
  local version="${KEYBRAIN_VERSION:-}" assume_yes=false
  local -a pass=()

  while [ $# -gt 0 ]; do
    case "$1" in
      -y|--yes) assume_yes=true; shift ;;
      --version)
        [ $# -ge 2 ] || die "--version needs a value, for example --version v0.6.0"
        version="$2"; shift 2 ;;
      -h|--help)
        echo "Usage: get.sh [-y] [--version vX.Y.Z] [install.sh options]"
        echo "  -y, --yes          no questions, use the defaults"
        echo "  --version vX.Y.Z   install that release instead of the latest"
        return 0 ;;
      *) pass+=("$1"); shift ;;
    esac
  done
  if [ "$assume_yes" = true ]; then
    pass+=("--non-interactive")
  fi

  need curl
  need tar

  # Where the installer reads its answers from. Piped into bash, stdin is the
  # script itself, so questions go to the terminal instead (as rustup does).
  local answers=""
  if [ "$assume_yes" = false ] && [ ! -t 0 ]; then
    if (exec <"$tty") 2>/dev/null; then
      answers="$tty"
    else
      die "No terminal to ask questions in. Run it again with -y to use the defaults:
       curl -fsSL https://raw.githubusercontent.com/$repo/main/setup/get.sh | bash -s -- -y"
    fi
  fi

  say "Looking for the ${version:-latest} KeyBrain release..."
  local release_json
  if [ -n "$version" ]; then
    case "$version" in v*) ;; *) version="v$version" ;; esac
    release_json=$(curl -fsSL "$api_base/releases/tags/$version" 2>/dev/null) \
      || die "Could not find release $version. The list is at https://github.com/$repo/releases"
  else
    release_json=$(curl -fsSL "$api_base/releases/latest" 2>/dev/null) \
      || die "Could not reach GitHub to find the latest release. Check your connection and try again."
  fi
  local tag
  tag=$(printf '%s\n' "$release_json" | grep -o '"tag_name"[[:space:]]*:[[:space:]]*"[^"]*"' | head -n 1 | cut -d'"' -f4)
  [ -n "$tag" ] || die "GitHub answered without a release name. Try again in a minute."

  local package="keybrain-${tag#v}.tar.gz"
  local package_url sums_url
  package_url=$(asset_url "$release_json" "$package" "$repo")
  sums_url=$(asset_url "$release_json" SHA256SUMS "$repo")
  if [ -z "$package_url" ] || [ -z "$sums_url" ]; then
    die "Release $tag has no checked package (releases before 0.6.0 don't).
       Install 0.6.0 or newer, or follow the manual steps in https://github.com/$repo#install"
  fi

  local tmp
  tmp=$(mktemp -d)
  # shellcheck disable=SC2064  # expand now: tmp is local and gone at exit
  trap "rm -rf '$tmp'" EXIT

  say "Downloading KeyBrain $tag..."
  curl -fsSL "$package_url" -o "$tmp/$package" || die "Could not download $package. Nothing was installed."
  curl -fsSL "$sums_url" -o "$tmp/SHA256SUMS" || die "Could not download the checksums of $tag. Nothing was installed."

  local expected actual
  expected=$(awk -v f="$package" '$2 == f || $2 == "*" f { print tolower($1); exit }' "$tmp/SHA256SUMS")
  actual=$(sha256_of "$tmp/$package" | tr '[:upper:]' '[:lower:]')
  [ -n "$expected" ] || die "SHA256SUMS of $tag doesn't list $package. Nothing was installed."
  [ -n "$actual" ] || die "Could not compute a SHA-256 (no sha256sum, shasum or python3). Nothing was installed."
  if [ "$expected" != "$actual" ]; then
    die "The download doesn't match the checksum published with $tag.
       It may be damaged or altered. Nothing was installed."
  fi
  say "Checksum verified."

  mkdir -p "$tmp/src"
  tar xzf "$tmp/$package" -C "$tmp/src" 2>/dev/null || die "The download is not a valid archive. Nothing was installed."
  local src="$tmp/src/keybrain-${tag#v}"
  if [ ! -f "$src/setup/install.sh" ] || [ ! -f "$src/bin/kb" ]; then
    die "The release $tag doesn't look like KeyBrain. Nothing was installed."
  fi

  say "Starting the installer..."
  echo ""
  if [ -n "$answers" ]; then
    bash "$src/setup/install.sh" ${pass[@]+"${pass[@]}"} <"$answers"
  else
    bash "$src/setup/install.sh" ${pass[@]+"${pass[@]}"}
  fi
}

say() { printf '\033[0;32m[KB]\033[0m %s\n' "$*"; }
die() { printf '\033[0;31m[KB ERROR]\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "KeyBrain's installer needs '$1'. Install it and run this again."; }

# asset_url <release json> <file name> <repo> → download URL of that release
# file. Only GitHub's own release downloads are accepted, unless a test or
# mirror set KB_GET_API_BASE.
asset_url() {
  local url
  printf '%s\n' "$1" \
    | grep -o '"browser_download_url"[[:space:]]*:[[:space:]]*"[^"]*"' \
    | cut -d'"' -f4 \
    | while IFS= read -r url; do
        [ "${url##*/}" = "$2" ] || continue
        if [ -n "${KB_GET_API_BASE:-}" ] || [[ "$url" == "https://github.com/$3/releases/download/"* ]]; then
          printf '%s\n' "$url"
          break
        fi
      done
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then
    sha256sum "$1" | cut -d' ' -f1
  elif command -v shasum >/dev/null 2>&1; then
    shasum -a 256 "$1" | cut -d' ' -f1
  elif command -v python3 >/dev/null 2>&1; then
    python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' "$1"
  fi
}

main "$@"
