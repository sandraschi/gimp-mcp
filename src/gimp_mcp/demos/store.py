"""Demo definitions: the built-in list and a folder with one JSON file per saved demo."""

from __future__ import annotations

import json
import os
import re
from collections.abc import Collection
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
SAMPLES_DIR = HERE / "samples"
BUILTIN_FILE = HERE / "builtin.json"
MAX_STEPS = 30
_ID = re.compile(r"[a-z0-9_-]{1,80}")


class DemoError(Exception):
    """A request that cannot be done, with the HTTP status that fits."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def saved_dir() -> Path:
    """Outside the repo, so that updates never touch it."""
    return Path(os.environ.get("GIMP_MCP_DEMOS_DIR") or Path.home() / ".gimp-mcp" / "demos")


def samples() -> list[str]:
    return sorted(p.name for p in SAMPLES_DIR.iterdir() if p.suffix == ".jpg")


def _builtin() -> list[dict[str, Any]]:
    return [{**demo, "builtin": True} for demo in json.loads(BUILTIN_FILE.read_text(encoding="utf-8"))]


def _read_saved(path: Path) -> dict[str, Any]:
    """A file that someone broke by hand is still listed, so that it can be deleted."""
    try:
        demo = clean(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, DemoError) as exc:
        demo = {"name": path.stem, "description": "", "steps": [], "error": f"Cannot read {path}: {exc}"}
    return {**demo, "id": path.stem, "builtin": False}


def list_demos() -> list[dict[str, Any]]:
    folder = saved_dir()
    saved = [_read_saved(p) for p in folder.glob("*.json") if _ID.fullmatch(p.stem)] if folder.is_dir() else []
    return _builtin() + sorted(saved, key=lambda demo: demo["name"].lower())


def get_demo(demo_id: str) -> dict[str, Any]:
    for demo in list_demos():
        if demo["id"] == demo_id:
            return demo
    raise DemoError(f"Demo '{demo_id}' not found", 404)


def clean(body: Any, tools: Collection[str] | None = None) -> dict[str, Any]:
    """Check a definition and return only the fields that belong to it."""
    if not isinstance(body, dict):
        raise DemoError("A demo must be a JSON object")
    name = body.get("name")
    if not isinstance(name, str) or not name.strip():
        raise DemoError("The demo needs a name")
    demo: dict[str, Any] = {"name": name.strip()[:80], "description": str(body.get("description") or "").strip()[:500]}

    if body.get("input_path"):
        demo["input_path"] = str(body["input_path"])
    elif body.get("sample") in samples():
        demo["sample"] = body["sample"]
    else:
        raise DemoError(f"The demo needs input_path or one of the sample images: {', '.join(samples())}")

    steps = body.get("steps")
    if not isinstance(steps, list) or not 1 <= len(steps) <= MAX_STEPS:
        raise DemoError(f"The demo needs 1 to {MAX_STEPS} steps")
    demo["steps"] = []
    for number, step in enumerate(steps, 1):
        if not isinstance(step, dict) or not isinstance(step.get("tool"), str) or not isinstance(step.get("params"), dict):
            raise DemoError(f"Step {number} needs a tool name and a params object")
        if tools is not None and step["tool"] not in tools:
            raise DemoError(f"Step {number}: there is no tool named '{step['tool']}'")
        label = str(step.get("label") or "").strip()[:200] or step["tool"]
        demo["steps"].append({"label": label, "tool": step["tool"], "params": step["params"]})
    return demo


def _write(demo_id: str, demo: dict[str, Any]) -> dict[str, Any]:
    folder = saved_dir()
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{demo_id}.json"
    draft = target.with_suffix(".tmp")
    draft.write_text(json.dumps(demo, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    draft.replace(target)
    return get_demo(demo_id)


def create(body: Any, tools: Collection[str]) -> dict[str, Any]:
    demo = clean(body, tools)
    base = re.sub(r"[^a-z0-9]+", "-", demo["name"].lower()).strip("-")[:60] or "demo"
    taken = {d["id"] for d in _builtin()} | {p.stem.lower() for p in saved_dir().glob("*.json")}
    demo_id, number = base, 2
    while demo_id in taken:
        demo_id, number = f"{base}-{number}", number + 1
    return _write(demo_id, demo)


def _own(demo_id: str) -> dict[str, Any]:
    demo = get_demo(demo_id)
    if demo["builtin"]:
        raise DemoError("Built-in demos cannot be changed. Duplicate it to get your own copy", 403)
    return demo


def update(demo_id: str, body: Any, tools: Collection[str]) -> dict[str, Any]:
    _own(demo_id)
    return _write(demo_id, clean(body, tools))


def duplicate(demo_id: str, tools: Collection[str]) -> dict[str, Any]:
    demo = get_demo(demo_id)
    return create({**demo, "name": f"{demo['name'][:70]} (copy)"}, tools)


def delete(demo_id: str) -> None:
    _own(demo_id)
    (saved_dir() / f"{demo_id}.json").unlink()
