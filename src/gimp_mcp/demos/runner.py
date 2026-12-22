"""Run a demo one step at a time and keep a picture of every state."""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import shutil
import tempfile
import time
import uuid
from collections import OrderedDict
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import httpx
from PIL import Image

from .store import SAMPLES_DIR, DemoError

logger = logging.getLogger(__name__)

MAX_RUNS = 20
PREVIEW_SIZE = 1200
# Pillow cannot render these; GIMP does.
GIMP_FORMATS = {".xcf", ".psd", ".psb"}

# Calls a tool; returns its decoded result and whether MCP flagged an error.
CallTool = Callable[[str, dict[str, Any]], Awaitable[tuple[Any, bool]]]


def fill(value: Any, places: dict[str, str]) -> Any:
    """Replace {input}, {previous} and {out} everywhere in the parameters."""
    if isinstance(value, str):
        for mark, path in places.items():
            value = value.replace(mark, path)
        return value
    if isinstance(value, list):
        return [fill(v, places) for v in value]
    if isinstance(value, dict):
        return {k: fill(v, places) for k, v in value.items()}
    return value


class DemoRun:
    """One run: a working folder, the next step and what happened so far."""

    def __init__(self, demo: dict[str, Any], input_path: str | None, call_tool: CallTool):
        self.id = uuid.uuid4().hex
        self.demo = demo
        self.steps = demo["steps"]
        self.call_tool = call_tool
        source = Path(input_path or demo.get("input_path") or SAMPLES_DIR / demo["sample"]).resolve()
        if not source.is_file():
            raise DemoError(f"Input image not found: {source}")
        self.input = self.previous = str(source)
        self.folder = Path(tempfile.mkdtemp(prefix="gimp_demo_"))
        (self.folder / "out").mkdir()
        self.previews: dict[tuple[str, int], str] = {}
        self.results: list[dict[str, Any]] = []
        self.lock = asyncio.Lock()

    @property
    def next_step(self) -> int:
        """Index of the step to run: a failed step stays the next one."""
        return sum(r["success"] for r in self.results)

    def url(self, name: str) -> str:
        return f"/api/demos/runs/{self.id}/images/{name}"

    def image_file(self, name: str) -> Path:
        if name not in self.previews.values():
            raise DemoError("Image not found", 404)
        return self.folder / name

    def result_file(self) -> Path:
        if self.previous == self.input:
            raise DemoError("This run has not written an image yet", 409)
        return Path(self.previous)

    async def preview(self, path: str) -> str | None:
        """URL of a PNG that a browser can show, or None when the file is no image."""
        file = Path(path)
        if not file.is_file():
            return None
        key = (str(file), file.stat().st_mtime_ns)
        if key not in self.previews:
            name = f"preview_{len(self.previews)}.png"
            try:
                if file.suffix.lower() in GIMP_FORMATS:
                    shot, _error = await self.call_tool("gimp_snapshot_tool", {"input_path": path, "max_size": PREVIEW_SIZE})
                    (self.folder / name).write_bytes(base64.b64decode(shot["image_base64"]))
                else:
                    await asyncio.to_thread(_shrink, file, self.folder / name)
            except Exception as exc:
                logger.warning("No preview of %s: %s", path, exc)
                return None
            self.previews[key] = name
        return self.url(self.previews[key])

    async def start(self) -> dict[str, Any]:
        image = await self.preview(self.input)
        if image is None:
            raise DemoError(f"This is not an image that can be shown: {self.input}")
        return {"run_id": self.id, "demo": self.demo, "input_path": self.input, "output_dir": str(self.folder / "out"), "image": image}

    async def step(self, index: int) -> dict[str, Any]:
        """Run the next step, or a failed one again. index guards against double clicks."""
        if self.lock.locked():
            raise DemoError("A step is still running", 409)
        async with self.lock:
            if index != self.next_step or index >= len(self.steps):
                raise DemoError(f"Step {index + 1} is not the next step of this run", 409)
            if self.results and not self.results[-1]["success"]:
                self.results.pop()
            entry = await self._run(index)
            self.results.append(entry)
            return entry

    async def _run(self, index: int) -> dict[str, Any]:
        step = self.steps[index]
        params = fill(step["params"], {"{input}": self.input, "{previous}": self.previous, "{out}": str(self.folder / "out")})
        before = await self.preview(str(params.get("input_path") or params.get("image_path") or self.previous))
        start = time.perf_counter()
        try:
            data, is_error = await self.call_tool(step["tool"], params)
        except Exception as exc:
            logger.warning("Demo step %s failed: %s", step["label"], exc)
            data, is_error = {"error": str(exc)}, True
        seconds = round(time.perf_counter() - start, 2)
        result = data if isinstance(data, dict) else {"output": data}
        success = not is_error and result.get("success") is True

        after = None
        output = params.get("output_path")
        if success and result.get("image_base64"):
            name = f"snapshot_{index}.png"
            (self.folder / name).write_bytes(base64.b64decode(result["image_base64"]))
            self.previews[(name, index)] = name
            after = self.url(name)
        elif success and output and Path(output).is_file():
            after = await self.preview(output)
            self.previous = output
        return {
            "index": index,
            "label": step["label"],
            "tool": step["tool"],
            "params": params,
            "success": success,
            "error": None if success else str(result.get("error") or result.get("message") or "The tool returned an error"),
            "result": {k: v for k, v in result.items() if k != "image_base64"},
            "before": before,
            "after": after,
            "seconds": seconds,
        }

    async def send_to_depot(self) -> dict[str, Any]:
        """Upload the latest image of this run to depot-mcp."""
        file = self.result_file()
        base = os.environ.get("DEPOT_MCP_URL", "http://127.0.0.1:10727").rstrip("/")
        name = f"{self.demo['id']}-{self.id[:6]}{file.suffix}"
        content = await asyncio.to_thread(file.read_bytes)
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                reply = await client.post(f"{base}/api/v1/depot/upload", files={"file": (name, content)}, data={"tags": f"gimp-mcp,demo,{self.demo['id']}"})
                reply.raise_for_status()
                body = reply.json()
        except httpx.ConnectError as exc:
            raise DemoError(f"depot-mcp is not running at {base}. Start it and send the image again", 503) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise DemoError(f"depot-mcp did not accept the image: {exc}", 502) from exc
        if not body.get("success"):
            raise DemoError(f"depot-mcp did not accept the image: {body.get('error') or body}", 502)
        return {"file_id": body.get("file_id"), "filename": body.get("filename", name), "depot_url": base}


def _shrink(source: Path, target: Path) -> None:
    with Image.open(source) as img:
        picture = img.convert("RGBA" if "A" in img.getbands() or "transparency" in img.info else "RGB")
    picture.thumbnail((PREVIEW_SIZE, PREVIEW_SIZE))
    picture.save(target)


class Runs:
    """The latest runs. Older ones are forgotten together with their folder."""

    def __init__(self) -> None:
        self._runs: OrderedDict[str, DemoRun] = OrderedDict()

    def add(self, run: DemoRun) -> None:
        self._runs[run.id] = run
        while len(self._runs) > MAX_RUNS:
            _id, old = self._runs.popitem(last=False)
            shutil.rmtree(old.folder, ignore_errors=True)

    def get(self, run_id: str) -> DemoRun:
        if run_id not in self._runs:
            raise DemoError("This run has ended. Start the demo again", 404)
        return self._runs[run_id]
