"""kb update checks release packages against SHA256SUMS when a release has them."""
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent


def make_vault(path, version="0.5.1"):
    (path / "bin").mkdir(parents=True)
    (path / "wiki").mkdir()
    (path / "VERSION").write_text(version + "\n")
    (path / "CLAUDE.md").write_text("old rules\n")
    (path / "bin" / "kb").write_text("old kb\n")
    (path / "wiki" / "nota.md").write_text("mi nota\n")
    shutil.copy(REPO_ROOT / "bin/kb-update", path / "bin/kb-update")
    return path


def build_tarball(tmp_path, tag, out, rules="new rules\n"):
    src = tmp_path / "build" / out.stem / f"keybrain-{tag.lstrip('v')}"
    (src / "bin").mkdir(parents=True)
    (src / "bin" / "kb").write_text("new kb\n")
    (src / "CLAUDE.md").write_text(rules)
    shutil.copy(REPO_ROOT / "bin/kb-update", src / "bin" / "kb-update")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz") as t:
        t.add(src, arcname=src.name)
    return out


def make_release(tmp_path, tag="v0.6.0", assets=True, sums="good", extra_assets=()):
    """Fake GitHub API, release assets and the plain tag archive, as file:// URLs.

    The tag archive says "archive rules" so a test can tell which file was used.
    """
    version = tag.lstrip("v")
    api = tmp_path / "api"
    (api / "releases").mkdir(parents=True)
    archive = tmp_path / "archive"
    build_tarball(tmp_path, tag, archive / f"{tag}.tar.gz", rules="archive rules\n")
    release = {"tag_name": tag, "assets": []}
    if assets:
        dl = tmp_path / "download"
        package = build_tarball(tmp_path, tag, dl / f"keybrain-{version}.tar.gz")
        digest = hashlib.sha256(package.read_bytes()).hexdigest()
        if sums == "bad":
            digest = "0" * 64
        listed = f"keybrain-{version}.tar.gz" if sums != "missing" else "other.tar.gz"
        (dl / "SHA256SUMS").write_text(f"{digest}  {listed}\n")
        for name in (package.name, "SHA256SUMS", *extra_assets):
            release["assets"].append(
                {"name": name, "browser_download_url": f"file://{dl / name}"})
    (api / "releases" / "latest").write_text(json.dumps(release, indent=2))
    return api, archive


def run_update(vault, api, archive, extra_env=None, path=None):
    env = os.environ.copy()
    env.update({
        "KB_VAULT": str(vault),
        "KB_UPDATE_API_BASE": f"file://{api}",
        "KB_UPDATE_ARCHIVE_BASE": f"file://{archive}",
        "KB_UPDATE_SKILLS": "false",
    })
    if path is not None:
        env["PATH"] = path
    env.update(extra_env or {})
    return subprocess.run(["bash", str(vault / "bin/kb-update"), "--yes"],
                          capture_output=True, text=True, env=env)


def assert_unchanged(vault):
    assert (vault / "VERSION").read_text().strip() == "0.5.1"
    assert (vault / "CLAUDE.md").read_text() == "old rules\n"
    assert (vault / "wiki" / "nota.md").read_text() == "mi nota\n"
    assert not (vault / "logs" / "update-backup").exists()


def test_matching_checksum_updates_from_the_release_package(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path)
    r = run_update(vault, api, archive)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Checksum verified" in r.stdout
    assert (vault / "VERSION").read_text().strip() == "0.6.0"
    assert (vault / "CLAUDE.md").read_text() == "new rules\n"
    assert (vault / "wiki" / "nota.md").read_text() == "mi nota\n"


def test_checksum_mismatch_changes_nothing(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path, sums="bad")
    r = run_update(vault, api, archive)
    assert r.returncode == 1
    assert "doesn't match its published checksum" in r.stdout
    assert_unchanged(vault)


def test_package_missing_from_sha256sums_changes_nothing(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path, sums="missing")
    r = run_update(vault, api, archive)
    assert r.returncode == 1
    assert "doesn't list" in r.stdout
    assert_unchanged(vault)


def test_release_without_checksums_updates_as_before(tmp_path):
    """0.5.0 and 0.5.1 have no assets: same behaviour as older updaters."""
    vault = make_vault(tmp_path / "Knowledge", version="0.5.0")
    api, archive = make_release(tmp_path, tag="v0.5.1", assets=False)
    r = run_update(vault, api, archive)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "no published checksums" in r.stdout
    assert (vault / "VERSION").read_text().strip() == "0.5.1"
    assert (vault / "CLAUDE.md").read_text() == "archive rules\n"


def test_require_checksum_refuses_release_without_them(tmp_path):
    vault = make_vault(tmp_path / "Knowledge", version="0.5.0")
    api, archive = make_release(tmp_path, tag="v0.5.1", assets=False)
    r = run_update(vault, api, archive, {"KB_UPDATE_REQUIRE_CHECKSUM": "true"})
    assert r.returncode == 1
    assert (vault / "VERSION").read_text().strip() == "0.5.0"
    assert (vault / "CLAUDE.md").read_text() == "old rules\n"


def test_download_failure_of_an_advertised_asset_changes_nothing(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path)
    (tmp_path / "download" / "SHA256SUMS").unlink()
    r = run_update(vault, api, archive)
    assert r.returncode == 1
    assert "or its checksums" in r.stdout
    assert_unchanged(vault)


def test_require_attestation_without_gh_changes_nothing(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path)
    r = run_update(vault, api, archive, {"KB_UPDATE_REQUIRE_ATTESTATION": "true",
                                         "KB_UPDATE_GH": str(tmp_path / "no-such-gh")})
    assert r.returncode == 1
    assert "needs the GitHub CLI" in r.stdout
    assert_unchanged(vault)


def test_require_attestation_uses_gh_verify(tmp_path):
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path)
    bindir = tmp_path / "fakebin"
    bindir.mkdir()
    log = tmp_path / "gh.log"
    (bindir / "gh").write_text(f'#!/bin/sh\necho "$@" > "{log}"\nexit "${{FAKE_GH_EXIT:-0}}"\n')
    (bindir / "gh").chmod(0o755)
    path = f"{bindir}{os.pathsep}{os.environ['PATH']}"
    r = run_update(vault, api, archive,
                   {"KB_UPDATE_REQUIRE_ATTESTATION": "true", "FAKE_GH_EXIT": "1"}, path=path)
    assert r.returncode == 1
    assert "could not confirm" in r.stdout
    assert_unchanged(vault)
    assert log.read_text().startswith("attestation verify ")
    assert "--repo raomaster/keybrain" in log.read_text()
    r = run_update(vault, api, archive, {"KB_UPDATE_REQUIRE_ATTESTATION": "true"}, path=path)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "Provenance verified" in r.stdout
    assert (vault / "CLAUDE.md").read_text() == "new rules\n"


def test_assets_outside_github_are_ignored_without_a_custom_api(tmp_path):
    """With the default API only github.com release downloads are trusted."""
    vault = make_vault(tmp_path / "Knowledge")
    api, archive = make_release(tmp_path)
    script = (vault / "bin" / "kb-update").read_text()
    # Run just the asset_url function against the fake release JSON.
    func = script[script.index("asset_url() {"):script.index("# sha256_of")]
    test = (f'REPO=raomaster/keybrain\nRELEASE_JSON=$(cat "{api}/releases/latest")\n'
            f'{func}\nunset KB_UPDATE_API_BASE\nasset_url SHA256SUMS || true\n')
    env = {k: v for k, v in os.environ.items() if k != "KB_UPDATE_API_BASE"}
    r = subprocess.run(["bash", "-c", test], capture_output=True, text=True, env=env)
    assert r.stdout.strip() == ""
    good = json.dumps({"tag_name": "v0.6.0", "assets": [{"browser_download_url":
        "https://github.com/raomaster/keybrain/releases/download/v0.6.0/SHA256SUMS"}]})
    test2 = (f"REPO=raomaster/keybrain\nRELEASE_JSON='{good}'\n{func}\n"
             "asset_url SHA256SUMS\n")
    r = subprocess.run(["bash", "-c", test2], capture_output=True, text=True, env=env)
    assert r.stdout.strip().endswith("/v0.6.0/SHA256SUMS")
