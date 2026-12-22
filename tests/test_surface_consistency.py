"""Docs, prompts and version output must match what the server really registers."""

import asyncio
import re
from importlib.metadata import version as pkg_version
from pathlib import Path

import pytest

from gimp_mcp import __version__
from gimp_mcp.main import GimpMCPServer
from gimp_mcp.tools import PORTMANTEAU_TOOLS
from gimp_mcp.tools.system import gimp_system

ROOT = Path(__file__).resolve().parent.parent
DOCS = [
    "README.md",
    "AGENTS.md",
    "CLAUDE.md",
    "llms.txt",
    "docs/TOOLS.md",
    "docs/ONBOARDING.md",
    "docs/readme/ARCHITECTURE.md",
    "docs/readme/CLI_API.md",
    "docs/readme/GIMP_INTEGRATION.md",
    "skills/gimp-expert/SKILL.md",
    "assets/prompts/system.md",
    "assets/prompts/user.md",
    "assets/prompts/examples.json",
    "mcpb/manifest.json",
    "src/gimp_mcp/prompts.py",
]


@pytest.fixture(scope="module")
def registered() -> set[str]:
    async def names() -> set[str]:
        server = GimpMCPServer()
        assert await server.initialize()
        return {tool.name for tool in await server.mcp.list_tools()}

    return asyncio.run(names())


def test_metadata_names_are_registered(registered):
    assert {t["name"] for t in PORTMANTEAU_TOOLS} <= registered


@pytest.mark.parametrize("doc", DOCS)
def test_docs_use_registered_names(doc, registered):
    """`gimp_file` is the Python function; clients must call `gimp_file_tool`."""
    short_names = {n.removesuffix("_tool") for n in registered if n.endswith("_tool")}
    text = (ROOT / doc).read_text(encoding="utf-8")
    stale = {w for w in re.findall(r"\bgimp_[a-z_]+\b", text) if w in short_names}
    assert not stale, f"{doc} names tools that do not exist: {sorted(stale)}"


def test_version_operation_reports_real_versions():
    data = asyncio.run(gimp_system("version"))["data"]
    assert data["server_version"] == __version__
    assert data["fastmcp_version"] == pkg_version("fastmcp")


def test_tools_operation_lists_every_portmanteau():
    data = asyncio.run(gimp_system("tools"))["data"]
    assert {t["name"] for t in data["tools"]} == {t["name"] for t in PORTMANTEAU_TOOLS}
