#!/usr/bin/env python3
"""kb init: guided setup for an installed KeyBrain.

  kb init                       asks, shows what would change, and saves only on yes
  kb init --agent claude --model provider/model --yes
                                same without questions (for scripts)

Options:
  --agent opencode|claude   agent that processes the inbox
  --model NAME              model for that agent ("default" = the agent's own)
  --example / --no-example  add an example note to the inbox (default: ask, or no with --yes)
  --process-example         process the inbox right after adding the example
  --yes                     don't ask; apply the options given

It asks three things: which vault to use, which agent processes the inbox and
with which model. Then it can add an example note and process it, so you see
the result in a few minutes. Before saving it shows every change. The agent
and model go to the KeyBrain lines of your shell profile (the same lines the
installer writes); a copy of the profile is kept first in init-backup/ of this computer's
KeyBrain state folder (see bin/kb_paths.py).
Notes, wiki and decisions are never touched.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import kb_paths
except ImportError:  # pragma: no cover - only if bin/ is incomplete
    kb_paths = None

AGENTS = {"opencode": "OpenCode", "claude": "Claude Code"}
MODEL_RE = re.compile(r"^[A-Za-z0-9._:/@+-]{1,200}$")
EXAMPLE_NOTE = """\
# Example note from kb init

Idea: review open decisions once a week, so none of them waits for months.
Saved with `kb init` to show how KeyBrain turns an inbox note into a wiki
article or a decision record.

Tags: keybrain, example
"""


class Answers:
    def __init__(self, assume_yes: bool, interactive: bool):
        self.assume_yes = assume_yes
        self.interactive = interactive

    def text(self, question: str, default: str) -> str:
        if self.assume_yes or not self.interactive:
            return default
        try:
            answer = input(question).strip()
        except EOFError:
            return default
        return answer or default

    def yes(self, question: str, default: bool) -> bool:
        if self.assume_yes or not self.interactive:
            return default
        try:
            answer = input(question).strip().lower()
        except EOFError:
            return default
        if not answer:
            return default
        return answer in {"y", "yes", "s", "si", "sí"}


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")) / "keybrain"


def vault_dir() -> Path:
    env = os.environ.get("KB_VAULT")
    return Path(env).expanduser() if env else Path(__file__).resolve().parent.parent


def shell_profile() -> Path:
    """The profile that already holds KeyBrain's lines, else the installer's choice."""
    home = Path.home()
    candidates = [home / n for n in (".zshrc", ".bashrc", ".bash_profile", ".profile")]
    for path in candidates:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if "# KeyBrain" in text or "export KB_VAULT=" in text:
            return path
    return home / (".bashrc" if os.environ.get("SHELL", "").endswith("bash") else ".zshrc")


def profile_value(text: str, name: str) -> Optional[str]:
    match = re.search(rf'^export {name}=(.*)$', text, re.MULTILINE)
    return match.group(1).strip().strip("'\"") if match else None


def set_profile_value(text: str, name: str, value: Optional[str]) -> str:
    """Replace, add (under "# KeyBrain") or, with value None, remove `export NAME=...`."""
    pattern = re.compile(rf'^export {name}=.*\n?', re.MULTILINE)
    if value is None:
        return pattern.sub("", text)
    line = f'export {name}="{value}"\n'
    if pattern.search(text):
        return pattern.sub(line, text, count=1)
    if text and not text.endswith("\n"):
        text += "\n"
    if "# KeyBrain\n" in text:
        return text.replace("# KeyBrain\n", "# KeyBrain\n" + line, 1)
    return text + ("\n" if text else "") + "# KeyBrain\n" + line


def pending_inbox(vault: Path) -> int:
    inbox = vault / "inbox"
    if not inbox.is_dir():
        return 0
    archive = inbox / ".archive"
    return sum(1 for p in inbox.rglob("*")
               if p.is_file() and p.name != ".gitkeep" and archive not in p.parents)


def choose_agent(answers: Answers, current: str, given: Optional[str]) -> str:
    if given:
        return given
    print("\nWhich agent should process the inbox?")
    keys = list(AGENTS)
    for n, key in enumerate(keys, 1):
        found = "found" if shutil.which(key) else "not found on PATH"
        mark = "  (current)" if key == current else ""
        print(f"  {n}) {AGENTS[key]} — {found}{mark}")
    while True:
        answer = answers.text(f"Agent [Enter keeps {current}]: ", current).lower()
        if answer in {"1", "2"}:
            return keys[int(answer) - 1]
        if answer in AGENTS:
            return answer
        print("  Type 1, 2, opencode or claude.")


def choose_model(answers: Answers, current: Optional[str], given: Optional[str]) -> Optional[str]:
    """None means the agent's own default model."""
    if given is not None:
        return None if given.lower() == "default" else given
    shown = current or "the agent's default"
    print(f"\nModel for processing (now: {shown}).")
    print('  Type a model name as your agent writes it, "default" for the agent\'s own, or Enter to keep it.')
    while True:
        answer = answers.text("Model: ", current or "default")
        if answer.lower() == "default":
            return None
        if MODEL_RE.match(answer):
            return answer
        print("  Use letters, numbers and . _ : / @ + - only.")


def run(argv: list) -> int:
    opts = {"agent": None, "model": None, "example": None, "process": False, "yes": False}
    args = list(argv)
    while args:
        arg = args.pop(0)
        if arg in {"-h", "--help"}:
            print(__doc__.strip())
            return 0
        if arg == "--yes" or arg == "-y":
            opts["yes"] = True
        elif arg == "--example":
            opts["example"] = True
        elif arg == "--no-example":
            opts["example"] = False
        elif arg == "--process-example":
            opts["process"] = True
            opts["example"] = True
        elif arg in {"--agent", "--model"} and args:
            opts[arg[2:]] = args.pop(0)
        else:
            print(f"kb init: unknown option {arg}. See: kb init --help", file=sys.stderr)
            return 2
    if opts["agent"] is not None and opts["agent"] not in AGENTS:
        print("kb init: --agent must be opencode or claude", file=sys.stderr)
        return 2
    if opts["model"] is not None and opts["model"].lower() != "default" \
            and not MODEL_RE.match(opts["model"]):
        print("kb init: --model has characters that are not allowed", file=sys.stderr)
        return 2

    interactive = sys.stdin.isatty()
    if not interactive and not opts["yes"]:
        print("kb init asks a few questions. Run it in a terminal, or pass the options and --yes.")
        print("See: kb init --help")
        return 1
    answers = Answers(opts["yes"], interactive)

    vault = vault_dir()
    source = os.environ.get("KB_VAULT_SOURCE") or ("KB_VAULT" if os.environ.get("KB_VAULT") else "this script")
    profile = shell_profile()
    try:
        profile_text = profile.read_text(encoding="utf-8")
    except OSError:
        profile_text = ""

    print("KeyBrain setup. Nothing is saved until you confirm at the end.\n")
    print(f"Vault: {vault}")
    print(f"  (chosen from {source})")
    if not answers.yes("Use this vault? [Y/n]: ", True):
        print("\nTo set up a vault in another folder, run the installer with that folder:")
        print(f"  bash {vault / 'setup' / 'install.sh'} --vault-path /path/to/folder")
        print("Nothing changed.")
        return 0

    current_agent = os.environ.get("KB_PROCESS_AGENT") or profile_value(profile_text, "KB_PROCESS_AGENT") or "opencode"
    if current_agent not in AGENTS:
        current_agent = "opencode"
    current_model = os.environ.get("KB_PROCESS_MODEL") or profile_value(profile_text, "KB_PROCESS_MODEL") or None
    agent = choose_agent(answers, current_agent, opts["agent"])
    model = choose_model(answers, current_model, opts["model"])

    add_example = opts["example"]
    if add_example is None:
        add_example = answers.yes("\nAdd an example note to the inbox to see how processing works? [Y/n]: ",
                                  not opts["yes"])
    process = opts["process"]
    if add_example and not process and not opts["yes"]:
        others = pending_inbox(vault)
        extra = f" It also processes the {others} file(s) already waiting in the inbox." if others else ""
        process = answers.yes(f"Process the inbox now with {AGENTS[agent]}? It runs the agent and may use "
                              f"tokens.{extra} [y/N]: ", False)

    # What would change.
    new_profile = profile_text
    if profile_value(profile_text, "KB_PROCESS_AGENT") != agent:
        new_profile = set_profile_value(new_profile, "KB_PROCESS_AGENT", agent)
    if model != (profile_value(profile_text, "KB_PROCESS_MODEL") or None):
        new_profile = set_profile_value(new_profile, "KB_PROCESS_MODEL", model)
    profile_changes = new_profile != profile_text
    vault_file = config_dir() / "vault"
    try:
        saved_vault = vault_file.read_text(encoding="utf-8").splitlines()[0].strip()
    except (OSError, IndexError):
        saved_vault = ""
    vault_change = saved_vault != str(vault)

    changes = []
    if profile_changes:
        changes.append(f"{profile}: agent {agent}, model {model or 'agent default'}")
    if vault_change:
        changes.append(f"{vault_file}: {vault}")
    if add_example:
        changes.append("inbox/: an example note")
    if process:
        changes.append(f"process the inbox with {AGENTS[agent]}")
    if not changes:
        print("\nEverything is already set this way. Nothing to change.")
        return 0
    print("\nThis will:")
    for change in changes:
        print(f"  - {change}")
    if not answers.yes("Go ahead? [Y/n]: ", True):
        print("Nothing changed.")
        return 0

    if profile_changes:
        if profile.exists():
            # The profile belongs to this computer: its copy goes to this
            # computer's state folder, not into the synced vault.
            state = kb_paths.state_dir(vault) if kb_paths else None
            root = state / "init-backup" if state else vault / "logs" / "init-backup"
            backup = root / time.strftime("%Y%m%d-%H%M%S")
            backup.mkdir(parents=True, exist_ok=True)
            shutil.copy2(profile, backup / profile.name)
            print(f"Copy of {profile.name} kept in {backup}/")
        profile.write_text(new_profile, encoding="utf-8")
        print(f"Saved agent and model in {profile}")
    if vault_change:
        vault_file.parent.mkdir(parents=True, exist_ok=True)
        vault_file.write_text(f"{vault}\n", encoding="utf-8")
        print(f"Saved vault path in {vault_file}")
    if add_example:
        inbox = vault / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        name = time.strftime("%Y%m%d-%H%M%S") + "-keybrain-example.md"
        n = 1
        while (inbox / name).exists():
            name = time.strftime("%Y%m%d-%H%M%S") + f"-keybrain-example-{n}.md"
            n += 1
        (inbox / name).write_text(EXAMPLE_NOTE, encoding="utf-8")
        print(f"Example note saved: inbox/{name}")

    status = 0
    if process:
        env = dict(os.environ, KB_VAULT=str(vault), KB_PROCESS_AGENT=agent)
        env.pop("KB_PROCESS_MODEL", None)
        if model:
            env["KB_PROCESS_MODEL"] = model
        print(f"\nProcessing the inbox with {AGENTS[agent]}...")
        status = subprocess.run(["bash", str(vault / "bin" / "process-inbox.sh")], env=env).returncode
        if status == 0:
            print("Done. See what it wrote with: git -C \"$KB_VAULT\" log -1 --stat")
        else:
            print("Processing did not finish. The note stays in the inbox; run kb process to retry.")
    elif add_example:
        print("Process it whenever you like with: kb process")

    if profile_changes:
        if model is None and (os.environ.get("KB_PROCESS_MODEL") or profile_value(profile_text, "KB_PROCESS_MODEL")):
            # Removing the export from the profile does not clear it in a shell that already has it.
            print(f"\nOpen a new terminal (or run: source {profile}; unset KB_PROCESS_MODEL) "
                  "so the new agent and the agent's default model apply.")
        else:
            print(f"\nOpen a new terminal (or run: source {profile}) so the new agent and model apply.")
        print("If the inbox runs on a schedule, update it too: kb cron status")
    return status


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
