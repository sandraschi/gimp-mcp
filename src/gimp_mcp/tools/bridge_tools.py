"""GIMP live bridge and agent vision portmanteau tools."""

from __future__ import annotations

import asyncio
import base64
import logging
import tempfile
from pathlib import Path
from typing import Any, Literal

from ..config import GimpConfig
from ..interaction_manager import GimpInteractionManager
from ..utils.execution_mode import describe_execution_mode
from ..utils.gimp_exec import build_code, parse_output, run_in_gimp
from ..utils.gimp_runtime import bridge_available, execute_bridge_python, get_bridge_wrapper
from ..utils.telemetry import set_bridge_connected, set_execution_mode

logger = logging.getLogger(__name__)

BridgeOperation = Literal["status", "install", "execution_mode", "ping", "list_open_images"]
RenderOperation = Literal["bridge_status", "capture_active", "get_image_summary"]


async def _run_live(bridge: Any, config: GimpConfig, op: str, params: dict[str, Any]) -> dict[str, Any]:
    """Run an operation in the GIMP the user has open. Never falls back to headless."""
    result = await execute_bridge_python(build_code(op, params), bridge=bridge, config=config)
    if result.get("error"):
        return {"success": False, "error": result["error"]}
    return parse_output(result.get("stdout", ""))


async def gimp_bridge(
    operation: BridgeOperation,
    *,
    interaction_manager: GimpInteractionManager | None = None,
    config: GimpConfig | None = None,
) -> dict[str, Any]:
    """Live GIMP bridge portmanteau (TCP plugin on :10824).

    Operations:
        status - bridge connectivity and mode, and whether the plug-in is installed
        install - copy the bridge plug-in into the GIMP profile; it starts with GIMP
        execution_mode - Hands-In vs Hands-Off guidance for agents
        ping - trivial live bridge round-trip
        list_open_images - summarize open documents (live or headless)
    """
    from .. import bridge_install  # Not at the top: it also runs as `python -m gimp_mcp.bridge_install`

    cfg = config or (interaction_manager.config if interaction_manager else GimpConfig())
    bridge = get_bridge_wrapper(cfg)

    if operation == "execution_mode":
        result = await describe_execution_mode(interaction_manager=interaction_manager, config=cfg)
        if result.get("success"):
            set_bridge_connected(bool(result.get("bridge_connected")))
            set_execution_mode(result.get("mode") == "hands_in")
        return result

    if operation == "install":
        return await asyncio.to_thread(bridge_install.install)

    if operation == "status":
        alive = await bridge_available(bridge, cfg)
        plugin = await asyncio.to_thread(bridge_install.state)
        mode = "hands_in" if alive else "hands_off"
        set_bridge_connected(alive)
        set_execution_mode(alive)
        return {
            "success": True,
            "status": "connected" if alive else "disconnected",
            "mode": mode,
            "bridge_port": cfg.bridge_port,
            "bridge_host": cfg.bridge_host,
            "bridge_plugin": "Filters > Development > MCP > Start MCP Bridge",
            "plugin": plugin,
            "next_step": bridge_install.next_step(plugin, alive),
            "message": f"GIMP bridge is {'connected' if alive else 'offline'} ({mode})",
        }

    if operation == "ping":
        alive = await bridge_available(bridge, cfg)
        if not alive:
            return {
                "success": False,
                "error": "GIMP Live Bridge offline",
                "hint": "Start MCP Bridge inside GIMP or use hands_off batch tools",
            }
        result = await execute_bridge_python("pass  # gimp_bridge ping", bridge=bridge, config=cfg)
        if result.get("error"):
            return {"success": False, "error": result["error"]}
        return {"success": True, "message": "GIMP bridge ping OK", "bridge_result": result.get("result")}

    if operation == "list_open_images":
        if not await bridge_available(bridge, cfg):
            return {
                "success": False,
                "error": "GIMP Live Bridge required for list_open_images",
                "hint": "Start MCP Bridge in GIMP or use gimp_file_tool on disk paths",
            }

        payload = await _run_live(bridge, cfg, "list_images", {})
        if not payload["success"]:
            return {"success": False, "error": payload["error"], "mode": "live"}
        images = payload["result"]
        return {"success": True, "mode": "live", "data": {"images": images["items"], "count": images["count"]}}

    return {
        "success": False,
        "error": f"Unknown operation: {operation}",
        "available_operations": ["status", "install", "execution_mode", "ping", "list_open_images"],
    }


async def get_state_snapshot(
    *,
    max_size: int = 1024,
    region: dict[str, int] | None = None,
    image_id: int | None = None,
    input_path: str | None = None,
    interaction_manager: GimpInteractionManager | None = None,
    config: GimpConfig | None = None,
) -> dict[str, Any]:
    """Return a base64 PNG of the open GIMP image, or of the file input_path.

    Ported from the maorcc/gimp-mcp pattern - enables the AI to "see"
    the current image mid-workflow without saving to disk.
    Optional region crops to (x, y, width, height) for detail inspection.
    A file does not need the live bridge: a headless GIMP can read it.

    ## Return Format
    {"success": true, "image_base64": "...", "mime_type": "image/png"}

    ## Examples
    get_state_snapshot(max_size=512)
    get_state_snapshot(region={"x": 140, "y": 80, "width": 240, "height": 300})
    """
    cfg = config or (interaction_manager.config if interaction_manager else GimpConfig())
    bridge = get_bridge_wrapper(cfg)
    if input_path:
        source = Path(input_path).resolve()
        if not source.is_file():
            return {"success": False, "error": f"File not found: {input_path}"}
    elif not await bridge_available(bridge, cfg):
        return {
            "success": False,
            "error": "GIMP Live Bridge required for snapshot",
            "hint": "Start MCP Bridge in GIMP: Filters > Development > MCP > Start MCP Bridge",
        }
    with tempfile.TemporaryDirectory() as folder:
        png = Path(folder) / "snapshot.png"
        params = {"png_path": str(png), "max_size": max_size, "region": region, "image_id": image_id}
        if input_path:
            payload = await run_in_gimp(interaction_manager, "snapshot", params | {"input_path": str(source)})
        else:
            payload = await _run_live(bridge, cfg, "snapshot", params)
        if not payload["success"]:
            return {"success": False, "error": payload["error"]}
        encoded = base64.b64encode(png.read_bytes()).decode("ascii")
    return {"success": True, "image_base64": encoded, "mime_type": "image/png", "max_size": max_size, "region": region, **payload["result"]}


async def gimp_render(
    operation: RenderOperation,
    *,
    output_path: str | None = None,
    include_base64: bool = False,
    width: int | None = None,
    height: int | None = None,
    interaction_manager: GimpInteractionManager | None = None,
    config: GimpConfig | None = None,
) -> dict[str, Any]:
    """Agent vision capture from GIMP (live bridge first).

    Operations:
        bridge_status - quick connectivity check
        capture_active - export active image to PNG (output_path required)
        get_image_summary - open document dimensions/count
    """
    cfg = config or (interaction_manager.config if interaction_manager else GimpConfig())
    bridge = get_bridge_wrapper(cfg)

    if operation == "bridge_status":
        alive = await bridge_available(bridge, cfg)
        return {
            "success": True,
            "bridge_connected": alive,
            "bridge_port": cfg.bridge_port,
            "mode": "hands_in" if alive else "hands_off",
        }

    if operation == "get_image_summary":
        return await gimp_bridge(
            "list_open_images",
            interaction_manager=interaction_manager,
            config=cfg,
        )

    if operation != "capture_active":
        return {
            "success": False,
            "error": f"Unknown operation: {operation}",
            "available_operations": ["bridge_status", "capture_active", "get_image_summary"],
        }

    if not output_path:
        return {"success": False, "error": "output_path required for capture_active"}

    path = Path(output_path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return {"success": False, "error": f"Cannot create output directory: {exc}"}

    alive = await bridge_available(bridge, cfg)
    if not alive:
        return {
            "success": False,
            "error": "GIMP Live Bridge required for capture_active",
            "hint": "Start MCP Bridge in GIMP or export via gimp_file_tool on disk paths",
        }

    payload_live = await _run_live(bridge, cfg, "snapshot", {"png_path": str(path.resolve())})
    if not payload_live["success"]:
        return {"success": False, "error": payload_live["error"], "mode": "live"}

    if not path.is_file():
        return {
            "success": False,
            "error": "Bridge reported success but capture file was not written",
            "output_path": str(path),
        }

    payload: dict[str, Any] = {
        "success": True,
        "mode": "live",
        "operation": operation,
        "output_path": str(path),
        **payload_live["result"],
    }

    if include_base64:
        try:
            payload["image_base64"] = base64.b64encode(path.read_bytes()).decode("ascii")
            payload["mime_type"] = "image/png"
        except OSError as exc:
            logger.warning("Failed to read capture for base64: %s", exc)
            payload["base64_error"] = str(exc)

    return payload
