"""
GIMP Channel Management Portmanteau Tool.

Comprehensive channel operations for GIMP MCP including
create, delete, list, color, opacity, and duplication.
"""

from __future__ import annotations

import time
from typing import Any, Literal

from PIL import ImageColor

from ..utils.gimp_exec import failure, file_params, run_in_gimp, tool_result

OPERATIONS = {
    "create": "channel_create",
    "delete": "channel_delete",
    "list": "channel_list",
    "set_color": "channel_set_color",
    "set_opacity": "channel_set_opacity",
    "set_show_masked": "channel_set_show_masked",
    "duplicate": "channel_duplicate",
    "info": "channel_info",
}


async def gimp_channel(
    operation: Literal[
        "create",
        "delete",
        "list",
        "set_color",
        "set_opacity",
        "set_show_masked",
        "duplicate",
        "info",
    ],
    image_id: int | None = None,
    channel_id: int | None = None,
    channel_name: str | None = None,
    width: int = 0,
    height: int = 0,
    color: str = "red",
    opacity: float = 100.0,
    show_masked: bool = False,
    input_path: str | None = None,
    output_path: str | None = None,
    overwrite: bool = False,
    *,
    interaction_manager=None,
    cli_wrapper=None,
    config=None,
) -> dict[str, Any]:
    """Comprehensive channel management portmanteau for GIMP MCP.

    The image is input_path, or an image open in GIMP (bridge required).
    Changes are saved to output_path, which must be an XCF file; without it an
    XCF input is updated in place. A channel is found by channel_id, or by
    channel_name, which is the way to go for files: IDs are only valid while an
    image is open.

    SUPPORTED OPERATIONS:
    - create: Create a new channel with color and opacity (width/height 0 = image size)
    - delete: Delete a channel
    - list: List all channels of an image
    - set_color: Set channel color (CSS color name or hex)
    - set_opacity: Set channel opacity (0-100)
    - set_show_masked: Toggle masked area visibility
    - duplicate: Duplicate an existing channel
    - info: Get channel properties

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str, "execution_time_ms": float}

    ## Examples
    gimp_channel("list", input_path="photo.xcf")
    gimp_channel("create", input_path="photo.png", output_path="photo.xcf", channel_name="My Mask")
    gimp_channel("set_opacity", image_id=42, channel_id=7, opacity=50.0)
    """
    start = time.time()
    if operation not in OPERATIONS:
        return failure(operation, f"Unknown operation: {operation}", start)
    if operation == "create":
        channel_name = channel_name or "New Channel"
    elif operation != "list" and channel_id is None and not channel_name:
        return failure(operation, f"{operation} requires channel_id or channel_name", start)
    if not 0 <= opacity <= 100:
        return failure(operation, "opacity must be between 0 and 100", start)
    try:
        red, green, blue = ImageColor.getrgb(color)[:3]
        params = file_params(input_path, output_path, writes=operation not in ("list", "info"), overwrite=overwrite, xcf_only=True)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {
        "image_id": image_id,
        "channel_id": channel_id,
        "channel_name": channel_name,
        "width": width,
        "height": height,
        "color": f"#{red:02x}{green:02x}{blue:02x}",
        "opacity": opacity,
        "show_masked": show_masked,
    }
    payload = await run_in_gimp(interaction_manager or cli_wrapper, OPERATIONS[operation], params)
    return tool_result(operation, payload, start, f"Channel {operation} completed")
