"""
GIMP Workspace State Management Portmanteau Tool.

Manages GIMP image workspace state including image listing,
undo groups, image metadata, resolution, and unit settings.
"""

from __future__ import annotations

import time
from typing import Any, Literal

from ..utils.gimp_exec import failure, file_params, not_implemented, run_in_gimp, tool_result

NO_UNDO = not_implemented("GIMP 3 gives plug-ins no access to the undo history. Undo in the GIMP window, or work on a copy of the file.")


async def gimp_workspace(
    operation: Literal[
        "list_images",
        "current_image",
        "undo_count",
        "undo",
        "redo",
        "undo_group_start",
        "undo_group_end",
        "get_metadata",
        "set_resolution",
        "set_unit",
    ],
    image_id: int | None = None,
    xresolution: float = 72.0,
    yresolution: float = 72.0,
    unit: int = 0,
    input_path: str | None = None,
    output_path: str | None = None,
    overwrite: bool = False,
    *,
    interaction_manager=None,
    cli_wrapper=None,
    config=None,
) -> dict[str, Any]:
    """Comprehensive workspace state management portmanteau for GIMP MCP.

    Operations on open images need GIMP with the MCP Bridge running: a headless
    call starts its own GIMP, which has no images open. The last three
    operations also work on a file (input_path).

    SUPPORTED OPERATIONS:
    - list_images: List all open images in GIMP
    - current_image: The open image, when exactly one is open
    - undo_group_start: Start an undo group, so that the next calls are one undo step
    - undo_group_end: End an undo group
    - get_metadata: Get image dimensions, resolution, color mode, precision
    - set_resolution: Set image resolution (X and Y DPI)
    - set_unit: Set image unit (0=pixels, 1=inches, 2=mm, 3=points, 4=picas)

    NOT IMPLEMENTED: undo, redo, undo_count and choosing the current image. GIMP 3
    has no procedures for them.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str, "execution_time_ms": float}

    ## Examples
    gimp_workspace("list_images")
    gimp_workspace("get_metadata", image_id=42)
    gimp_workspace("set_resolution", input_path="in.png", output_path="out.png", xresolution=300, yresolution=300)
    """
    start = time.time()
    executor = interaction_manager or cli_wrapper

    if operation in ("undo", "redo", "undo_count"):
        return failure(operation, NO_UNDO, start)
    if operation == "list_images":
        return tool_result(operation, await run_in_gimp(executor, "list_images", {}), start, "Listed the open images")
    if operation == "current_image":
        if image_id is not None:
            return failure(operation, not_implemented("GIMP 3 has no active image that can be set. Pass image_id to each call instead."), start)
        payload = await run_in_gimp(executor, "list_images", {})
        if payload["success"]:
            images = payload["result"]["items"]
            if len(images) > 1:
                ids = [i["id"] for i in images]
                return failure(operation, not_implemented(f"GIMP 3 does not say which of the open images is active. Open images: {ids}"), start)
            payload["result"] = {"image_id": images[0]["id"] if images else None}
        return tool_result(operation, payload, start)

    ops = {"undo_group_start", "undo_group_end", "get_metadata", "set_resolution", "set_unit"}
    if operation not in ops:
        return failure(operation, f"Unknown operation: {operation}", start)
    if image_id is None and not (input_path and not operation.startswith("undo")):
        return failure(operation, f"{operation} requires image_id" + ("" if operation.startswith("undo") else " or input_path"), start)
    try:
        writes = operation.startswith("set_")
        params = file_params(input_path if image_id is None else None, output_path, writes=writes, overwrite=overwrite)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {"image_id": image_id, "xresolution": xresolution, "yresolution": yresolution, "unit": unit}
    payload = await run_in_gimp(executor, "image_metadata" if operation == "get_metadata" else operation, params)
    return tool_result(operation, payload, start)
