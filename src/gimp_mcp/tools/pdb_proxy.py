"""Generic GIMP PDB proxy - calls any PDB procedure by name."""

from __future__ import annotations

from typing import Any

from ..utils.gimp_exec import file_params, run_in_gimp


async def gimp_pdb(
    procedure: str,
    args: list[Any] | None = None,
    input_path: str | None = None,
    output_path: str | None = None,
    overwrite: bool = False,
    *,
    interaction_manager=None,
    cli_wrapper=None,
    config=None,
) -> dict[str, Any]:
    """Call any GIMP PDB procedure by name (about 1000 in GIMP 3.2).

    args are positional, without run-mode; null keeps an argument's default.
    Images, layers and other items are passed as IDs, files as paths, colors as
    #rrggbb, enums by name or number, fonts and brushes by name. With input_path
    the file is loaded first, and "$image", "$layer" (top) and "$layers" stand
    for its IDs; output_path saves the image afterwards.

    ## Return Format
    {"success": bool, "procedure": str, "result": Any, "values": {name: value}, "error": str | None, "mode": "live" | "headless" | "offline"}

    result is the return value, a list when there are several, or null.

    ## Examples
    gimp_pdb("gimp-version")
    gimp_pdb("gimp-image-get-width", ["$image"], input_path="photo.png")
    gimp_pdb("gimp-drawable-invert", ["$layer", False], input_path="photo.png", output_path="inverted.png")
    """
    answer: dict[str, Any] = {"success": False, "procedure": procedure, "result": None, "error": None}
    try:
        if output_path and not input_path:
            raise ValueError("output_path needs input_path")
        params = file_params(input_path, output_path, writes=bool(output_path), overwrite=overwrite)
    except ValueError as exc:
        return answer | {"error": str(exc), "mode": "offline"}
    params |= {"procedure": procedure, "args": args or []}
    payload = await run_in_gimp(interaction_manager or cli_wrapper, "pdb_call", params)
    result = payload.get("result") or {}
    return answer | result | {"success": payload["success"], "error": payload.get("error"), "mode": payload["mode"]}
