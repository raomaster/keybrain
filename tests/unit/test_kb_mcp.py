"""kb mcp: KeyBrain as an MCP server over stdio.

Each test starts the real bin/kb_mcp.py with the official MCP client, the
same way Claude Code, Codex or Cursor start it, against a fake chromadb.
"""
import asyncio
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

mcp = pytest.importorskip("mcp")
from mcp import Client, StdioServerParameters  # noqa: E402

REPO_ROOT = Path(__file__).parent.parent.parent
FAKES = Path(__file__).parent / "fakes"
LONG = "This sentence makes the note long enough to be indexed by KeyBrain. "


def write(vault, rel, body, title=None):
    path = vault / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    fm = f'---\ntitle: "{title}"\n---\n\n' if title else ""
    path.write_text(fm + body)
    return path


def env_for(vault):
    env = os.environ.copy()
    env["KB_VAULT"] = str(vault)
    env["KB_CHROMADB"] = str(vault / ".chromadb")
    env["PYTHONPATH"] = str(FAKES)
    return env


def make_vault(tmp_path, index=True):
    vault = tmp_path / "Knowledge"
    (vault / "inbox").mkdir(parents=True)
    (vault / "VERSION").write_text("0.8.0\n")
    write(vault, "raw/articles/rag.md",
          "Retrieval augmented generation uses a vector database for search.\n\n" + LONG,
          title="RAG basics")
    write(vault, "wiki/concepts/vectors.md",
          "A vector database stores embeddings for similarity search.\n\n" + LONG * 40,
          title="Vector databases")
    if index:
        done = subprocess.run([sys.executable, str(REPO_ROOT / "bin" / "kb-index.py")],
                              capture_output=True, text=True, env=env_for(vault))
        assert done.returncode == 0, done.stderr
    return vault


def session(vault, *args):
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(REPO_ROOT / "bin" / "kb_mcp.py"), *args],
                                   env=env_for(vault))
    return Client(params)


def run(coro):
    return asyncio.run(coro)


async def tool_names(vault, *args):
    async with session(vault, *args) as client:
        tools = await client.list_tools()
        return {t.name: t for t in tools.tools}


async def call(vault, name, arguments, *args):
    async with session(vault, *args) as client:
        return await client.call_tool(name, arguments)


def test_lists_the_four_tools_without_kb_prefix(tmp_path):
    tools = run(tool_names(make_vault(tmp_path, index=False)))
    assert set(tools) == {"search", "read_note", "save", "status"}
    assert tools["search"].annotations.read_only_hint is True
    assert tools["read_note"].annotations.read_only_hint is True
    assert tools["status"].annotations.read_only_hint is True
    assert tools["save"].annotations.read_only_hint is False
    assert tools["save"].annotations.destructive_hint is False


def test_read_only_leaves_out_save(tmp_path):
    tools = run(tool_names(make_vault(tmp_path, index=False), "--read-only"))
    assert set(tools) == {"search", "read_note", "status"}


def test_read_only_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("KB_MCP_READ_ONLY", "1")
    tools = run(tool_names(make_vault(tmp_path, index=False)))
    assert "save" not in tools


def test_search_returns_hits_with_paths(tmp_path):
    vault = make_vault(tmp_path)
    result = run(call(vault, "search", {"query": "vector database"}))
    assert not result.is_error
    data = result.structured_content
    paths = {hit["path"] for hit in data["results"]}
    assert "wiki/concepts/vectors.md" in paths
    assert data["total_indexed"] >= 2


def test_search_keeps_to_the_token_budget(tmp_path):
    vault = make_vault(tmp_path)
    result = run(call(vault, "search", {"query": "vector database", "max_tokens": 50}))
    text = "".join(hit["text"] for hit in result.structured_content["results"])
    assert len(text) <= 50 * 4


def test_search_has_a_default_budget(tmp_path):
    vault = make_vault(tmp_path)
    result = run(call(vault, "search", {"query": "vector database", "limit": 20}))
    text = "".join(hit["text"] for hit in result.structured_content["results"])
    assert len(text) <= 1500 * 4


def test_search_without_index_says_how_to_fix(tmp_path):
    vault = make_vault(tmp_path, index=False)
    result = run(call(vault, "search", {"query": "anything"}))
    assert result.is_error
    assert "kb index" in result.content[0].text


def test_read_note_returns_content_and_title(tmp_path):
    vault = make_vault(tmp_path, index=False)
    result = run(call(vault, "read_note", {"path": "raw/articles/rag.md"}))
    data = result.structured_content
    assert data["title"] == "RAG basics"
    assert "Retrieval augmented generation" in data["content"]
    assert data["truncated"] is False


def test_read_note_cuts_long_notes(tmp_path):
    vault = make_vault(tmp_path, index=False)
    result = run(call(vault, "read_note", {"path": "wiki/concepts/vectors.md",
                                           "max_tokens": 100}))
    data = result.structured_content
    assert data["truncated"] is True
    assert data["returned_tokens"] <= 100


def test_read_note_refuses_paths_outside_the_vault(tmp_path):
    vault = make_vault(tmp_path, index=False)
    (tmp_path / "secret.md").write_text("no")
    result = run(call(vault, "read_note", {"path": "../secret.md"}))
    assert result.is_error
    assert "not inside the vault" in result.content[0].text


def test_save_writes_to_the_inbox(tmp_path):
    vault = make_vault(tmp_path, index=False)
    result = run(call(vault, "save", {"text": "https://example.com/post worth reading"}))
    assert not result.is_error
    saved = [p for p in (vault / "inbox").iterdir() if p.suffix == ".md"]
    assert len(saved) == 1
    assert saved[0].read_text().strip() == "https://example.com/post worth reading"
    assert result.structured_content["file"] == f"inbox/{saved[0].name}"


def test_save_never_overwrites(tmp_path):
    vault = make_vault(tmp_path, index=False)

    async def twice():
        async with session(vault) as client:
            await client.call_tool("save", {"text": "one"})
            await client.call_tool("save", {"text": "two"})

    run(twice())
    saved = sorted(p.read_text().strip() for p in (vault / "inbox").glob("*.md"))
    assert saved == ["one", "two"]


def test_save_refuses_empty_text(tmp_path):
    vault = make_vault(tmp_path, index=False)
    result = run(call(vault, "save", {"text": "   "}))
    assert result.is_error
    assert list((vault / "inbox").glob("*.md")) == []


def test_status_reports_the_vault(tmp_path):
    vault = make_vault(tmp_path, index=False)
    (vault / "inbox" / "x.md").write_text("pending")
    data = run(call(vault, "status", {})).structured_content
    assert data["version"] == "0.8.0"
    assert data["inbox"]["pending"] == 1
    assert data["read_only"] is False


def test_stdout_carries_only_the_protocol(tmp_path):
    """A stray print would break every agent; the server must keep stdout clean."""
    vault = make_vault(tmp_path)
    request = (json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-06-18", "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"}}}) + "\n")
    done = subprocess.run([sys.executable, str(REPO_ROOT / "bin" / "kb_mcp.py")],
                          input=request, capture_output=True, text=True,
                          env=env_for(vault), timeout=60)
    for line in done.stdout.splitlines():
        assert json.loads(line)["jsonrpc"] == "2.0"


def test_without_the_sdk_says_how_to_fix(tmp_path):
    vault = make_vault(tmp_path, index=False)
    blocker = tmp_path / "nomcp"
    blocker.mkdir()
    (blocker / "mcp.py").write_text("raise ImportError('no mcp here')\n")
    env = env_for(vault)
    env["PYTHONPATH"] = f"{blocker}{os.pathsep}{FAKES}"
    done = subprocess.run([sys.executable, str(REPO_ROOT / "bin" / "kb_mcp.py")],
                          capture_output=True, text=True, env=env, timeout=60)
    assert done.returncode != 0
    assert "kb doctor --fix" in done.stderr
    assert done.stdout == ""


def test_check_says_it_works(tmp_path):
    vault = make_vault(tmp_path, index=False)
    done = subprocess.run([sys.executable, str(REPO_ROOT / "bin" / "kb_mcp.py"), "--check"],
                          capture_output=True, text=True, env=env_for(vault), timeout=60)
    assert done.returncode == 0, done.stderr
    assert "kb mcp works" in done.stdout
    assert "search, read_note, save, status" in done.stdout
    assert "Fix: kb index" in done.stdout


def test_starts_without_a_version_file(tmp_path):
    vault = make_vault(tmp_path, index=False)
    (vault / "VERSION").unlink()
    tools = run(tool_names(vault))
    assert "search" in tools
