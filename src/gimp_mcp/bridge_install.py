"""Install the bridge plug-in into the user's GIMP profile.

The one install routine behind start.ps1, `just bridge-install`, the MCP
operation gimp_bridge_tool(operation="install") and the dashboard button.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from typing import Any

NAME = "gimp_mcp_bridge"
SOURCE = Path(__file__).parent / "plugins" / NAME / f"{NAME}.py"

_found_gimp: str | None = None


def config_root() -> Path:
    """The folder that holds one GIMP profile per version (3.0, 3.2, ...)."""
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "GIMP"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "GIMP"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "GIMP"


def find_gimp() -> str | None:
    """Path of the installed GIMP. Only a hit is remembered, so that a later install is noticed."""
    global _found_gimp
    if not (_found_gimp and Path(_found_gimp).is_file()):
        from .gimp_detector import GimpDetector

        _found_gimp = GimpDetector().detect_gimp_installation()
    return _found_gimp


def gimp_version(executable: str | None) -> str | None:
    """Version that names the profile folder, from the versioned program next to it (gimp-3.2.exe)."""
    if not executable:
        return None
    folder = Path(executable).resolve().parent
    versions = [m[1] for f in folder.glob("gimp-*") if (m := re.fullmatch(r"gimp-(\d+\.\d+)(?:\.exe)?", f.name))]
    return max(versions, key=lambda v: tuple(map(int, v.split("."))), default=None)


def profile_dirs(version: str | None) -> list[Path]:
    """Profiles to install into: the one of the installed GIMP, else every GIMP 3 profile."""
    if custom := os.environ.get("GIMP3_DIRECTORY"):
        return [Path.home() / custom]
    root = config_root()
    if version:
        return [root / version]
    return sorted(d for d in root.glob("3.*") if d.is_dir() and re.fullmatch(r"3\.\d+", d.name))


def state() -> dict[str, Any]:
    """Where the plug-in belongs, and whether the current version is there."""
    executable = find_gimp()
    version = gimp_version(executable)
    supported = version is None or version.startswith("3.")
    # GIMP 3 only loads a Python plug-in from a folder of the same name
    targets = [d / "plug-ins" / NAME / f"{NAME}.py" for d in profile_dirs(version)] if supported else []
    current = SOURCE.read_bytes()
    return {
        "gimp_executable": executable,
        "gimp_version": version,
        "files": [str(t) for t in targets],
        "installed": bool(targets) and all(t.is_file() for t in targets),
        "up_to_date": bool(targets) and all(t.is_file() and t.read_bytes() == current for t in targets),
    }


def next_step(plugin: dict[str, Any], connected: bool = False) -> str:
    """What the user has to do for a connected bridge of the current version. Empty: nothing."""
    if not plugin["files"]:
        return "" if connected else "install_gimp"
    if not plugin["up_to_date"]:
        return "install_plugin"
    return "" if connected else "start_gimp"


def install() -> dict[str, Any]:
    """Copy the plug-in into the GIMP profile. Files that are already current are left alone."""
    before = state()
    if not before["files"]:
        found = f"Found GIMP {before['gimp_version']}, but the bridge needs GIMP 3." if before["gimp_version"] else "GIMP 3 was not found."
        return {"success": False, "error": f"{found} Install GIMP 3.2 from https://www.gimp.org/downloads/ and try again.", **before}
    if before["up_to_date"]:
        return {"success": True, "changed": False, "message": "The bridge plug-in is already up to date.", **before}
    try:
        for file in map(Path, before["files"]):
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(SOURCE.read_bytes())
            file.chmod(0o755)  # GIMP skips plug-ins that are not executable on macOS and Linux
    except OSError as exc:
        return {"success": False, "error": f"Could not install the bridge plug-in: {exc}", **before}
    return {
        "success": True,
        "changed": True,
        "message": "Installed the bridge plug-in. It starts together with GIMP: if GIMP is open, restart it.",
        **state(),
    }


def main() -> int:
    result = install()
    print(result.get("message") or result["error"])
    for file in result["files"]:
        print(f"  {file}")
    return 0 if result["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
