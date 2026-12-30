#!/usr/bin/env python3
"""Review what the inbox processor filed, before you count on it.

Off by default. Turn it on with `kb review on` (or KB_PROCESS_REVIEW=true).
Then every note the processor creates or changes in raw/, decisions/,
conversations/ or wiki/ gets `review: pending` in its frontmatter, and stays
"to review" until you look at it:

  kb review                list the notes waiting for review (--json for scripts)
  kb review ok <note>...   mark notes as reviewed (--all for every one)
  kb review on | off       turn the review step on or off on this computer
  kb review status         say whether it is on

Approving a note in Obsidian is the same as `kb review ok`: delete its
`review` property. Notes stay where the processor filed them, so links and
search work before and after the review. This follows Paperless-ngx's inbox
tag, which marks new documents until you have looked at them, instead of a
separate folder that files would have to move out of.

Used by bin/process-inbox.sh:
  kb_review.py enabled               exit 0 when the review step is on
  kb_review.py snapshot <file>       record the notes there are now
  kb_review.py mark <file>           mark the notes created or changed since

Standard library only.
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kb_paths  # noqa: E402

# Where the processor files notes (CLAUDE.md, "Untrusted content").
FILED_DIRS = ("raw", "decisions", "conversations", "wiki")
# Rewritten on every run; marking it would only add noise.
SKIP = {"wiki/_index.md", "wiki/_wikilinks.md"}
KEY = "review"
PENDING = "pending"
TRUE = ("1", "true", "yes", "on")


def vault_path() -> Path:
    return Path(os.environ.get("KB_VAULT") or Path.home() / "Knowledge").expanduser()


def enabled(vault: Path = None) -> bool:
    """On when this computer turned it on, or the vault's team rules ask for it
    (review=true in .keybrain/policy, see kb_policy.py)."""
    value = kb_paths.setting("KB_PROCESS_REVIEW", "")
    if str(value).strip().lower() in TRUE:
        return True
    try:
        import kb_policy
    except ImportError:
        return False
    return kb_policy.load(vault or vault_path()).get("review") is True


def filed_notes(vault: Path):
    for top in FILED_DIRS:
        base = vault / top
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*.md")):
            rel = path.relative_to(vault).as_posix()
            if rel in SKIP or any(part.startswith(".") for part in path.relative_to(vault).parts):
                continue
            if path.is_file():
                yield rel, path


def snapshot(vault: Path) -> dict:
    out = {}
    for rel, path in filed_notes(vault):
        try:
            st = path.stat()
        except OSError:
            continue
        out[rel] = [st.st_mtime_ns, st.st_size]
    return out


# ── frontmatter ────────────────────────────────────────────────────────────

def _split(text: str):
    """(newline, frontmatter lines or None, body) of a note."""
    nl = "\r\n" if "\r\n" in text[:200] else "\n"
    lines = text.split(nl)
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() in ("---", "..."):
                return nl, lines[1:i], nl.join(lines[i + 1:])
    return nl, None, text


def _join(nl, front, body):
    if front is None:
        return body
    return nl.join(["---", *front, "---"]) + nl + body


def _key_index(front, key=KEY):
    for i, line in enumerate(front):
        if line.split(":", 1)[0].strip() == key and ":" in line and not line.startswith((" ", "\t")):
            return i
    return None


def review_value(text: str):
    _, front, _ = _split(text)
    if front is None:
        return None
    i = _key_index(front)
    if i is None:
        return None
    return front[i].split(":", 1)[1].strip().strip("\"'") or None


def with_pending(text: str) -> str:
    nl, front, body = _split(text)
    line = f"{KEY}: {PENDING}"
    if front is None:
        return _join(nl, [line], body)
    i = _key_index(front)
    if i is None:
        front = [*front, line]
    else:
        front = [*front[:i], line, *front[i + 1:]]
    return _join(nl, front, body)


def without_review(text: str) -> str:
    nl, front, body = _split(text)
    if front is None:
        return text
    i = _key_index(front)
    if i is None:
        return text
    front = [*front[:i], *front[i + 1:]]
    if not any(f.strip() for f in front):
        return body
    return _join(nl, front, body)


def _write(path: Path, text: str):
    tmp = path.with_name(f".{path.name}.kb-tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def _read(path: Path):
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


# ── commands ───────────────────────────────────────────────────────────────

def mark(vault: Path, before: dict) -> list:
    """Mark the notes created or changed since the snapshot. Returns them."""
    marked = []
    for rel, path in filed_notes(vault):
        try:
            st = path.stat()
        except OSError:
            continue
        if before.get(rel) == [st.st_mtime_ns, st.st_size]:
            continue
        text = _read(path)
        if text is None or review_value(text) == PENDING:
            if text is not None:
                marked.append(rel)
            continue
        _write(path, with_pending(text))
        marked.append(rel)
    return marked


def _head(path: Path, size: int = 8192):
    """The start of a note: enough for its frontmatter, quick on big vaults."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(size)
    except OSError:
        return None


def is_pending(path: Path) -> bool:
    """True when the note still has review: pending (used by kb search and kb ask)."""
    text = _head(path)
    return text is not None and review_value(text) == PENDING


def pending(vault: Path) -> list:
    out = []
    for rel, path in filed_notes(vault):
        text = _head(path)
        if text is not None and review_value(text) == PENDING:
            out.append(rel)
    return sorted(out)


def resolve(vault: Path, raw: str) -> Path:
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        here = Path.cwd() / candidate
        candidate = here if here.exists() and str(here.resolve()).startswith(str(vault.resolve())) \
            else vault / candidate
    if candidate.suffix != ".md" and candidate.with_suffix(".md").exists():
        candidate = candidate.with_suffix(".md")
    resolved = candidate.resolve()
    root = vault.resolve()
    if root != resolved and root not in resolved.parents:
        raise ValueError(f"{raw} is not inside the vault ({vault})")
    if not resolved.is_file():
        raise ValueError(f"No such note: {raw}")
    return resolved


def approve(vault: Path, notes) -> list:
    done = []
    for path in notes:
        text = _read(path)
        if text is None or review_value(text) is None:
            continue
        _write(path, without_review(text))
        done.append(path.resolve().relative_to(vault.resolve()).as_posix())
    return done


def set_enabled(on: bool) -> Path:
    """Save KB_PROCESS_REVIEW in this computer's config file, keeping the rest."""
    return kb_paths.config_set("KB_PROCESS_REVIEW", "true" if on else "false")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="kb review", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd")
    p_list = sub.add_parser("list", help="notes waiting for review")
    p_list.add_argument("--json", action="store_true")
    p_ok = sub.add_parser("ok", help="mark notes as reviewed")
    p_ok.add_argument("notes", nargs="*")
    p_ok.add_argument("--all", action="store_true")
    sub.add_parser("on")
    sub.add_parser("off")
    p_status = sub.add_parser("status")
    p_status.add_argument("--json", action="store_true")
    p_status.add_argument("--brief", action="store_true",
                          help="one line for kb status, nothing when review is off and no note waits")
    sub.add_parser("enabled")
    p_snap = sub.add_parser("snapshot")
    p_snap.add_argument("file")
    p_mark = sub.add_parser("mark")
    p_mark.add_argument("file")
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] == "--json":
        argv = ["list", *argv]
    args = parser.parse_args(argv)
    vault = vault_path()

    if args.cmd == "enabled":
        return 0 if enabled(vault) else 1

    if args.cmd == "snapshot":
        Path(args.file).write_text(json.dumps(snapshot(vault)), encoding="utf-8")
        return 0

    if args.cmd == "mark":
        try:
            before = json.loads(Path(args.file).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print("Review: no snapshot from before the run, so nothing was marked.")
            return 1
        marked = mark(vault, before)
        if marked:
            print(f"Review: {len(marked)} note(s) wait for your review (kb review):")
            for rel in marked:
                print(f"  {rel}")
        return 0

    if args.cmd in ("on", "off"):
        path = set_enabled(args.cmd == "on")
        if args.cmd == "on":
            print("Review is on: notes the inbox processor files get 'review: pending' until you approve them.")
            print("See them with: kb review   Approve with: kb review ok <note>  (or delete the review property in Obsidian)")
        else:
            print("Review is off: filed notes are not marked. Notes already marked keep their mark until you approve them.")
        print(f"Saved in {path}")
        if args.cmd == "off" and enabled(vault):
            print("This vault's team rules still turn review on (review=true, see: kb policy).")
        return 0

    if args.cmd == "status":
        on = enabled(vault)
        waiting = pending(vault)
        if args.json:
            print(json.dumps({"enabled": on, "pending": len(waiting)}))
        elif args.brief:
            if on or waiting:
                print(f"Review: {len(waiting)} filed note(s) wait for your review"
                      + (" (kb review)" if waiting else "") + ("" if on else "; review is off"))
        else:
            print(f"Review: {'on' if on else 'off'}, {len(waiting)} note(s) waiting.")
            if not on:
                print("Turn it on with: kb review on")
        return 0

    if args.cmd == "ok":
        if args.all:
            paths = [vault / rel for rel in pending(vault)]
        elif args.notes:
            paths = []
            for raw in args.notes:
                try:
                    paths.append(resolve(vault, raw))
                except ValueError as exc:
                    print(f"ERROR: {exc}", file=sys.stderr)
                    return 1
        else:
            print("Name the notes to approve, or use --all. See them with: kb review", file=sys.stderr)
            return 1
        done = approve(vault, paths)
        print(f"Reviewed {len(done)} note(s).")
        for rel in done:
            print(f"  {rel}")
        return 0

    # list
    waiting = pending(vault)
    if args.json:
        print(json.dumps({"enabled": enabled(vault), "pending": waiting}))
        return 0
    if not waiting:
        print("No notes wait for review." + ("" if enabled(vault) else " Review is off; turn it on with: kb review on"))
        return 0
    print(f"{len(waiting)} note(s) wait for your review:")
    for rel in waiting:
        print(f"  {rel}")
    print("Approve with: kb review ok <note>   or all of them: kb review ok --all")
    return 0


if __name__ == "__main__":
    sys.exit(main())
