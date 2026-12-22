"""
ASGI app for uvicorn (webapp/start.ps1).

Uses: uvicorn gimp_mcp.http_app:app --host 127.0.0.1 --port <BackendPort>

Registers FastMCP 3.2 surface (prompts, resources, skills, prefab) via
:class:`~gimp_mcp.server.GimpMcpServer`, then exposes custom /api/* routes.
"""

from __future__ import annotations

import asyncio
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
from .server import GimpMcpServer
from .sota_registration import _fastmcp_version, get_sota_feature_manifest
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

_config = GimpConfig()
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


@_mcp.custom_route("/api/health", methods=["GET"])
async def _api_health(_request: Request) -> Response:
    return JSONResponse(
        {
            "status": "healthy",
            "server_name": "gimp-mcp",
            "version": __version__,
            "fastmcp": _fastmcp_version(),
            "sota": get_sota_feature_manifest(),
            "stack": "GimpMcpServer (plugin tools); use `gimp-mcp` CLI for portmanteau + agentic",
        }
    )


@_mcp.custom_route("/api/status", methods=["GET"])
async def _api_status(request: Request) -> Response:
    return await _api_health(request)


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


_DEMOS_DIR = Path(__file__).resolve().parent.parent.parent / "demos"


@_mcp.custom_route("/api/demos", methods=["GET"])
async def _api_demos_list(_request: Request) -> Response:
    """List available demo scripts with descriptions and step counts."""
    demos = []
    if _DEMOS_DIR.is_dir():
        import importlib.util

        for py_file in sorted(_DEMOS_DIR.glob("*.py")):
            if py_file.stem.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(py_file.stem, py_file)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                demos.append(
                    {
                        "id": py_file.stem,
                        "description": getattr(mod, "DESCRIPTION", ""),
                        "steps": len(getattr(mod, "STEPS", [])),
                        "file": py_file.name,
                    }
                )
            except Exception as exc:
                demos.append({"id": py_file.stem, "error": str(exc)})
    return JSONResponse({"demos": demos})


@_mcp.custom_route("/api/demos/run", methods=["POST"])
async def _api_demo_run(request: Request) -> Response:
    """Run a demo by name. POST body: {"demo_id": "portrait_retouch"}"""
    body = await request.json()
    demo_id = body.get("demo_id", "") if body else ""
    if not demo_id:
        return JSONResponse({"success": False, "error": "demo_id required"}, status_code=400)

    py_file = _DEMOS_DIR / f"{demo_id}.py"
    if not py_file.is_file():
        return JSONResponse({"success": False, "error": f"Demo '{demo_id}' not found"}, status_code=404)

    import importlib.util
    import json as _json
    import traceback as _tb
    import urllib.request as _ur

    spec = importlib.util.spec_from_file_location(demo_id, py_file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    steps = getattr(mod, "STEPS", [])
    port = os.environ.get("MCP_PORT", "10773")
    api_base = f"http://127.0.0.1:{port}/api/v1/tool"
    results = []

    for step_name, step_label, tool, params in steps:
        try:
            payload = _json.dumps({"tool": tool, "arguments": params}).encode()
            req = _ur.Request(
                api_base,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with await asyncio.to_thread(_ur.urlopen, req, timeout=120) as resp:
                result = _json.loads(resp.read())
            results.append(
                {
                    "step": step_name,
                    "label": step_label,
                    "success": result.get("success", False),
                    "has_snapshot": "image_base64" in result,
                    "result": {k: v for k, v in result.items() if k != "image_base64"},
                }
            )
        except Exception as exc:
            results.append(
                {
                    "step": step_name,
                    "label": step_label,
                    "success": False,
                    "error": str(exc),
                    "traceback": _tb.format_exc(),
                }
            )

    return JSONResponse(
        {
            "success": True,
            "demo_id": demo_id,
            "total_steps": len(steps),
            "completed": len([r for r in results if r.get("success")]),
            "results": results,
        }
    )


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


@_mcp.custom_route("/api/tools", methods=["GET"])
async def _api_tools_list(_request: Request) -> Response:
    tools = []
    exec_layer = _gimp_server.interaction_manager or _gimp_server.cli_wrapper
    if hasattr(exec_layer, "list_operations"):
        tools = await exec_layer.list_operations() if callable(exec_layer.list_operations) else exec_layer.list_operations
    return JSONResponse({"tools": tools if isinstance(tools, list) else [], "count": len(tools) if isinstance(tools, list) else 0})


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
        result = await _mcp.call_tool(body.tool, body.params)
    except Exception as exc:
        logger.exception("Tool %s failed: %s", body.tool, exc)
        return JSONResponse({"success": False, "error": str(exc), "data": None}, status_code=500)

    mcp_result = result.to_mcp_result()
    is_error = False
    content_list: list[Any] = []
    if isinstance(mcp_result, tuple) and len(mcp_result) >= 2:
        content_list = mcp_result[0]
        is_error = mcp_result[1]
    else:
        content_list = getattr(result, "content", [])

    data: Any = None
    if content_list:
        text = getattr(content_list[0], "text", str(content_list[0]))
        try:
            data = json.loads(text)
        except Exception:
            data = {"output": text}

    return JSONResponse(
        {
            "success": not is_error and data is not None,
            "data": data,
            "error": None if not is_error else "Tool returned error",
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
    exec_layer = _gimp_server.interaction_manager or _gimp_server.cli_wrapper
    try:
        if hasattr(exec_layer, "list_operations"):
            tools = await exec_layer.list_operations() if callable(exec_layer.list_operations) else exec_layer.list_operations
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
