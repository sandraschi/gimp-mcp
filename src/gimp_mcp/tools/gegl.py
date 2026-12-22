"""GEGL operation portmanteau tool: GIMP 3 layer filters."""

from __future__ import annotations

import json
import time
from typing import Any, Literal

from ..utils.gimp_exec import failure, file_params, run_in_gimp, tool_result


async def gimp_gegl(
    operation: Literal["list_ops", "apply"],
    operation_name: str | None = None,
    config_string: str | None = None,
    input_path: str | None = None,
    output_path: str | None = None,
    image_id: int | None = None,
    layer_index: int | None = None,
    merge: bool = False,
    overwrite: bool = False,
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """List GEGL operations and apply them to a layer.

    The image is input_path, or an image open in GIMP (bridge required). XCF
    files and open images keep the operation as an editable filter unless merge
    is set; other output formats contain the rendered result.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_gegl("list_ops")
    gimp_gegl("apply", "gaussian-blur", '{"std-dev-x": 5, "std-dev-y": 5}', input_path="in.png", output_path="out.png")
    """
    start = time.time()
    if operation == "list_ops":
        payload = await run_in_gimp(cli_wrapper, "gegl_list", {})
        return tool_result(operation, payload, start, f"{payload.get('result', {}).get('count')} GEGL operations available")
    if operation != "apply":
        return failure(operation, f"Unknown operation: {operation}", start)
    if not operation_name:
        return failure(operation, "operation_name is required for apply", start)
    try:
        settings = json.loads(config_string or "{}")
        if not isinstance(settings, dict):
            raise ValueError("config_string must be a JSON object")
        params = file_params(input_path, output_path, writes=True, overwrite=overwrite)
    except ValueError as exc:
        return failure(operation, str(exc), start)
    params |= {"image_id": image_id, "layer_index": layer_index, "operation_name": operation_name, "settings": settings, "merge": merge}
    payload = await run_in_gimp(cli_wrapper, "gegl_apply", params)
    return tool_result(operation, payload, start, f"GEGL operation '{operation_name}' applied")
