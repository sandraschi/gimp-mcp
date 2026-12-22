"""Run an operation from gimp_ops.py inside GIMP and return its result."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

RESULT_MARKER = "GIMP_RESULT:"


def not_implemented(reason: str) -> str:
    """Error text for an operation that cannot work."""
    return f"not_implemented: {reason}"


def build_code(op: str, params: dict[str, Any]) -> str:
    """Python source that runs one operation. Parameters travel as JSON, never as code."""
    source = Path(__file__).with_name("gimp_ops.py").read_text(encoding="utf-8")
    return f"{source}\n\nrun({op!r}, json.loads({json.dumps(params)!r}))\n"


def parse_output(output: str) -> dict[str, Any]:
    """Read the result line. Output without one means the code did not run to the end."""
    index = output.find(RESULT_MARKER)
    if index < 0:
        return {"success": False, "error": f"GIMP returned no result. Output: {output.strip()[-500:] or 'none'}"}
    try:
        return json.JSONDecoder().raw_decode(output[index + len(RESULT_MARKER) :])[0]
    except json.JSONDecodeError as exc:
        return {"success": False, "error": f"GIMP returned an unreadable result: {exc}"}


async def run_in_gimp(executor: Any, op: str, params: dict[str, Any]) -> dict[str, Any]:
    """Return {"success", "result" or "error", "mode"}; never raises for a GIMP failure."""
    if executor is None:
        return {"success": False, "error": "No GIMP execution layer available", "mode": "offline"}
    try:
        payload = parse_output(await executor.execute_python_fu(build_code(op, params)))
    except Exception as exc:
        payload = {"success": False, "error": f"GIMP execution failed: {exc}"}
    payload["mode"] = getattr(executor, "last_mode", "headless")
    return payload


def file_params(input_path: str | None, output_path: str | None, *, writes: bool, overwrite: bool = False, xcf_only: bool = False) -> dict[str, Any]:
    """Check the paths of a call and return them absolute. Raises ValueError with the reason.

    Without output_path, an XCF input is updated in place. Other formats need an
    output_path, because saving them again loses quality or layers.
    """
    params: dict[str, Any] = {}
    if input_path:
        source = Path(input_path).resolve()
        if not source.is_file():
            raise ValueError(f"File not found: {input_path}")
        params["input_path"] = str(source)
        if writes and not output_path:
            if source.suffix.lower() != ".xcf":
                raise ValueError("output_path is required unless the input is an XCF file")
            params["output_path"] = str(source)
    if writes and output_path:
        target = Path(output_path).resolve()
        if target.exists() and not overwrite:
            raise ValueError(f"Output file exists: {output_path}. Set overwrite=True to replace it.")
        if xcf_only and target.suffix.lower() != ".xcf":
            raise ValueError("The output must be an XCF file: other formats do not store this data")
        target.parent.mkdir(parents=True, exist_ok=True)
        params["output_path"] = str(target)
    return params


def tool_result(operation: str, payload: dict[str, Any], start: float, message: str = "") -> dict[str, Any]:
    """The result shape shared by the portmanteau tools."""
    data = payload.get("result") or {}
    if "mode" in payload:
        data = {**data, "mode": payload["mode"]}
    error = payload.get("error")
    return {
        "success": payload["success"],
        "operation": operation,
        "message": (message or f"{operation} completed") if payload["success"] else f"{operation} failed: {error}",
        "data": data,
        "execution_time_ms": round((time.time() - start) * 1000, 2),
        "error": error,
    }


def failure(operation: str, error: str, start: float) -> dict[str, Any]:
    """Result of a call that never reached GIMP."""
    return tool_result(operation, {"success": False, "error": error}, start)
