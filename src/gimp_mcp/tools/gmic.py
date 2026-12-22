"""
GIMP G'MIC Filter Integration Portmanteau Tool.

G'MIC is a plugin providing 500+ image filters. This tool provides
access to G'MIC filters through GIMP's plug-in-gmic PDB procedure.
"""

from __future__ import annotations

import time
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..utils.gimp_exec import not_implemented


class GmicResult(BaseModel):
    """Result model for G'MIC operations."""

    success: bool
    operation: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    execution_time_ms: float = 0.0
    error: str | None = None


GMIC_CATEGORIES: dict[str, str] = {
    "artistic": "Artistic filters (oil paint, watercolor, sketch, etc.)",
    "blur": "Blur and smoothing filters",
    "colors": "Color adjustments and corrections",
    "contours": "Edge detection and contour extraction",
    "deform": "Deformation and warping effects",
    "degrade": "Degradation effects (film grain, dust, etc.)",
    "details": "Detail enhancement and sharpening",
    "frames": "Frames and borders",
    "layers": "Layer effects and compositing",
    "light": "Lighting and glow effects",
    "patterns": "Pattern generation and texturing",
    "repair": "Restoration and repair filters",
    "rendered": "Rendered 3D effects",
    "filmic": "Filmic tone mapping and HDR",
}

KNOWN_FILTERS: dict[str, str] = {
    "fx_meteor": "-fx_meteor",
    "fx_rays": "-fx_rays",
    "fx_light_glow": "-fx_light_glow",
    "blur_gaussian": "-blur_gaussian 5",
    "blur_motion": "-blur_motion 10,45",
    "colors_balance": "-colors_balance 50,50",
    "colors_curves": "-colors_curves 0,0,255,255",
    "details_sharpen": "-details_sharpen 50",
    "repair_denoise": "-repair_denoise 10,1",
    "repair_hotpixels": "-repair_hotpixels 3",
    "rendered_clouds": "-rendered_clouds 128,128,128,0.5",
    "rendered_flame": "-rendered_flame",
    "artistic_oilpaint": "-artistic_oilpaint 4,60",
    "artistic_watercolor": "-artistic_watercolor 20,0.5",
    "artistic_pencil": "-artistic_pencil 30,60,0",
    "filmic_tone_map": "-filmic_tone_map 0.5,1,0.5",
    "light_glow": "-light_glow 5,50,0.5",
    "light_shadows": "-light_shadows 50,50",
    "patterns_halftone": "-patterns_halftone 4,0,45",
    "deform_spherize": "-deform_spherize 50,0,0",
    "deform_twirl": "-deform_twirl 50,0,0,0",
}


async def gimp_gmic(
    operation: Literal["list_categories", "apply", "apply_named", "list_filters"],
    filter_command: str | None = None,
    filter_name: str | None = None,
    filter_params: dict[str, Any] | None = None,
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """G'MIC filter integration portmanteau for GIMP MCP.

    apply and apply_named return not_implemented: G'MIC is not part of GIMP, and
    its GIMP 2 procedure (plug-in-gmic) does not exist in GIMP 3. The two list
    operations are reference data. For filters use gimp_gegl_tool.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_gmic(operation="list_categories")
    gimp_gmic(operation="list_filters")
    """
    start_time = time.time()

    try:
        if operation == "list_categories":
            result = _list_categories()
        elif operation == "list_filters":
            result = _list_filters()
        elif operation == "apply":
            if not filter_command:
                result = GmicResult(success=False, operation=operation, message="filter_command is required for apply", error="Missing parameter").model_dump()
            else:
                result = _cannot_apply(operation, filter_command)
        elif operation == "apply_named":
            if not filter_name:
                result = GmicResult(success=False, operation=operation, message="filter_name is required for apply_named", error="Missing parameter").model_dump()
            else:
                resolved = _resolve_named_filter(filter_name, filter_params)
                if not resolved["success"]:
                    result = GmicResult(success=False, operation=operation, message=resolved["message"], error=resolved.get("error")).model_dump()
                else:
                    result = _cannot_apply(operation, resolved["command"])
        else:
            result = GmicResult(success=False, operation=operation, message=f"Unknown operation: {operation}", error="Invalid operation").model_dump()

        execution_time = (time.time() - start_time) * 1000
        result["execution_time_ms"] = round(execution_time, 2)
        return result

    except Exception as e:
        execution_time = (time.time() - start_time) * 1000
        return GmicResult(
            success=False,
            operation=operation,
            message=f"G'MIC operation failed: {e!s}",
            error=str(e),
            execution_time_ms=round(execution_time, 2),
        ).model_dump()


def _list_categories() -> dict[str, Any]:
    """Return known G'MIC filter categories."""
    categories = [{"name": k, "description": v} for k, v in GMIC_CATEGORIES.items()]
    return GmicResult(
        success=True,
        operation="list_categories",
        message=f"{len(categories)} G'MIC filter categories available",
        data={"categories": categories, "total": len(categories)},
    ).model_dump()


def _list_filters() -> dict[str, Any]:
    """Return known G'MIC filter presets."""
    filters = [{"name": k, "command": v} for k, v in KNOWN_FILTERS.items()]
    return GmicResult(
        success=True,
        operation="list_filters",
        message=f"{len(filters)} G'MIC filter presets available",
        data={"filters": filters, "total": len(filters)},
    ).model_dump()


def _resolve_named_filter(name: str, params: dict[str, Any] | None) -> dict[str, Any]:
    """Resolve a named filter to a G'MIC command string with optional params."""
    base = KNOWN_FILTERS.get(name)
    if base is None:
        return {"success": False, "message": f"Unknown filter: {name}", "error": "Filter not found in presets"}

    if params:
        parts = base.split(None, 1)
        if len(parts) == 2:
            base_name = parts[0]
            existing_args = parts[1]
            existing_values = existing_args.split(",")
            for i, (_k, v) in enumerate(params.items()):
                if i < len(existing_values):
                    existing_values[i] = str(v)
                else:
                    existing_values.append(str(v))
            base = f"{base_name} {','.join(existing_values)}"

    return {"success": True, "command": base}


def _cannot_apply(operation: str, command: str) -> dict[str, Any]:
    """Running a filter needs a G'MIC plug-in interface that GIMP 3 does not have."""
    error = not_implemented("G'MIC filters cannot be run: GIMP 3 has no plug-in-gmic procedure. Use gimp_gegl_tool instead.")
    return GmicResult(success=False, operation=operation, message=error, error=error, data={"filter_command": command}).model_dump()
