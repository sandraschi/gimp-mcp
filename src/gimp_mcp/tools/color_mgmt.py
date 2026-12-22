"""
GIMP Color Management Portmanteau Tool.

ICC color profile management for GIMP MCP, covering profile
assignment, conversion, soft proofing, and system profile discovery.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from ..utils.gimp_exec import failure, file_params, not_implemented, run_in_gimp, tool_result

# Formats that GIMP saves with the color profile.
PROFILE_FORMATS = (".jpeg", ".jpg", ".png", ".psd", ".tif", ".tiff", ".webp", ".xcf")

SYSTEM_PROFILE_DIRS = {
    "windows": ["C:\\Windows\\System32\\spool\\drivers\\color\\"],
    "darwin": ["/Library/ColorSync/Profiles/", "/System/Library/ColorSync/Profiles/"],
    "linux": [
        "/usr/share/color/icc/",
        "/usr/local/share/color/icc/",
        "~/.local/share/color/icc/",
    ],
}


def _list_system_profiles() -> dict[str, Any]:
    """Scan system directories for ICC profiles."""
    import platform as _platform

    system = _platform.system().lower()
    dirs = SYSTEM_PROFILE_DIRS.get(system if system in SYSTEM_PROFILE_DIRS else "linux", SYSTEM_PROFILE_DIRS["linux"])

    profiles: list[dict[str, Any]] = []
    errors: list[str] = []

    for d in dirs:
        d_path = Path(d).expanduser()
        if d_path.is_dir():
            try:
                for f in sorted(d_path.glob("*.icc")) + sorted(d_path.glob("*.icm")):
                    profiles.append(
                        {
                            "path": str(f),
                            "filename": f.name,
                            "size_bytes": f.stat().st_size,
                        }
                    )
            except PermissionError:
                errors.append(f"Permission denied: {d}")

    return {"profiles": profiles, "total": len(profiles), "directories_scanned": dirs, "errors": errors}


async def gimp_color_management(
    operation: Literal[
        "profile_info",
        "assign_profile",
        "convert_profile",
        "get_effective_profile",
        "soft_proofing",
        "simulation_profile",
        "list_profiles",
    ],
    profile_path: str | None = None,
    soft_proofing_enabled: bool | None = None,
    input_path: str | None = None,
    output_path: str | None = None,
    image_id: int | None = None,
    overwrite: bool = False,
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """ICC color management portmanteau for GIMP MCP.

    The image is input_path, or an image open in GIMP (bridge required).
    profile_info and get_effective_profile return both the assigned profile and
    the one GIMP uses when none is assigned. simulation_profile reads the soft
    proofing profile, or sets it when profile_path is given. soft_proofing
    returns not_implemented: GIMP 3 lets plug-ins set the simulation profile,
    but not switch the proof view on or off.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_color_management("profile_info", input_path="photo.jpg")
    gimp_color_management("convert_profile", "AdobeRGB.icc", input_path="photo.jpg", output_path="photo_adobe.jpg")
    gimp_color_management("list_profiles")
    """
    start = time.time()
    if operation == "list_profiles":
        found = _list_system_profiles()
        return tool_result(operation, {"success": True, "result": found}, start, f"Found {found['total']} ICC profiles")
    if operation == "soft_proofing":
        return failure(operation, not_implemented("GIMP 3 has no procedure for the proof view. Use simulation_profile to set the profile."), start)

    ops = {
        "profile_info": "profile_info",
        "get_effective_profile": "profile_info",
        "assign_profile": "assign_profile",
        "convert_profile": "convert_profile",
        "simulation_profile": "set_simulation_profile" if profile_path else "get_simulation_profile",
    }
    if operation not in ops:
        return failure(operation, f"Unknown operation: {operation}", start)
    writes = operation in ("assign_profile", "convert_profile") or (operation == "simulation_profile" and bool(profile_path))
    if writes and not (profile_path and Path(profile_path).is_file()):
        return failure(operation, f"profile_path is required and must exist: {profile_path}", start)
    try:
        # Only XCF stores a simulation profile.
        params = file_params(input_path, output_path, writes=writes, overwrite=overwrite, xcf_only=operation == "simulation_profile")
        if operation in ("assign_profile", "convert_profile") and output_path and Path(output_path).suffix.lower() not in PROFILE_FORMATS:
            raise ValueError(f"The output must be one of {', '.join(PROFILE_FORMATS)}: other formats are saved without the profile")
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {"image_id": image_id, "profile_path": str(Path(profile_path).resolve()) if profile_path else None}
    return tool_result(operation, await run_in_gimp(cli_wrapper, ops[operation], params), start)
