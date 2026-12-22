"""
GIMP Parasites Portmanteau Tool.

XCF metadata (parasite) operations for GIMP MCP.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from ..utils.gimp_exec import failure, file_params, run_in_gimp, tool_result


async def gimp_parasites(
    operation: Literal[
        "list_image",
        "list_drawable",
        "attach_image",
        "attach_drawable",
        "detach_image",
        "detach_drawable",
        "get_image",
        "get_drawable",
        "get_animation_delay",
    ],
    image_path: str,
    # Parasite parameters
    parasite_name: str | None = None,
    parasite_data: str | None = None,
    frame_delay_ms: int = 100,
    output_path: str | None = None,
    layer_index: int | None = None,
    overwrite: bool = False,
    # Dependencies
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """XCF metadata (parasite) operations for GIMP MCP.

    Parasites are named blobs of metadata attached to an image or to a layer
    (drawable) and stored in XCF files. attach and detach save to output_path;
    without it an XCF image is updated in place.

    SUPPORTED OPERATIONS:
    - list_image, list_drawable: List parasites
    - attach_image, attach_drawable: Attach text as a parasite, replacing one of the same name
    - detach_image, detach_drawable: Remove a parasite
    - get_image, get_drawable: Get parasite data (base64 when it is not text)
    - get_animation_delay: Read the frame delays of an animation; frame_delay_ms
      is returned when the file has none

    The drawable operations use layer layer_index (0 = top), or the selected layer.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_parasites("list_image", "photo.xcf")
    gimp_parasites("attach_image", "photo.xcf", parasite_name="my-note", parasite_data="checked")
    """
    start = time.time()
    if operation == "get_animation_delay":
        return await _animation_delay(image_path, frame_delay_ms, cli_wrapper, start)
    action, _, target = operation.partition("_")
    if action not in ("list", "attach", "detach", "get") or target not in ("image", "drawable"):
        return failure(operation, f"Unknown operation: {operation}", start)
    if action != "list" and not parasite_name:
        return failure(operation, f"parasite_name is required for {operation}", start)
    if action == "attach" and not parasite_data:
        return failure(operation, f"parasite_data is required for {operation}", start)
    try:
        params = file_params(image_path, output_path, writes=action in ("attach", "detach"), overwrite=overwrite, xcf_only=True)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {"parasite_name": parasite_name, "parasite_data": parasite_data, "on_drawable": target == "drawable", "layer_index": layer_index}
    return tool_result(operation, await run_in_gimp(cli_wrapper, f"parasite_{action}", params), start)


async def _animation_delay(image_path: str, default_ms: int, cli_wrapper: Any, start: float) -> dict[str, Any]:
    """Frame delays: from the layer names of an XCF file, from the frames of other formats."""
    operation = "get_animation_delay"
    try:
        params = file_params(image_path, None, writes=False)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    if Path(image_path).suffix.lower() == ".xcf":
        payload = await run_in_gimp(cli_wrapper, "layer_delays", params)
        if not payload["success"]:
            return tool_result(operation, payload, start)
        delays = payload["result"]["delays_ms"]
    else:
        from PIL import Image, ImageSequence

        try:
            with Image.open(image_path) as img:
                delays = [frame.info.get("duration") for frame in ImageSequence.Iterator(img)]
        except OSError as exc:
            return failure(operation, str(exc), start)
    found = [d for d in delays if d is not None]
    data = {"frame_delay_ms": found[0] if found else default_ms, "from_file": bool(found), "delays_ms": delays}
    return tool_result(operation, {"success": True, "result": data}, start, f"Animation frame delay: {data['frame_delay_ms']}ms")
