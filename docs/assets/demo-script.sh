#!/usr/bin/env bash
# Records docs/assets/demo.cast: asciinema rec -c docs/assets/demo-script.sh, then agg for the GIF.
cd /home/you/Knowledge || exit 1
export HOME=/home/you KB_VAULT=/home/you/Knowledge PATH=/home/you/Knowledge/bin:$PATH LANG=en_US.UTF-8 KB_PROCESS_AGENT=opencode KB_PROCESS_MODEL=ollama/qwen3:8b TERM=xterm-256color
PS="\033[1;36m~/Knowledge\033[0m \033[1;35m❯\033[0m "
type_cmd() {
  printf "$PS"; sleep 0.6
  local s="$1"; for ((i=0;i<${#s};i++)); do printf '%s' "${s:$i:1}"; sleep 0.035; done
  sleep 0.5; echo
  eval "$1"
  sleep "${2:-2.5}"
}
clear
printf "\033[2m# Save anything: a link, an idea, a file\033[0m\n"; sleep 1
type_cmd 'kb "https://example.com/local-embeddings"' 1.8
printf "\n\033[2m# Find it later by meaning, in other words\033[0m\n"; sleep 1
type_cmd 'kb search "can a web page give my agent orders" -n 1' 4.5
printf "\n\033[2m# See where your notes go\033[0m\n"; sleep 1
type_cmd 'kb status' 4
