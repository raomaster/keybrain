"""Keep every test away from this computer's real KeyBrain state and config.

Scripts keep backups, logs and copies of inbox files in a state folder outside
the vault (bin/kb-lib.sh) and read ~/.config/keybrain/config. Each test gets
its own empty ones, and a crontab file instead of the real crontab.
"""
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolated_keybrain_state(tmp_path, monkeypatch):
    base = tmp_path / "_kbstate"
    monkeypatch.setenv("KB_STATE_HOME", str(base / "state"))
    monkeypatch.setenv("XDG_DATA_HOME", str(base / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(base / "config"))
    monkeypatch.setenv("KB_CRONTAB_FILE", str(base / "crontab"))
    monkeypatch.delenv("KB_VENV", raising=False)
    monkeypatch.delenv("KB_CHROMADB", raising=False)


def state_dir(vault):
    """The state folder of a test vault, from the id kept in .keybrain/id.

    Tests that start scripts without the KB_ variables use XDG_DATA_HOME, so
    both places are looked at."""
    import os
    vault_id = (Path(vault) / ".keybrain" / "id").read_text().split()[0]
    roots = [os.environ.get("KB_STATE_HOME"), str(Path(os.environ["XDG_DATA_HOME"]) / "keybrain")]
    for root in filter(None, roots):
        found = Path(root) / "vaults" / vault_id
        if found.is_dir():
            return found
    raise AssertionError(f"no state folder for {vault}")


@pytest.fixture
def kb_state():
    return state_dir
