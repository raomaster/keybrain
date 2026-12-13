#!/usr/bin/env python3
"""kb hermes-memory: turn KeyBrain's memory provider for Hermes on or off.

  kb hermes-memory            show whether it is on
  kb hermes-memory on         explain, ask, then turn it on
  kb hermes-memory on --yes   turn it on without asking (for scripts)
  kb hermes-memory off        turn it off and give Hermes back its previous memory

It is off by default. Nothing here runs during `kb update`.

Turning it on writes enabled=on in ~/.config/keybrain/hermes-memory and runs
`hermes config set memory.provider keybrain`. The environment variable
KB_HERMES_MEMORY=on|off wins over the file.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

ON_WORDS = {"1", "on", "true", "yes", "enabled"}
CORE_PROVIDERS = {"", "default", "builtin", "built-in", "none"}
NAME = "keybrain"
EXPLANATION = """\
KeyBrain memory for Hermes (optional, off by default)

When it is on, before each message Hermes searches your KeyBrain vault with
the message text and receives the few most relevant notes. It only reads the
vault; it never writes to it.

What it costs:
  - each message carries up to ~800 extra tokens of notes;
  - a weak match can bring a note that has nothing to do with the message;
  - the search adds a moment before each answer;
  - those notes go to your model provider together with your message.

You can turn it off at any time with: kb hermes-memory off
"""


def config_file() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "keybrain" / "hermes-memory"


def read_config() -> dict:
    values: dict = {}
    try:
        text = config_file().read_text(encoding="utf-8")
    except OSError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            key, value = line.split("=", 1)
            values[key.strip().lower()] = value.strip()
        else:
            values["enabled"] = line
    return values


def write_config(values: dict) -> None:
    path = config_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# KeyBrain memory for Hermes. Change it with: kb hermes-memory on|off"]
    lines += [f"{key}={value}" for key, value in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def hermes_home() -> Path:
    return Path(os.environ.get("HERMES_HOME") or str(Path.home() / ".hermes")).expanduser()


def vault_dir() -> Path:
    env = os.environ.get("KB_VAULT")
    return Path(env).expanduser() if env else Path(__file__).resolve().parent.parent


def plugin_source() -> Path:
    return vault_dir() / "setup" / "integrations" / "hermes" / "memory-provider" / NAME


def plugin_target() -> Path:
    return hermes_home() / "plugins" / NAME


def is_ours(plugin_dir: Path) -> bool:
    try:
        return "KeyBrainMemoryProvider" in (plugin_dir / "__init__.py").read_text(encoding="utf-8")
    except OSError:
        return False


def current_provider() -> Optional[str]:
    """memory.provider from Hermes' config.yaml; "" when unset, None without a config file."""
    try:
        lines = (hermes_home() / "config.yaml").read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    in_memory = False
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line[0].isspace():
            in_memory = line.split("#", 1)[0].strip() == "memory:"
            continue
        if in_memory:
            stripped = line.strip()
            if stripped.startswith("provider:"):
                value = stripped[len("provider:"):].split("#", 1)[0].strip()
                return value.strip("'\"")
    return ""


def is_external(provider: Optional[str]) -> bool:
    return bool(provider) and provider.strip().lower() not in CORE_PROVIDERS


def switch_state(config: dict) -> tuple[bool, str]:
    env = os.environ.get("KB_HERMES_MEMORY")
    if env is not None:
        return env.strip().lower() in ON_WORDS, "KB_HERMES_MEMORY"
    if "enabled" in config:
        return config["enabled"].strip().lower() in ON_WORDS, str(config_file())
    return False, "default"


def set_hermes_provider(value: str) -> bool:
    """Run `hermes config set memory.provider <value>`; False if it could not run."""
    hermes = shutil.which("hermes")
    if not hermes:
        return False
    try:
        done = subprocess.run([hermes, "config", "set", "memory.provider", value],
                              capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0


def install_plugin() -> bool:
    """Copy the provider into Hermes' plugin folder when it is missing or older."""
    source, target = plugin_source(), plugin_target()
    if not (source / "__init__.py").is_file():
        print(f"kb: provider files not found in {source}. Run: kb update", file=sys.stderr)
        return False
    if target.exists() and not is_ours(target):
        print(f"kb: {target} exists and is not KeyBrain's; leaving it alone.", file=sys.stderr)
        return False
    target.mkdir(parents=True, exist_ok=True)
    for item in source.iterdir():
        if item.is_file():
            shutil.copy2(item, target / item.name)
    return True


def ask(question: str) -> bool:
    try:
        answer = input(question)
    except EOFError:
        return False
    return answer.strip().lower() in {"y", "yes", "s", "si", "sí"}


def cmd_status() -> int:
    config = read_config()
    on, source = switch_state(config)
    provider = current_provider()
    installed = is_ours(plugin_target())
    print(f"KeyBrain switch:  {'on' if on else 'off'} ({source})")
    if provider is None:
        print(f"Hermes provider:  no config at {hermes_home() / 'config.yaml'}")
    else:
        print(f"Hermes provider:  {provider or 'built-in'}")
    print(f"Provider files:   {'installed' if installed else 'not installed'} ({plugin_target()})")
    active = on and installed and provider == NAME
    print(f"Active in Hermes: {'yes' if active else 'no'}")
    if not active:
        print("Turn it on with: kb hermes-memory on")
    return 0


def cmd_on(assume_yes: bool, replace: bool) -> int:
    provider = current_provider()
    print(EXPLANATION)
    other = provider if is_external(provider) and provider != NAME else ""
    if other:
        print(f"Hermes now uses '{other}' as its memory provider. Hermes allows only one,")
        print("so KeyBrain would replace it until you run kb hermes-memory off.\n")
    if assume_yes:
        if other and not replace:
            print(f"Nothing changed: '{other}' is in use. Add --replace to replace it.")
            return 1
    elif not sys.stdin.isatty():
        print("Nothing changed. Run it in a terminal to answer, or add --yes.")
        return 1
    elif not ask("Turn on KeyBrain memory for Hermes? [y/N]: "):
        print("Nothing changed. It stays off.")
        return 0

    if not install_plugin():
        return 1
    config = read_config()
    previous = config.get("previous_provider", "") if provider == NAME else (provider or "")
    config.update({"enabled": "on", "vault": str(vault_dir()), "previous_provider": previous})
    for key, env in (("venv", "KB_VENV"), ("chromadb", "KB_CHROMADB")):
        if os.environ.get(env):
            config[key] = os.environ[env]
    write_config(config)

    if provider != NAME and not set_hermes_provider(NAME):
        print("KeyBrain's switch is on, but Hermes' setting could not be changed here.")
        print("Run this to finish:  hermes config set memory.provider keybrain")
        return 1
    env = os.environ.get("KB_HERMES_MEMORY")
    if env is not None and env.strip().lower() not in ON_WORDS:
        print(f"Note: KB_HERMES_MEMORY={env} is set in this shell and keeps it off.")
    print("On. Start a new Hermes session (or restart the gateway) to use it.")
    return 0


def cmd_off() -> int:
    config = read_config()
    previous = config.get("previous_provider", "")
    config["enabled"] = "off"
    write_config(config)
    if current_provider() == NAME:
        restore = previous if is_external(previous) else "builtin"
        if not set_hermes_provider(restore):
            print("KeyBrain's switch is off. To give Hermes back its memory, run:")
            print(f"  hermes config set memory.provider {restore}")
            return 1
        print(f"Off. Hermes memory provider is back to: {restore}")
    else:
        print("Off.")
    return 0


def main(argv: list) -> int:
    args = [a for a in argv if not a.startswith("-")]
    flags = {a for a in argv if a.startswith("-")}
    if flags & {"-h", "--help"}:
        print(__doc__.strip())
        return 0
    command = args[0] if args else "status"
    unknown = flags - {"--yes", "-y", "--replace"}
    if unknown or command not in {"status", "on", "off"} or len(args) > 1:
        print("Usage: kb hermes-memory [status | on [--yes] [--replace] | off]", file=sys.stderr)
        return 2
    if command == "on":
        return cmd_on(bool(flags & {"--yes", "-y"}), "--replace" in flags)
    if command == "off":
        return cmd_off()
    return cmd_status()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
