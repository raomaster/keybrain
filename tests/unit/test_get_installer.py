"""setup/get.sh: the one-line installer downloads a release, checks its
SHA256SUMS and only then runs that release's setup/install.sh."""
import hashlib
import json
import os
import subprocess
import tarfile
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent.parent
GET = REPO_ROOT / "setup" / "get.sh"

FAKE_INSTALL = """#!/usr/bin/env bash
# Records how it was called instead of installing anything.
out="$KB_TEST_RECORD"
printf '%s\\n' "$@" > "$out.args"
if [ -t 0 ]; then echo tty > "$out.stdin"; else head -c 200 > "$out.stdin" || true; fi
"""


def make_release(tmp_path, version="0.9.0", tamper=False, with_sums=True):
    """A fake GitHub release served from file:// URLs."""
    api = tmp_path / "api"
    (api / "releases" / "tags").mkdir(parents=True)
    dl = tmp_path / "dl"
    dl.mkdir()
    src = tmp_path / "build" / f"keybrain-{version}"
    (src / "setup").mkdir(parents=True)
    (src / "bin").mkdir()
    (src / "bin" / "kb").write_text("#!/bin/sh\n")
    (src / "setup" / "install.sh").write_text(FAKE_INSTALL)
    package = dl / f"keybrain-{version}.tar.gz"
    with tarfile.open(package, "w:gz") as tar:
        tar.add(src, arcname=f"keybrain-{version}")
    digest = hashlib.sha256(package.read_bytes()).hexdigest()
    if tamper:
        digest = "0" * 64
    assets = [{"name": package.name, "browser_download_url": package.as_uri()}]
    if with_sums:
        sums = dl / "SHA256SUMS"
        sums.write_text(f"{digest}  {package.name}\n")
        assets.append({"name": "SHA256SUMS", "browser_download_url": sums.as_uri()})
    release = json.dumps({"tag_name": f"v{version}", "assets": assets}, indent=2)
    (api / "releases" / "latest").write_text(release)
    (api / "releases" / "tags" / f"v{version}").write_text(release)
    return api


def run_get(tmp_path, api, args, stdin_text=None, tty=None):
    env = os.environ.copy()
    env["KB_GET_API_BASE"] = api.as_uri()
    env["KB_TEST_RECORD"] = str(tmp_path / "record")
    env["KB_GET_TTY"] = str(tty) if tty else str(tmp_path / "no-such-tty")
    env.pop("KEYBRAIN_VERSION", None)
    return subprocess.run(
        ["bash", str(GET)] + args,
        input=stdin_text if stdin_text is not None else "",
        capture_output=True, text=True, env=env,
    )


def recorded(tmp_path, kind):
    path = tmp_path / f"record.{kind}"
    return path.read_text() if path.exists() else None


def test_yes_installs_without_questions(tmp_path):
    api = make_release(tmp_path)
    result = run_get(tmp_path, api, ["-y"])
    assert result.returncode == 0, result.stderr
    assert "Checksum verified" in result.stdout
    assert recorded(tmp_path, "args").split() == ["--non-interactive"]


def test_other_options_reach_install_sh(tmp_path):
    api = make_release(tmp_path)
    result = run_get(tmp_path, api, ["--yes", "--vault-path", "/tmp/My Notes", "--skip-obsidian"])
    assert result.returncode == 0, result.stderr
    assert recorded(tmp_path, "args").splitlines() == [
        "--vault-path", "/tmp/My Notes", "--skip-obsidian", "--non-interactive",
    ]


def test_wrong_checksum_runs_nothing(tmp_path):
    api = make_release(tmp_path, tamper=True)
    result = run_get(tmp_path, api, ["-y"])
    assert result.returncode != 0
    assert "doesn't match the checksum" in result.stderr
    assert "Nothing was installed" in result.stderr
    assert recorded(tmp_path, "args") is None


def test_release_without_checksums_is_refused(tmp_path):
    api = make_release(tmp_path, with_sums=False)
    result = run_get(tmp_path, api, ["-y"])
    assert result.returncode != 0
    assert "no checked package" in result.stderr
    assert recorded(tmp_path, "args") is None


def test_piped_without_terminal_asks_for_yes(tmp_path):
    api = make_release(tmp_path)
    result = run_get(tmp_path, api, [], stdin_text="script text")
    assert result.returncode != 0
    assert "-y" in result.stderr
    assert recorded(tmp_path, "args") is None


def test_piped_questions_are_read_from_the_terminal(tmp_path):
    """With stdin taken by the piped script, answers come from the terminal."""
    api = make_release(tmp_path)
    fake_tty = tmp_path / "tty"
    fake_tty.write_text("/home/me/Knowledge\n1\n")
    result = run_get(tmp_path, api, [], stdin_text="script text", tty=fake_tty)
    assert result.returncode == 0, result.stderr
    assert recorded(tmp_path, "args").strip() == ""
    assert recorded(tmp_path, "stdin").startswith("/home/me/Knowledge")


def test_version_pins_a_release(tmp_path):
    api = make_release(tmp_path, version="0.7.1")
    (api / "releases" / "latest").unlink()
    result = run_get(tmp_path, api, ["-y", "--version", "0.7.1"])
    assert result.returncode == 0, result.stderr
    assert "v0.7.1" in result.stdout


def test_unknown_version_says_where_the_list_is(tmp_path):
    api = make_release(tmp_path)
    result = run_get(tmp_path, api, ["-y", "--version", "9.9.9"])
    assert result.returncode != 0
    assert "github.com/raomaster/keybrain/releases" in result.stderr


def test_only_github_downloads_are_trusted(tmp_path):
    """Without a mirror set, a release that points elsewhere is refused."""
    api = make_release(tmp_path)
    env = os.environ.copy()
    env.pop("KB_GET_API_BASE", None)
    script = (
        f'source <(sed "s/^main \\"\\$@\\"$//" "{GET}"); '
        'asset_url "$(cat "$1")" keybrain-0.9.0.tar.gz raomaster/keybrain'
    )
    result = subprocess.run(
        ["bash", "-c", script, "x", str(api / "releases" / "latest")],
        capture_output=True, text=True, env=env,
    )
    assert result.stdout.strip() == ""
