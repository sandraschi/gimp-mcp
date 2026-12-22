"""
GIMP Vector Paths Portmanteau Tool.

Vector path (SVG) operations for GIMP MCP.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from PIL import ImageColor

from ..utils.gimp_exec import failure, file_params, not_implemented, run_in_gimp, tool_result

OPERATIONS = {
    "delete": "path_delete",
    "list": "path_list",
    "stroke": "path_stroke",
    "import_svg": "path_import_svg",
    "export_svg": "path_export_svg",
    "set_name": "path_set_name",
    "get_points": "path_points",
}
READS = ("list", "export_svg", "get_points")


async def gimp_paths(
    operation: Literal[
        "create",
        "delete",
        "list",
        "stroke",
        "import_svg",
        "export_svg",
        "set_name",
        "get_points",
    ],
    image_path: str,
    output_path: str | None = None,
    # Path name parameter
    path_name: str | None = None,
    # New name for set_name
    new_name: str | None = None,
    # SVG import/export
    svg_path: str | None = None,
    # Stroke parameters
    line_width: float = 1.0,
    color: str = "black",
    layer_index: int | None = None,
    overwrite: bool = False,
    # Dependencies
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """Vector path (SVG) operations for GIMP MCP.

    Changes are saved to output_path; without it an XCF image is updated in
    place. Only XCF files store paths, so the output must be XCF except for stroke.
    path_name may be omitted when the image has exactly one path.

    SUPPORTED OPERATIONS:
    - create: Returns not_implemented. GIMP cannot reload an XCF with an empty path; use import_svg
    - delete: Delete a path
    - list: List paths in an image
    - stroke: Draw a path on a layer as a line (line_width in pixels, color)
    - import_svg: Import an SVG file as paths
    - export_svg: Export one path, or all when path_name is omitted, to an SVG file
    - set_name: Rename a path
    - get_points: Get the strokes of a path with their control points

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_paths("import_svg", "photo.png", output_path="photo.xcf", svg_path="shape.svg")
    gimp_paths("stroke", "photo.xcf", output_path="stroked.png", path_name="Shape", line_width=3, color="red")
    """
    start = time.time()
    if operation == "create":
        # GIMP 3.2.6 stops reading the paths of an XCF at the first empty one, which loses the others.
        return failure(operation, not_implemented("GIMP loses paths when it reloads a file with an empty path. Use import_svg to add a path."), start)
    if operation not in OPERATIONS:
        return failure(operation, f"Unknown operation: {operation}", start)
    if operation == "set_name" and not new_name:
        return failure(operation, "new_name is required for set_name", start)
    try:
        params = file_params(image_path, output_path, writes=operation not in READS, overwrite=overwrite, xcf_only=operation != "stroke")
        if operation.endswith("_svg"):
            if not svg_path:
                raise ValueError(f"svg_path is required for {operation}")
            svg = Path(svg_path).resolve()
            if operation == "import_svg" and not svg.is_file():
                raise ValueError(f"SVG file not found: {svg_path}")
            if operation == "export_svg":
                if svg.exists() and not overwrite:
                    raise ValueError(f"Output file exists: {svg_path}. Set overwrite=True to replace it.")
                svg.parent.mkdir(parents=True, exist_ok=True)
            params["svg_path"] = str(svg)
        red, green, blue = ImageColor.getrgb(color)[:3]
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {
        "path_name": path_name,
        "new_name": new_name,
        "line_width": line_width,
        "color": f"#{red:02x}{green:02x}{blue:02x}",
        "layer_index": layer_index,
    }
    payload = await run_in_gimp(cli_wrapper, OPERATIONS[operation], params)
    return tool_result(operation, payload, start, f"Path {operation} completed")
