"""kb update must never change the user's knowledge files.

Covers the two updaters a user can run: 0.4.1's (the one that performs the
jump to 0.5.0, copied verbatim in fixtures/kb-update-0.4.1) and the current
one. Every file in the knowledge folders is fingerprinted before and after,
including nested, hidden and binary files, and must come out byte-identical.
"""
import hashlib
import os
import shutil
import stat
import subprocess
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
OLD_UPDATER = Path(__file__).parent / "fixtures" / "kb-update-0.4.1" / "kb-update"
UPDATER_051 = Path(__file__).parent / "fixtures" / "kb-update-0.5.1" / "kb-update"
KNOWLEDGE = ["raw", "wiki", "decisions", "inbox", "conversations", "memory", "output"]
RELEASE_ITEMS = ["bin", "setup", "templates", "CLAUDE.md", "README.md",
                 "INSTALL-PROMPT.md", "CONTRIBUTING.md", "CHANGELOG.md",
                 "requirements.txt", "VERSION"]


def make_vault(path):
    path.mkdir(parents=True)
    for name in KNOWLEDGE:
        (path / name).mkdir()
    (path / "wiki" / "_index.md").write_text("# Índice\n- [[nota]]\n", encoding="utf-8")
    (path / "wiki" / "tema" / "sub").mkdir(parents=True)
    (path / "wiki" / "tema" / "sub" / "nota con espacios.md").write_text("ñandú, café\n", encoding="utf-8")
    (path / "wiki" / ".oculto.md").write_text("hidden\n")
    (path / "raw" / "articulo.md").write_text("---\ntags: [a]\n---\ncuerpo\n")
    (path / "raw" / "imagen.png").write_bytes(bytes(range(256)) * 4)
    (path / "decisions" / "2026-01-01-decision.md").write_text("decidido\n")
    (path / "conversations" / "chat.md").write_text("hola\n")
    (path / "inbox" / "pendiente.md").write_text("sin procesar\n")
    (path / "inbox" / ".gitkeep").write_text("")
    (path / "memory" / "user.md").write_text("preferencias\n")
    (path / "output" / "informe.md").write_text("informe\n")
    (path / "MEMORY.md").write_text("memoria\n")
    (path / "mi-carpeta-propia").mkdir()
    (path / "mi-carpeta-propia" / "algo.txt").write_text("mío\n")
    # A 0.4.1 install: framework files plus VERSION.
    (path / "bin").mkdir()
    shutil.copy(OLD_UPDATER, path / "bin" / "kb-update")
    (path / "CLAUDE.md").write_text("old rules\n")
    (path / "VERSION").write_text("0.4.1\n")
    return path


def fingerprint(vault, skip=()):
    """sha256 and mode of every file outside the framework items.

    .keybrain/ holds only the vault id that KeyBrain creates (bin/kb-lib.sh)."""
    framework = set(RELEASE_ITEMS) | {"logs", ".chromadb", ".keybrain"}
    result = {}
    for p in sorted(vault.rglob("*")):
        rel = p.relative_to(vault)
        if rel.parts[0] in framework or any(rel.parts[:len(s)] == s for s in skip):
            continue
        if p.is_file():
            mode = stat.S_IMODE(p.stat().st_mode)
            result[str(rel)] = (hashlib.sha256(p.read_bytes()).hexdigest(), mode)
        else:
            result[str(rel)] = ("dir", None)
    return result


def make_release_tarball(tmp_path, tag="v0.5.0"):
    """This checkout packed the way GitHub packs a tag: keybrain-<version>/."""
    archive = tmp_path / "archive"
    archive.mkdir()
    out = archive / f"{tag}.tar.gz"
    prefix = f"keybrain-{tag.lstrip('v')}"
    with tarfile.open(out, "w:gz") as t:
        for item in RELEASE_ITEMS:
            src = REPO_ROOT / item
            if src.exists():
                t.add(src, arcname=f"{prefix}/{item}")
        # The real tarball also ships the repo's own example folders.
        for name in KNOWLEDGE:
            if (REPO_ROOT / name).exists():
                t.add(REPO_ROOT / name, arcname=f"{prefix}/{name}")
    return archive, out


def fake_curl(tmp_path, tag, tarball):
    """0.4.1's updater calls github.com directly; answer it from local files."""
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    script = bindir / "curl"
    script.write_text(
        "#!/usr/bin/env bash\n"
        'for a in "$@"; do url="$a"; done\n'
        'case "$url" in\n'
        f'  *releases/latest*) echo \'{{"tag_name": "{tag}"}}\' ;;\n'
        f'  *.tar.gz) cat "{tarball}" ;;\n'
        "  *) exit 22 ;;\n"
        "esac\n")
    script.chmod(0o755)
    return bindir


def test_041_updater_to_this_release_keeps_knowledge_identical(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    before = fingerprint(vault)
    tag = "v" + (REPO_ROOT / "VERSION").read_text().strip()
    _, tarball = make_release_tarball(tmp_path, tag=tag)
    bindir = fake_curl(tmp_path, tag, tarball)
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), PATH=f"{bindir}:{env['PATH']}",
               HOME=str(tmp_path / "home"), KB_UPDATE_SKILLS="false")
    r = subprocess.run(["bash", str(vault / "bin" / "kb-update")], input="y\n",
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "VERSION").read_text().strip() == (REPO_ROOT / "VERSION").read_text().strip()
    assert (vault / "bin" / "kb").exists()
    assert fingerprint(vault) == before

    # The first kb command after the jump (it refreshes the agent skills once)
    # doesn't touch knowledge either.
    env.pop("KB_UPDATE_SKILLS")
    r = subprocess.run(["bash", str(vault / "bin" / "kb"), "status"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert fingerprint(vault) == before


def test_current_updater_and_rollback_keep_knowledge_identical(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    shutil.copy(REPO_ROOT / "bin" / "kb-update", vault / "bin" / "kb-update")
    before = fingerprint(vault)
    archive, _ = make_release_tarball(tmp_path, tag="v9.9.9")
    api = tmp_path / "api"
    (api / "releases").mkdir(parents=True)
    (api / "releases" / "latest").write_text('{"tag_name": "v9.9.9"}\n')
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_UPDATE_API_BASE=f"file://{api}",
               KB_UPDATE_ARCHIVE_BASE=f"file://{archive}", KB_UPDATE_SKILLS="false",
               HOME=str(tmp_path / "home"))
    r = subprocess.run(["bash", str(vault / "bin" / "kb-update"), "--yes"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "VERSION").read_text().strip() == "9.9.9"
    assert fingerprint(vault) == before

    r = subprocess.run(["bash", str(vault / "bin" / "kb-update"), "--rollback"],
                       input="y\n", capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "VERSION").read_text().strip() == "0.4.1"
    assert fingerprint(vault) == before


def test_051_updater_moves_old_state_out_and_keeps_knowledge_identical(tmp_path, kb_state):
    """The jump from 0.5.1: its updater copies the new files, then the new
    kb-update-skills moves backups, logs and inbox copies out of the vault."""
    vault = make_vault(tmp_path / "Knowledge")
    shutil.copy(UPDATER_051, vault / "bin" / "kb-update")
    (vault / "VERSION").write_text("0.5.1\n")
    old_backup = vault / "logs" / "update-backup" / "20261201-100000"
    (old_backup / "bin").mkdir(parents=True)
    (old_backup / "VERSION").write_text("0.5.0\n")
    (old_backup / "bin" / "kb").write_text("old kb\n")
    (vault / "logs" / "skills-backup" / "20261201-100001").mkdir(parents=True)
    (vault / "logs" / "skills-backup" / "20261201-100001" / "SKILL.md").write_text("old skill\n")
    (vault / "logs" / "process.log").write_text("old log line\n")
    (vault / "logs" / "skills-version").write_text("0.5.1\n")
    copy = vault / "inbox" / ".archive" / "20261202-090000"
    copy.mkdir(parents=True)
    (copy / "copia con ñ.md").write_text("copia del inbox\n", encoding="utf-8")
    (copy / "imagen.png").write_bytes(bytes(range(256)))
    copies_before = {str(p.relative_to(copy)): p.read_bytes() for p in copy.rglob("*") if p.is_file()}
    before = fingerprint(vault, skip=[("inbox", ".archive")])

    archive, _ = make_release_tarball(tmp_path, tag="v9.9.9")
    api = tmp_path / "api"
    (api / "releases").mkdir(parents=True)
    (api / "releases" / "latest").write_text('{"tag_name": "v9.9.9"}\n')
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_UPDATE_API_BASE=f"file://{api}",
               KB_UPDATE_ARCHIVE_BASE=f"file://{archive}", HOME=str(tmp_path / "home"),
               KB_SKILLS_HOME=str(tmp_path / "home"))
    r = subprocess.run(["bash", str(vault / "bin" / "kb-update"), "--yes"],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "VERSION").read_text().strip() == "9.9.9"
    assert fingerprint(vault, skip=[("inbox", ".archive")]) == before

    # Nothing of KeyBrain's own is left in the vault.
    assert not (vault / "logs").exists()
    assert not (vault / "inbox" / ".archive").exists()
    assert sorted(p.name for p in (vault / ".keybrain").iterdir()) == ["id"]

    # And everything arrived, byte for byte, in this computer's state folder.
    state = kb_state(vault)
    moved = state / "inbox-archive" / "20261202-090000"
    assert {str(p.relative_to(moved)): p.read_bytes() for p in moved.rglob("*") if p.is_file()} == copies_before
    backups = sorted(p.name for p in (state / "update-backup").iterdir())
    assert "20261201-100000" in backups and len(backups) == 2
    assert (state / "update-backup" / "20261201-100000" / "bin" / "kb").read_text() == "old kb\n"
    assert (state / "skills-backup" / "20261201-100001" / "SKILL.md").read_text() == "old skill\n"
    assert (state / "process.log").read_text().startswith("old log line\n")
    assert "moved" in (state / "migration.log").read_text()

    # kb update --rollback finds the backup that the 0.5.1 updater just made.
    r = subprocess.run(["bash", str(vault / "bin" / "kb-update"), "--rollback"],
                       input="y\n", capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert (vault / "VERSION").read_text().strip() == "0.5.1"
    assert fingerprint(vault, skip=[("inbox", ".archive")]) == before


def test_migration_waits_while_an_inbox_run_is_working(tmp_path, kb_state):
    vault = make_vault(tmp_path / "Knowledge")
    copy = vault / "inbox" / ".archive" / "20261202-090000"
    copy.mkdir(parents=True)
    (copy / "nota.md").write_text("copia\n")
    lock = vault / "logs" / ".process-inbox.lock"
    lock.mkdir(parents=True)
    (lock / "pid").write_text(str(os.getpid()))  # a live process holds it
    before = fingerprint(vault)
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault))
    r = subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb-migrate")],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert fingerprint(vault) == before
    assert (copy / "nota.md").read_text() == "copia\n"
    assert lock.is_dir()


def test_migration_keeps_entries_it_cannot_copy(tmp_path, kb_state):
    """If the state folder can't take an entry, it stays where it was."""
    vault = make_vault(tmp_path / "Knowledge")
    backup = vault / "logs" / "update-backup" / "20261201-100000"
    backup.mkdir(parents=True)
    (backup / "VERSION").write_text("0.5.0\n")
    env = os.environ.copy()
    env.update(KB_VAULT=str(vault), KB_STATE_HOME="/proc/no-such-place")
    r = subprocess.run(["bash", str(REPO_ROOT / "bin" / "kb-migrate")],
                       capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    assert (backup / "VERSION").read_text() == "0.5.0\n"
