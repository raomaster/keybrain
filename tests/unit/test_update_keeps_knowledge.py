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


def fingerprint(vault):
    """sha256 and mode of every file outside the framework items."""
    framework = set(RELEASE_ITEMS) | {"logs", ".chromadb"}
    result = {}
    for p in sorted(vault.rglob("*")):
        rel = p.relative_to(vault)
        if rel.parts[0] in framework:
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
