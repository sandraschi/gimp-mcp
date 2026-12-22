"""
GIMP Layer Management Portmanteau Tool.

Comprehensive layer operations for GIMP MCP.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..utils.gimp_exec import failure, file_params, not_implemented, run_in_gimp, tool_result

# Pillow cannot read the layers of these formats.
GIMP_FORMATS = (".xcf", ".psd", ".psb")


class LayerResult(BaseModel):
    """Result model for layer operations."""

    success: bool
    operation: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    execution_time_ms: float = 0.0
    error: str | None = None


async def gimp_layer(
    operation: Literal[
        "create",
        "duplicate",
        "delete",
        "merge",
        "flatten",
        "reorder",
        "properties",
        "info",
        "rename",
        "visibility",
        "add_text",
        "remove_background",
    ],
    input_path: str,
    output_path: str,
    # Layer identification
    layer_index: int = 0,
    layer_name: str | None = None,
    # Create parameters
    layer_type: str = "normal",
    width: int | None = None,
    height: int | None = None,
    fill_color: str = "transparent",
    # Properties
    opacity: float | None = None,
    blend_mode: str | None = None,
    visible: bool | None = None,
    locked: bool | None = None,
    # Merge parameters
    merge_down: bool = False,
    merge_visible: bool = False,
    # Reorder
    new_position: int = 0,
    # Text
    text: str | None = None,
    font: str = "Sans-serif Bold",
    font_size: float | None = None,
    color: str = "white",
    outline_color: str = "black",
    outline_width: float = 0,
    position: str = "bottom",
    margin: int | None = None,
    # Background removal
    threshold: float = 15,
    shrink: int = 1,
    feather: float = 1,
    # Common
    overwrite: bool = False,
    # Dependencies
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """Comprehensive layer management portmanteau for GIMP MCP.

    PORTMANTEAU PATTERN RATIONALE:
    Instead of creating 10+ separate tools (one per layer operation), this tool
    consolidates related layer operations into a single interface. This design:
    - Prevents tool explosion (10 tools → 1 tool) while maintaining full functionality
    - Improves discoverability by grouping related operations together
    - Reduces cognitive load when working with layer management
    - Enables consistent layer interface across all operations
    - Follows FastMCP 2.13+ best practices for feature-rich MCP servers

    SUPPORTED OPERATIONS:
    - create: Create new layer
    - duplicate: Duplicate existing layer
    - delete: Remove layer
    - merge: Merge layers (down or visible)
    - flatten: Flatten all layers
    - reorder: Change layer stack position
    - properties: Set layer properties (opacity, blend mode)
    - info: Get layer information
    - rename: Rename layer
    - visibility: Toggle layer visibility
    - add_text: Add a text layer
    - remove_background: Make a plain background transparent

    NOTE: GIMP performs every operation except info and flatten of formats that
    Pillow reads. Only XCF and PSD outputs keep the layers; other formats get the
    rendered image.

    Args:
        operation: Layer operation to perform. MUST be one of:
            - "create": Create new layer (requires: layer_name)
            - "duplicate": Duplicate layer (requires: layer_index)
            - "delete": Delete layer (requires: layer_index)
            - "merge": Merge layers (requires: merge_down or merge_visible)
            - "flatten": Flatten all layers (no extra params)
            - "reorder": Reorder layer (requires: layer_index, new_position)
            - "properties": Set properties (requires: layer_index + opacity/blend_mode)
            - "info": Get layer info (requires: input_path)
            - "rename": Rename layer (requires: layer_index, layer_name)
            - "visibility": Toggle visibility (requires: layer_index, visible)
            - "add_text": Add a text layer on top (requires: text)
            - "remove_background": Clear the area that touches the four corners and
              has their color (requires: a plain background). The result reports
              transparent_percent, to judge whether the threshold fits

        input_path: Path to source image (XCF, PSD, TIFF). Required for all.

        output_path: Path for modified image. Required for modifying operations.

        layer_index: Zero-based layer index. Default: 0 (topmost layer)

        layer_name: Name for new/renamed layer. Used by: create, rename.

        layer_type: Type of new layer. Used by: create.
            Valid: "normal", "mask" (adds a white mask to layer_index)

        width: Layer width. Used by: create. Default: image width

        height: Layer height. Used by: create. Default: image height

        fill_color: Fill for new layer. Used by: create.
            Valid: "transparent", "white", "black", "foreground", "background"

        opacity: Layer opacity (0-100). Used by: create, properties.
            properties leaves omitted settings unchanged.

        blend_mode: Layer blend mode. Used by: create, properties.
            Valid: "normal", "multiply", "screen", "overlay", "soft_light", etc.

        visible: Layer visibility. Used by: visibility (default: True), properties.

        locked: Lock layer. Used by: properties.

        merge_down: Merge layer_index with the layer below. Used by: merge. Default: False

        merge_visible: Merge all visible layers. Used by: merge. Default: False

        new_position: New position in stack. Used by: reorder. 0 = top

        text, font, font_size, color: Used by: add_text. The font size is in pixels,
            default one seventh of the image height. Text wider than the image is
            made smaller.

        outline_color, outline_width: Outline of the text in pixels. Default: none

        position: Used by: add_text. "top", "center" or "bottom"

        margin: Used by: add_text. Distance to the image edge in pixels

        threshold: Used by: remove_background. Color tolerance, 0-100

        shrink, feather: Used by: remove_background. Pixels to trim off the subject
            and to soften its edge

    Returns:
        Dict containing layer operation results.

    Examples:
        # Get layer info
        gimp_layer("info", "design.psd", "design.psd")

        # Flatten image
        gimp_layer("flatten", "layered.xcf", "flat.png")

        # Set layer opacity
        gimp_layer("properties", "design.psd", "modified.psd", layer_index=1, opacity=50)

        # Merge visible layers
        gimp_layer("merge", "design.psd", "merged.psd", merge_visible=True)
    """
    start_time = time.time()

    try:
        input_path_obj = Path(input_path)
        output_path_obj = Path(output_path)

        if not input_path_obj.exists():
            return LayerResult(
                success=False,
                operation=operation,
                message=f"Input file not found: {input_path}",
                error="FileNotFoundError",
            ).model_dump()

        if output_path_obj.exists() and not overwrite and operation != "info":
            return LayerResult(
                success=False,
                operation=operation,
                message=f"Output file exists: {output_path}",
                error="Set overwrite=True",
            ).model_dump()

        if operation != "info":
            output_path_obj.parent.mkdir(parents=True, exist_ok=True)

        in_gimp = input_path_obj.suffix.lower() in GIMP_FORMATS or output_path_obj.suffix.lower() in GIMP_FORMATS
        if operation == "info" and input_path_obj.suffix.lower() not in GIMP_FORMATS:
            result = _get_layer_info(input_path_obj)
        elif operation == "flatten" and not in_gimp:
            result = _flatten_layers(input_path_obj, output_path_obj)
        else:
            settings = {
                "layer_index": layer_index,
                "layer_name": layer_name,
                "layer_type": layer_type,
                "width": width,
                "height": height,
                "fill_color": fill_color,
                "opacity": opacity,
                "blend_mode": blend_mode,
                "visible": visible,
                "locked": locked,
                "merge_down": merge_down,
                "merge_visible": merge_visible,
                "new_position": new_position,
                "text": text,
                "font": font,
                "font_size": font_size,
                "color": color,
                "outline_color": outline_color,
                "outline_width": outline_width,
                "position": position,
                "margin": margin,
                "threshold": threshold,
                "shrink": shrink,
                "feather": feather,
            }
            return await _run_layer_op(operation, input_path, output_path, overwrite, settings, cli_wrapper, start_time)

        execution_time = (time.time() - start_time) * 1000
        result["execution_time_ms"] = round(execution_time, 2)
        return result

    except Exception as e:
        execution_time = (time.time() - start_time) * 1000
        return LayerResult(
            success=False,
            operation=operation,
            message=f"Layer operation failed: {e!s}",
            error=str(e),
            execution_time_ms=round(execution_time, 2),
        ).model_dump()


def _get_layer_info(input_path: Path) -> dict[str, Any]:
    """Get layer information from image file."""
    from PIL import Image

    ext = input_path.suffix.lower()
    layers = []

    with Image.open(input_path) as img:
        # For formats that support layers
        if ext in (".psd", ".xcf", ".tiff", ".tif"):
            # Try to get layer info if available
            n_frames = getattr(img, "n_frames", 1)

            for i in range(n_frames):
                try:
                    img.seek(i)
                    layer_info = {
                        "index": i,
                        "name": f"Layer {i}",
                        "size": img.size,
                        "mode": img.mode,
                    }
                    layers.append(layer_info)
                except EOFError:
                    break
        else:
            # Single layer image
            layers.append(
                {
                    "index": 0,
                    "name": "Background",
                    "size": img.size,
                    "mode": img.mode,
                }
            )

    return LayerResult(
        success=True,
        operation="info",
        message=f"Found {len(layers)} layer(s)",
        data={
            "layer_count": len(layers),
            "layers": layers,
            "format": ext.lstrip("."),
            "path": str(input_path.resolve()),
        },
    ).model_dump()


def _flatten_layers(input_path: Path, output_path: Path) -> dict[str, Any]:
    """Flatten all layers to single layer."""
    from PIL import Image

    with Image.open(input_path) as img:
        # Convert to RGB/RGBA and save - this effectively flattens
        if img.mode in ("P", "PA"):
            img = img.convert("RGBA")

        # For formats with multiple frames, composite them
        if hasattr(img, "n_frames") and img.n_frames > 1:
            # Create canvas
            canvas = Image.new("RGBA", img.size, (255, 255, 255, 255))

            # Composite all frames
            for i in range(img.n_frames):
                try:
                    img.seek(i)
                    frame = img.convert("RGBA")
                    canvas = Image.alpha_composite(canvas, frame)
                except EOFError:
                    break

            result = canvas
        else:
            result = img.convert("RGBA" if img.mode == "RGBA" else "RGB")

        # Save
        save_kwargs = {}
        if output_path.suffix.lower() in (".jpg", ".jpeg"):
            save_kwargs["quality"] = 95
            result = result.convert("RGB")

        result.save(output_path, **save_kwargs)

    return LayerResult(
        success=True,
        operation="flatten",
        message="Layers flattened successfully",
        data={
            "output_path": str(output_path.resolve()),
            "output_size_bytes": output_path.stat().st_size,
        },
    ).model_dump()


def _layer_op(operation: str, settings: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Choose the GIMP operation and its parameters. Raises ValueError with the reason."""
    if operation == "create":
        if settings["layer_type"] == "mask":
            return "layer_mask", settings
        if settings["layer_type"] != "normal":
            raise ValueError(not_implemented(f"layers of type {settings['layer_type']!r} cannot be created"))
        if settings["fill_color"] not in ("transparent", "white", "black", "foreground", "background"):
            raise ValueError(f"Unknown fill_color: {settings['fill_color']}")
        defaults = {"opacity": 100.0 if settings["opacity"] is None else settings["opacity"], "blend_mode": settings["blend_mode"] or "normal"}
        return "layer_create", settings | defaults
    if operation == "merge":
        if settings["merge_down"] == settings["merge_visible"]:
            raise ValueError("merge needs either merge_down or merge_visible")
        return "layer_merge_down" if settings["merge_down"] else "layer_merge_visible", settings
    if operation == "rename":
        if not settings["layer_name"]:
            raise ValueError("layer_name is required for rename")
        return "layer_set", {k: settings[k] for k in ("layer_index", "layer_name")}
    if operation == "visibility":
        return "layer_set", {"layer_index": settings["layer_index"], "visible": settings["visible"] is not False}
    if operation == "properties":
        changes = {k: settings[k] for k in ("opacity", "blend_mode", "visible", "locked") if settings[k] is not None}
        if not changes:
            raise ValueError("properties needs opacity, blend_mode, visible or locked")
        return "layer_set", {"layer_index": settings["layer_index"], **changes}
    if operation == "add_text":
        if not (settings["text"] or "").strip():
            raise ValueError("text is required for add_text")
        if settings["position"] not in ("top", "center", "bottom"):
            raise ValueError(f"Unknown position: {settings['position']}. Use top, center or bottom")
        if settings["outline_width"] < 0 or (settings["font_size"] is not None and settings["font_size"] <= 0):
            raise ValueError("font_size must be above 0 and outline_width must not be negative")
        keys = ("text", "font", "font_size", "color", "outline_color", "outline_width", "position", "margin")
        return "layer_add_text", {k: settings[k] for k in keys}
    if operation == "remove_background":
        if not 0 <= settings["threshold"] <= 100:
            raise ValueError("threshold must be between 0 and 100")
        if settings["shrink"] < 0 or settings["feather"] < 0:
            raise ValueError("shrink and feather must not be negative")
        return "layer_remove_background", {k: settings[k] for k in ("layer_index", "threshold", "shrink", "feather")}
    if operation in ("info", "flatten", "duplicate", "delete", "reorder"):
        return f"layer_{operation}", settings
    raise ValueError(f"Unknown operation: {operation}")


async def _run_layer_op(
    operation: str,
    input_path: str,
    output_path: str,
    overwrite: bool,
    settings: dict[str, Any],
    cli_wrapper: Any,
    start: float,
) -> dict[str, Any]:
    """Run a layer operation inside GIMP."""
    try:
        name, params = _layer_op(operation, settings)
        params = params | file_params(input_path, output_path, writes=operation != "info", overwrite=overwrite)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    return tool_result(operation, await run_in_gimp(cli_wrapper, name, params), start, f"Layer {operation} completed")
