"""Windows PowerShell 5.1 reads a .ps1 without a BOM as ANSI, so UTF-8
characters such as an em dash turn into quotes and break the script.
Every .ps1 must be plain ASCII or start with a UTF-8 BOM."""
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).parent.parent.parent
SCRIPTS = sorted(p for p in REPO_ROOT.rglob("*.ps1") if ".git" not in p.parts)


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda p: str(p.relative_to(REPO_ROOT)))
def test_ps1_is_ascii_or_has_bom(script):
    data = script.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        return
    bad = [i + 1 for i, line in enumerate(data.splitlines()) if any(b > 127 for b in line)]
    assert not bad, f"{script.name}: non-ASCII on lines {bad[:10]}; use ASCII or save with a UTF-8 BOM"
