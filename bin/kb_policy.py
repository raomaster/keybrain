#!/usr/bin/env python3
"""Team rules kept in the vault: which models may read its notes.

A team that shares one vault (in a git repo or a shared drive) can agree on
where its notes may go. The rules live in .keybrain/policy, next to the vault's
id, one KEY=value per line, so everyone who has the vault has the same rules:

  local_only=true                  only models on this computer (Ollama,
                                   LM Studio, llama.cpp) may file or answer
  allowed_models=ollama/*,...      only these models (shell-style patterns)
  denied_models=openai/*,...       never these models; this wins over allowed
  review=true                      every filed note waits for kb review

Lines starting with # are comments. A model is named as provider/model, the
way OpenCode names it; Claude Code's models count as anthropic/<model>.

The inbox processor (bin/process-inbox.sh) and kb ask check these rules before
they send notes to a model, and stop with the fix when the model is not
allowed. kb status shows them. This follows Claude Code's availableModels and
deniedModels settings, where a denied model wins.

The rules are an agreement, not a lock: anyone who can edit the vault can edit
them. A company that has to enforce them uses its agents' managed settings.

  kb policy                show the rules (--json for scripts)
  kb policy set KEY=value  add or change a rule
  kb policy unset KEY      remove a rule
  kb policy check ...      used by the processor and kb ask; exit 3 = refused

Standard library only.
"""
import argparse
import fnmatch
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_paths  # noqa: E402

KEYS = ("local_only", "allowed_models", "denied_models", "review")
LISTS = ("allowed_models", "denied_models")
TRUE = ("true", "1", "yes", "on")
FALSE = ("false", "0", "no", "off", "")
REFUSED = 3


def policy_file(vault) -> Path:
    return Path(vault) / ".keybrain" / "policy"


def _patterns(value: str) -> list:
    return [p.strip() for p in value.split(",") if p.strip()]


def load(vault) -> dict:
    """The vault's rules. A missing file means no rules."""
    path = policy_file(vault)
    rules = {"exists": False, "path": str(path), "local_only": False,
             "allowed_models": [], "denied_models": [], "review": None,
             "warnings": []}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return rules
    rules["exists"] = True
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            rules["warnings"].append(f"line {number} is not KEY=value: {line}")
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        key = key.lower()
        if key not in KEYS:
            rules["warnings"].append(f"line {number}: unknown rule {key}")
            continue
        if key in LISTS:
            rules[key] = _patterns(value)
        elif value.lower() in TRUE:
            rules[key] = True
        elif value.lower() in FALSE:
            rules[key] = False
        else:
            rules["warnings"].append(f"line {number}: {key} must be true or false, not {value}")
    return rules


def model_id(agent: str, model: str) -> str:
    """The name a rule matches: provider/model, or anthropic/<model> for Claude Code."""
    agent = (agent or "opencode").strip().lower()
    model = (model or "").strip()
    if agent == "claude":
        return "anthropic/" + (model or "default")
    return model or "default"


def is_local(agent: str, model: str) -> bool:
    if (agent or "").strip().lower() == "claude":
        return False
    model = (model or "").strip()
    provider = model.split("/", 1)[0].lower() if "/" in model else ""
    return provider in kb_paths.LOCAL_PROVIDERS


def check(vault, agent: str, model: str):
    """(allowed, reason). reason says which rule refused the model."""
    rules = load(vault)
    if not rules["exists"]:
        return True, ""
    name = model_id(agent, model)
    if any(fnmatch.fnmatchcase(name, p) for p in rules["denied_models"]):
        return False, f"{name} matches denied_models in {rules['path']}"
    if rules["allowed_models"] and not any(
            fnmatch.fnmatchcase(name, p) for p in rules["allowed_models"]):
        return False, (f"{name} is not in allowed_models "
                       f"({', '.join(rules['allowed_models'])}) in {rules['path']}")
    if rules["local_only"] and not is_local(agent, model):
        if name in ("default", "anthropic/default") and agent != "claude":
            why = "no model is set, and the agent's default may not run on this computer"
        else:
            why = f"{name} does not run on this computer"
        return False, f"local_only is on in {rules['path']}, and {why}"
    return True, ""


def settings_for(use: str):
    """(agent, model) that the processor or kb ask would use, read the way they read them."""
    if use == "process":
        # process-inbox.sh reads only the environment.
        return (os.environ.get("KB_PROCESS_AGENT") or "opencode",
                os.environ.get("KB_PROCESS_MODEL") or "")
    agent = (kb_paths.setting("KB_ASK_AGENT") or kb_paths.setting("KB_PROCESS_AGENT")
             or "opencode")
    model = kb_paths.setting("KB_ASK_MODEL") or kb_paths.setting("KB_PROCESS_MODEL") or ""
    return agent, model


def fix_hint(use: str) -> str:
    var = "KB_PROCESS_MODEL" if use == "process" else "KB_ASK_MODEL"
    return (f"Fix: set {var} to a model the rules allow (see them with: kb policy), "
            "or change the rules with kb policy set.")


def write_rule(vault, key: str, value):
    """Set key to value (None removes it), keeping comments and other lines."""
    path = policy_file(vault)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = ["# KeyBrain team rules. See: kb policy --help"]
    out, done = [], False
    for line in lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#") \
                and stripped.split("=", 1)[0].strip().lower() == key:
            if value is not None and not done:
                out.append(f"{key}={value}")
                done = True
            continue
        out.append(line)
    if value is not None and not done:
        out.append(f"{key}={value}")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".policy-")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")
    os.replace(tmp, path)


def share_in_git(vault) -> bool:
    """When the vault is a git repo whose .gitignore leaves the rules out (vaults
    made before 0.8.0 ignore all of .keybrain/), add the line that shares them.
    True when it added the line."""
    vault = Path(vault)
    if not (vault / ".git").exists():
        return False
    try:
        ignored = subprocess.run(["git", "-C", str(vault), "check-ignore", "-q", ".keybrain/policy"],
                                 capture_output=True).returncode == 0
    except OSError:
        return False
    if not ignored:
        return False
    gitignore = vault / ".gitignore"
    try:
        text = gitignore.read_text(encoding="utf-8")
    except OSError:
        text = ""
    if text and not text.endswith("\n"):
        text += "\n"
    gitignore.write_text(text + "# Team rules (kb policy), shared with everyone who has the vault.\n"
                         "!.keybrain/policy\n", encoding="utf-8")
    return True


def vault_path() -> Path:
    return Path(os.environ.get("KB_VAULT") or Path.home() / "Knowledge")


def show(rules: dict, as_json: bool) -> int:
    if as_json:
        print(json.dumps({k: rules[k] for k in ("exists", "path", "local_only",
                                                "allowed_models", "denied_models",
                                                "review", "warnings")}, indent=2))
        return 0
    if not rules["exists"]:
        print("This vault has no rules: every model you set up may file and answer.")
        print("Add one with, for example: kb policy set local_only=true")
        return 0
    print(f"Rules in {rules['path']}:")
    print(f"  local_only:     {'yes' if rules['local_only'] else 'no'}")
    print(f"  allowed_models: {', '.join(rules['allowed_models']) or 'any'}")
    print(f"  denied_models:  {', '.join(rules['denied_models']) or 'none'}")
    print(f"  review:         {'yes' if rules['review'] else 'no'}")
    for warning in rules["warnings"]:
        print(f"  ignored: {warning}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="kb policy", description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true", help="print the rules as JSON")
    sub = parser.add_subparsers(dest="command")
    set_p = sub.add_parser("set", help="add or change a rule: KEY=value")
    set_p.add_argument("rule")
    unset_p = sub.add_parser("unset", help="remove a rule")
    unset_p.add_argument("key")
    check_p = sub.add_parser("check", help="exit 0 when the model is allowed, 3 when not")
    check_p.add_argument("--for", dest="use", choices=("process", "ask"), default=None)
    check_p.add_argument("--agent", default=None)
    check_p.add_argument("--model", default=None)
    args = parser.parse_args(argv)
    vault = vault_path()

    if args.command == "set":
        if "=" not in args.rule:
            print("kb policy: write the rule as KEY=value, for example local_only=true", file=sys.stderr)
            return 2
        key, value = (part.strip() for part in args.rule.split("=", 1))
        key = key.lower()
        if key not in KEYS:
            print(f"kb policy: unknown rule {key}. Rules: {', '.join(KEYS)}", file=sys.stderr)
            return 2
        if key in LISTS:
            value = ",".join(_patterns(value))
        elif value.lower() in TRUE:
            value = "true"
        elif value.lower() in FALSE:
            value = "false"
        else:
            print(f"kb policy: {key} takes true or false", file=sys.stderr)
            return 2
        write_rule(vault, key, value)
        print(f"Saved {key}={value} in {policy_file(vault)}")
        if share_in_git(vault):
            print("Added !.keybrain/policy to the vault's .gitignore, so git shares the rules too.")
        print("Everyone who has this vault gets the rule. It is an agreement, not a lock.")
        return 0
    if args.command == "unset":
        key = args.key.strip().lower()
        if key not in KEYS:
            print(f"kb policy: unknown rule {key}. Rules: {', '.join(KEYS)}", file=sys.stderr)
            return 2
        if policy_file(vault).exists():
            write_rule(vault, key, None)
        print(f"Removed {key}")
        return 0
    if args.command == "check":
        agent, model = settings_for(args.use or "ask")
        if args.agent is not None:
            agent = args.agent
        if args.model is not None:
            model = args.model
        ok, reason = check(vault, agent, model)
        if ok:
            return 0
        print(f"kb: the vault's rules don't allow this model: {reason}.", file=sys.stderr)
        print(fix_hint(args.use or "ask"), file=sys.stderr)
        return REFUSED
    return show(load(vault), args.json)


if __name__ == "__main__":
    sys.exit(main())
