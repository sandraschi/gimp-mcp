"""Installing the bridge plug-in into a GIMP profile, without GIMP."""

import asyncio
import sys

import pytest

from gimp_mcp import bridge_install
from gimp_mcp.tools.bridge_tools import gimp_bridge


@pytest.fixture
def home(tmp_path, monkeypatch):
    """An empty user profile and a made-up GIMP program folder."""
    monkeypatch.delenv("GIMP3_DIRECTORY", raising=False)
    monkeypatch.setattr(bridge_install, "config_root", lambda: tmp_path / "GIMP")
    monkeypatch.setattr(bridge_install, "find_gimp", lambda: None)
    return tmp_path


def set_gimp(home, monkeypatch, *programs):
    folder = home / "bin"
    folder.mkdir()
    for name in programs:
        (folder / name).touch()
    monkeypatch.setattr(bridge_install, "find_gimp", lambda: str(folder / programs[0]))


def plugin(home, version):
    return home / "GIMP" / version / "plug-ins" / "gimp_mcp_bridge" / "gimp_mcp_bridge.py"


def test_installs_for_the_installed_version_only(home, monkeypatch):
    # The case that start.ps1 got wrong: a leftover 3.0 profile next to GIMP 3.2
    set_gimp(home, monkeypatch, "gimp-3.exe", "gimp-3.2.exe", "gimp-console-3.2.exe", "gimp-script-fu-interpreter-3.0.exe")
    (home / "GIMP" / "3.0" / "plug-ins").mkdir(parents=True)
    result = bridge_install.install()
    assert result["success"] and result["changed"] and result["up_to_date"]
    assert plugin(home, "3.2").read_bytes() == bridge_install.SOURCE.read_bytes()
    assert not plugin(home, "3.0").exists()


def test_a_second_install_changes_nothing_and_an_old_copy_is_replaced(home, monkeypatch):
    set_gimp(home, monkeypatch, "gimp-3.exe", "gimp-3.2.exe")
    bridge_install.install()
    assert bridge_install.install()["changed"] is False
    plugin(home, "3.2").write_text("old")
    state = bridge_install.state()
    assert state["installed"] and not state["up_to_date"]
    assert bridge_install.next_step(state) == bridge_install.next_step(state, connected=True) == "install_plugin"
    assert bridge_install.install()["changed"] is True
    assert bridge_install.next_step(bridge_install.state()) == "start_gimp"
    assert bridge_install.next_step(bridge_install.state(), connected=True) == ""


def test_unknown_version_uses_the_existing_gimp_3_profiles(home):
    for name in ("2.10", "3.0", "3.2", "3.2.bak"):
        (home / "GIMP" / name).mkdir(parents=True)
    assert bridge_install.install()["files"] == [str(plugin(home, "3.0")), str(plugin(home, "3.2"))]


def test_without_gimp_3_it_says_what_to_do(home, monkeypatch, capsys):
    assert bridge_install.next_step(bridge_install.state()) == "install_gimp"
    assert bridge_install.main() == 1
    assert "gimp.org/downloads" in capsys.readouterr().out
    set_gimp(home, monkeypatch, "gimp-2.10.exe")
    assert "2.10" in bridge_install.install()["error"]
    assert not (home / "GIMP").exists()


def test_a_custom_profile_folder_is_respected(home, monkeypatch):
    monkeypatch.setenv("GIMP3_DIRECTORY", str(home / "mine"))
    assert bridge_install.install()["success"]
    assert (home / "mine" / "plug-ins" / "gimp_mcp_bridge" / "gimp_mcp_bridge.py").is_file()


def test_a_write_error_is_reported(home, monkeypatch):
    set_gimp(home, monkeypatch, "gimp-3.exe", "gimp-3.2.exe")
    (home / "GIMP").write_text("a file where the folder should be")
    result = bridge_install.install()
    assert not result["success"] and "Could not install" in result["error"]


def test_the_mcp_tool_installs_and_reports(home, monkeypatch):
    set_gimp(home, monkeypatch, "gimp-3.exe", "gimp-3.2.exe")
    status = asyncio.run(gimp_bridge("status"))
    assert status["plugin"]["installed"] is False
    assert asyncio.run(gimp_bridge("install"))["changed"]
    assert plugin(home, "3.2").is_file()
    assert asyncio.run(gimp_bridge("status"))["plugin"]["up_to_date"]


def test_config_root_is_the_gimp_folder():
    assert bridge_install.config_root().name == "GIMP"
    if sys.platform == "win32":
        assert "Roaming" in bridge_install.config_root().parts
