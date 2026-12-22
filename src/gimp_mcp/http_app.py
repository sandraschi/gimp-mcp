"""
ASGI app for uvicorn (webapp/start.ps1).

Uses: uvicorn gimp_mcp.http_app:app --host 127.0.0.1 --port <BackendPort>

Registers FastMCP 3.2 surface (prompts, resources, skills, prefab) via
:class:`~gimp_mcp.server.GimpMcpServer`, then exposes custom /api/* routes.
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from pydantic import BaseModel, Field
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from . import __version__
from .config import GimpConfig
from .demos.api import register_demo_routes
from .gimp_detector import GimpDetector
from .server import GimpMcpServer
from .sota_registration import _fastmcp_version, get_sota_feature_manifest
from .tools.bridge_tools import gimp_bridge
from .utils.telemetry import (
    init_metrics,
    install_tool_call_wrapper,
    metrics_content_type,
    metrics_enabled,
    render_metrics,
    start_metrics_server,
)

logger = logging.getLogger(__name__)

if os.getenv("GIMP_MCP_LOG_FORMAT", "").strip().lower() == "json":
    try:
        from .utils.structured_logging import configure_json_logging

        configure_json_logging()
    except Exception as exc:
        logger.warning("JSON logging setup failed: %s", exc)

try:
    from .ai_image import get_available_providers, get_settings_status, update_settings

    _AI_AVAILABLE = True
except ImportError:
    _AI_AVAILABLE = False

try:
    from .local_llm import chat as _llm_chat
    from .local_llm import detect as _llm_detect
    from .local_llm import suggest_gimp_ops, understand_image
    from .local_llm import update_settings as _llm_update_settings

    _LLM_AVAILABLE = True
except ImportError:
    _LLM_AVAILABLE = False

# Without a path to GIMP nothing works while its window is closed.
_config = GimpConfig(gimp_executable=GimpDetector().detect_gimp_installation())
_mcp = FastMCP(
    name="gimp-mcp",
    version="4.6.0",
    instructions=("GIMP MCP - FastMCP 3.2 SOTA. Portmanteau tools + sampling + prompts + resources + skill://gimp-expert/SKILL.md. Prefer allowed_directories-safe paths."),
    strict_input_validation=True,
    mask_error_details=True,
    client_log_level="info",
)

# CORS for webapp + Tauri WebView
from starlette.middleware.cors import CORSMiddleware as _CORSMiddleware

_mcp.http_app().add_middleware(
    _CORSMiddleware,
    allow_origins=[
        "http://localhost:10772",
        "http://127.0.0.1:10772",
        "tauri://localhost",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ],
    allow_origin_regex=r"https?://(?:[a-zA-Z0-9-]+\.ts\.net|.*?\.tail-[a-f0-9]+\.ts\.net|tauri\.localhost|localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|100\.\d{1,3}\.\d{1,3}\.\d{1,3})(?::\d+)?$|^tauri://localhost$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
_gimp_server = GimpMcpServer(_config)
_gimp_server.register_tools(_mcp)

init_metrics()
install_tool_call_wrapper(_mcp)
if metrics_enabled():
    start_metrics_server()

_SKILLS_DIR = Path(__file__).resolve().parent.parent / "skills"


def _health() -> dict[str, Any]:
    return {
        "status": "healthy",
        "server_name": "gimp-mcp",
        "version": __version__,
        "fastmcp": _fastmcp_version(),
        "sota": get_sota_feature_manifest(),
        "stack": "GimpMcpServer (plugin tools); use `gimp-mcp` CLI for portmanteau + agentic",
    }


@_mcp.custom_route("/api/health", methods=["GET"])
async def _api_health(_request: Request) -> Response:
    return JSONResponse(_health())


@_mcp.custom_route("/api/status", methods=["GET"])
async def _api_status(_request: Request) -> Response:
    """Health plus the state of GIMP and its bridge, which takes longer to find out."""
    bridge = await gimp_bridge("status", config=_config)
    alive = bridge["status"] == "connected"
    return JSONResponse(
        {
            **_health(),
            "live_mode": {"mode": "live" if alive else "headless", "details": bridge["message"]},
            "config": {"gimp_executable": bridge["plugin"]["gimp_executable"]},
            "bridge": {"connected": alive, "next_step": bridge["next_step"], **bridge["plugin"]},
        }
    )


@_mcp.custom_route("/api/sota", methods=["GET"])
async def _api_sota(_request: Request) -> Response:
    return JSONResponse(get_sota_feature_manifest())


@_mcp.custom_route("/api/skills", methods=["GET"])
async def _api_skills_list(_request: Request) -> Response:
    skills = []
    if _SKILLS_DIR.is_dir():
        for skill_dir in _SKILLS_DIR.iterdir():
            if skill_dir.is_dir():
                skill_md = skill_dir / "SKILL.md"
                skills.append(
                    {
                        "name": skill_dir.name,
                        "uri": f"skill://{skill_dir.name}/SKILL.md",
                        "has_content": skill_md.is_file(),
                    }
                )
    return JSONResponse({"skills": skills})


async def _call_tool_data(tool: str, params: dict[str, Any]) -> tuple[Any, bool]:
    """Call an MCP tool in this process; return its decoded result and error flag."""
    result = await _mcp.call_tool(tool, params)
    mcp_result = result.to_mcp_result()
    is_error = False
    if isinstance(mcp_result, tuple) and len(mcp_result) >= 2:
        content_list = mcp_result[0]
        is_error = mcp_result[1] is True
    else:
        content_list = getattr(result, "content", [])
    if not content_list:
        return None, is_error
    text = getattr(content_list[0], "text", str(content_list[0]))
    try:
        return json.loads(text), is_error
    except Exception:
        return {"output": text}, is_error


register_demo_routes(_mcp, _call_tool_data)


@_mcp.custom_route("/api/skills/{skill_name:str}", methods=["GET"])
async def _api_skill_content(request: Request) -> Response:
    skill_name = request.path_params["skill_name"]
    skill_md = _SKILLS_DIR / skill_name / "SKILL.md"
    if not skill_md.is_file():
        return Response(status_code=404)
    content = skill_md.read_text(encoding="utf-8")
    return JSONResponse(
        {
            "name": skill_name,
            "uri": f"skill://{skill_name}/SKILL.md",
            "content": content,
        }
    )


async def _tool_list() -> list[dict[str, Any]]:
    return [{"name": t.name, "description": t.description or "", "inputSchema": t.parameters} for t in await _mcp.list_tools()]


@_mcp.custom_route("/api/tools", methods=["GET"])
async def _api_tools_list(_request: Request) -> Response:
    tools = await _tool_list()
    return JSONResponse({"tools": tools, "count": len(tools)})


@_mcp.custom_route("/api/settings", methods=["GET"])
async def _api_settings_get(_request: Request) -> Response:
    if not _AI_AVAILABLE:
        return JSONResponse({"providers": {}, "available": False})
    return JSONResponse(
        {
            "providers": get_settings_status(),
            "available": get_available_providers(),
        }
    )


@_mcp.custom_route("/api/settings", methods=["POST"])
async def _api_settings_set(request: Request) -> Response:
    body = await request.json()
    provider = body.get("provider")
    api_key = body.get("api_key")
    scope = body.get("scope", "ai")

    if scope == "local_llm":
        if not _LLM_AVAILABLE:
            return JSONResponse({"error": "Local LLM module not available"}, status_code=500)
        _llm_update_settings(provider or "disabled", body.get("model", ""))
        detect_result = await _llm_detect()
        return JSONResponse({"success": True, "local_llm": {"provider": provider, "model": body.get("model", "")}, "detected": detect_result})

    if not _AI_AVAILABLE:
        return JSONResponse({"error": "AI module not available"}, status_code=500)
    if not provider or not api_key:
        return JSONResponse({"error": "provider and api_key required"}, status_code=400)
    update_settings(provider, api_key)
    return JSONResponse({"success": True, "providers": get_settings_status(), "available": get_available_providers()})


@_mcp.custom_route("/api/llm/detect", methods=["GET"])
async def _api_llm_detect(_request: Request) -> Response:
    if not _LLM_AVAILABLE:
        return JSONResponse({"error": "Local LLM module not available"}, status_code=500)
    result = await _llm_detect()
    return JSONResponse(result)


@_mcp.custom_route("/api/llm/chat", methods=["POST"])
async def _api_llm_chat(request: Request) -> Response:
    if not _LLM_AVAILABLE:
        return JSONResponse({"error": "Local LLM module not available"}, status_code=500)
    body = await request.json()
    messages = body.get("messages", [])
    image_path = body.get("image_path")
    provider = body.get("provider")
    model = body.get("model")
    result = await _llm_chat(messages, image_path=image_path, provider=provider, model=model)
    return JSONResponse({"reply": result})


@_mcp.custom_route("/api/llm/understand", methods=["POST"])
async def _api_llm_understand(request: Request) -> Response:
    if not _LLM_AVAILABLE:
        return JSONResponse({"error": "Local LLM module not available"}, status_code=500)
    body = await request.json()
    image_path = body.get("image_path", "")
    instruction = body.get("instruction", "Describe this image in detail.")
    result = await understand_image(image_path, instruction)
    return JSONResponse({"description": result})


@_mcp.custom_route("/api/llm/suggest", methods=["POST"])
async def _api_llm_suggest(request: Request) -> Response:
    if not _LLM_AVAILABLE:
        return JSONResponse({"error": "Local LLM module not available"}, status_code=500)
    body = await request.json()
    image_path = body.get("image_path", "")
    request_text = body.get("request", "")
    ops = await suggest_gimp_ops(image_path, request_text)
    return JSONResponse({"operations": ops})


@_mcp.custom_route("/api/generate", methods=["POST"])
async def _api_generate(request: Request) -> Response:
    if not _AI_AVAILABLE:
        return JSONResponse({"error": "AI module not available", "success": False}, status_code=500)
    from .ai_image import generate as ai_generate

    body = await request.json()
    provider = body.get("provider", "gemini")
    prompt = body.get("prompt", "")
    if not prompt:
        return JSONResponse({"success": False, "error": "prompt is required"})
    result = await ai_generate(
        provider=provider,
        prompt=prompt,
        width=body.get("width", 1024),
        height=body.get("height", 1024),
        quality=body.get("quality", "standard"),
        style=body.get("style", "photorealistic"),
    )
    return JSONResponse(result)


@_mcp.custom_route("/api/metrics", methods=["GET"])
async def _api_metrics(_request: Request) -> Response:
    return Response(content=render_metrics(), media_type=metrics_content_type())


@_mcp.custom_route("/metrics", methods=["GET"])
async def _metrics(_request: Request) -> Response:
    return Response(content=render_metrics(), media_type=metrics_content_type())


class ToolCallReq(BaseModel):
    tool: str
    params: dict = Field(default_factory=dict)


@_mcp.custom_route("/api/v1/tool", methods=["POST"])
async def _api_v1_tool(request: Request) -> Response:
    """Bridge endpoint for webapp Agent Tools to call MCP tools."""
    try:
        body = ToolCallReq.model_validate(await request.json())
    except Exception as exc:
        return JSONResponse({"success": False, "error": f"Invalid request: {exc}"}, status_code=400)

    if not body.tool:
        return JSONResponse({"success": False, "error": "Missing tool name"}, status_code=400)

    try:
        data, is_error = await _call_tool_data(body.tool, body.params)
    except Exception as exc:
        logger.exception("Tool %s failed: %s", body.tool, exc)
        return JSONResponse({"success": False, "error": str(exc), "data": None}, status_code=500)

    tool_failed = isinstance(data, dict) and data.get("success") is False
    return JSONResponse(
        {
            "success": not is_error and data is not None and not tool_failed,
            "data": data,
            "error": (data.get("error") or data.get("message")) if tool_failed else ("Tool returned error" if is_error else None),
        }
    )


@_mcp.custom_route("/api/capabilities", methods=["GET"])
async def _api_capabilities(_request: Request) -> Response:
    """Standard capability shape for fleet webapps (WEBAPP_STANDARDS 1.4)."""
    manifest = get_sota_feature_manifest()
    return JSONResponse(
        {
            "server": "gimp-mcp",
            "version": __version__,
            "transport": ["stdio", "streamable-http", "sse"],
            "tools": manifest.get("tools", []),
            "features": {
                "sampling": True,
                "prompts": True,
                "resources": True,
                "skills": True,
                "prefab": True,
            },
            "endpoints": [
                "/api/health",
                "/api/status",
                "/api/capabilities",
                "/api/skills",
                "/api/tools",
                "/api/demos",
                "/api/llm/detect",
                "/api/llm/chat",
                "/api/v1/tool",
                "/api/v1/diagnostics",
            ],
        }
    )


@_mcp.custom_route("/api/v1/diagnostics", methods=["GET"])
async def _api_v1_diagnostics(_request: Request) -> Response:
    """Full diagnostics for CUA-NSIS smoke testing: tool list, system info, errors."""
    import platform

    tools: Any = []
    try:
        tools = await _tool_list()
    except Exception as exc:
        logger.exception("Diagnostics tool list failed: %s", exc)
        tools = {"error": str(exc)}
    return JSONResponse(
        {
            "server": "gimp-mcp",
            "version": __version__,
            "platform": platform.platform(),
            "python": platform.python_version(),
            "tools": tools,
            "sota": get_sota_feature_manifest(),
            "errors": [],
        }
    )


@_mcp.custom_route("/api/shutdown", methods=["POST"])
async def _api_shutdown(_request: Request) -> Response:
    """Orderly exit for fleet launcher restarts: 200 now, exit 500 ms later."""
    import threading

    def _delayed_exit() -> None:
        logger.info("Shutdown endpoint: exiting on launcher request")
        os._exit(0)

    threading.Timer(0.5, _delayed_exit).start()
    return JSONResponse({"success": True, "message": "gimp-mcp shutting down"})


app = _mcp.http_app()
