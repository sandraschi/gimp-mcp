"""REST routes of the Demo Studio page."""

from __future__ import annotations

import asyncio
import functools
import json
from collections.abc import Awaitable, Callable
from typing import Any

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response

from . import store
from .runner import CallTool, DemoRun, Runs
from .store import DemoError

Handler = Callable[[Request], Awaitable[Response]]


async def _body(request: Request) -> dict[str, Any]:
    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise DemoError(f"The request is not valid JSON: {exc}") from exc
    if not isinstance(body, dict):
        raise DemoError("The request must be a JSON object")
    return body


def register_demo_routes(mcp: FastMCP, call_tool: CallTool) -> None:
    """Add /api/demos and everything below it."""
    runs = Runs()

    def route(path: str, method: str) -> Callable[[Handler], Handler]:
        def register(handler: Handler) -> Handler:
            @functools.wraps(handler)
            async def answer(request: Request) -> Response:
                try:
                    return await handler(request)
                except DemoError as exc:
                    return JSONResponse({"success": False, "error": str(exc)}, status_code=exc.status)

            return mcp.custom_route(path, methods=[method])(answer)

        return register

    async def tool_names() -> set[str]:
        return {tool.name for tool in await mcp.list_tools()}

    async def start_run(body: dict[str, Any]) -> tuple[DemoRun, dict[str, Any]]:
        if not body.get("demo_id"):
            raise DemoError("demo_id required")
        demo = store.get_demo(str(body["demo_id"]))
        if demo.get("error"):
            raise DemoError(demo["error"])
        run = DemoRun(demo, body.get("input_path"), call_tool)
        runs.add(run)
        return run, await run.start()

    @route("/api/demos", "GET")
    async def list_demos(_request: Request) -> Response:
        return JSONResponse({"demos": store.list_demos(), "samples": store.samples(), "saved_dir": str(store.saved_dir())})

    @route("/api/demos", "POST")
    async def create_demo(request: Request) -> Response:
        demo = store.create(await _body(request), await tool_names())
        return JSONResponse({"success": True, "demo": demo}, status_code=201)

    @route("/api/demos/samples/{name}", "GET")
    async def sample(request: Request) -> Response:
        if request.path_params["name"] not in store.samples():
            raise DemoError("Sample not found", 404)
        return FileResponse(store.SAMPLES_DIR / request.path_params["name"])

    @route("/api/demos/run", "POST")
    async def run_all(request: Request) -> Response:
        """Run a whole demo in one request. Stops at the first step that fails."""
        run, started = await start_run(await _body(request))
        while run.next_step < len(run.steps):
            if not (await run.step(run.next_step))["success"]:
                break
        done = run.next_step
        return JSONResponse({**started, "success": done == len(run.steps), "completed": done, "total_steps": len(run.steps), "results": run.results})

    @route("/api/demos/runs", "POST")
    async def create_run(request: Request) -> Response:
        _run, started = await start_run(await _body(request))
        return JSONResponse({"success": True, **started}, status_code=201)

    @route("/api/demos/runs/{run_id}/step", "POST")
    async def run_step(request: Request) -> Response:
        run = runs.get(request.path_params["run_id"])
        index = (await _body(request)).get("index")
        if type(index) is not int:
            raise DemoError("index of the step required")
        # Shielded: a closed tab must not leave a half-recorded step.
        return JSONResponse(await asyncio.shield(run.step(index)))

    @route("/api/demos/runs/{run_id}/images/{name}", "GET")
    async def run_image(request: Request) -> Response:
        return FileResponse(runs.get(request.path_params["run_id"]).image_file(request.path_params["name"]))

    @route("/api/demos/runs/{run_id}/result", "GET")
    async def run_result(request: Request) -> Response:
        file = runs.get(request.path_params["run_id"]).result_file()
        return FileResponse(file, filename=file.name)

    @route("/api/demos/runs/{run_id}/depot", "POST")
    async def run_to_depot(request: Request) -> Response:
        return JSONResponse({"success": True, **await runs.get(request.path_params["run_id"]).send_to_depot()})

    @route("/api/demos/{demo_id}", "PUT")
    async def update_demo(request: Request) -> Response:
        demo = store.update(request.path_params["demo_id"], await _body(request), await tool_names())
        return JSONResponse({"success": True, "demo": demo})

    @route("/api/demos/{demo_id}", "DELETE")
    async def delete_demo(request: Request) -> Response:
        store.delete(request.path_params["demo_id"])
        return JSONResponse({"success": True})

    @route("/api/demos/{demo_id}/duplicate", "POST")
    async def duplicate_demo(request: Request) -> Response:
        demo = store.duplicate(request.path_params["demo_id"], await tool_names())
        return JSONResponse({"success": True, "demo": demo}, status_code=201)
