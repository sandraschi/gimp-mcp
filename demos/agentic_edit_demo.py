#!/usr/bin/env python3
"""Agentic edit demo: inspect -> edit -> measure -> refine -> export.

Edits image files step by step and measures quality between edits, the way an
agent would check its own work. The edit tools work on files, not on the canvas
of a running GIMP.

Usage:
    python demos/agentic_edit_demo.py <image_path>

Requires: the webapp backend on port 10773. GIMP does not need to be running.
"""

import json
import sys
import tempfile
import urllib.request
from pathlib import Path

MCP_URL = "http://127.0.0.1:10773/api/v1/tool"


def call_tool(tool: str, **kwargs) -> dict:
    payload = {"tool": tool, "params": kwargs}
    req = urllib.request.Request(
        MCP_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        reply = json.loads(resp.read())
    data = reply.get("data") or {}
    return {**data, "success": reply.get("success", False), "error": reply.get("error")}


def quality(path: str) -> str:
    r = call_tool("gimp_analysis_tool", operation="quality", input_path=path)
    return r.get("message") or f"unavailable: {r.get('error')}"


def step(n, label, result):
    status = "OK" if result.get("success") else "WARNING"
    print(f"  {status} [{n}] {label}: {result.get('message', result.get('error', 'done'))}")


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("Usage: python demos/agentic_edit_demo.py <image_path>")
    source = str(Path(sys.argv[1]).resolve())
    out = Path(tempfile.mkdtemp(prefix="gimp_agentic_"))
    levels, boosted, final = (str(out / name) for name in ("1_levels.png", "2_boosted.png", "edited.png"))

    print("GIMP MCP - Agentic Edit Pipeline Demo")
    print(f"  Before: {quality(source)}")

    edits = [
        ("Auto levels", "gimp_color_tool", {"operation": "auto_levels", "input_path": source, "output_path": levels}),
        (
            "Brightness +15%, contrast +25%",
            "gimp_color_tool",
            {"operation": "brightness_contrast", "input_path": levels, "output_path": boosted, "brightness": 0.15, "contrast": 0.25},
        ),
        ("Sharpen", "gimp_filter_tool", {"operation": "sharpen", "input_path": boosted, "output_path": final, "amount": 0.5}),
    ]
    for n, (label, tool, params) in enumerate(edits, 1):
        r = call_tool(tool, **params)
        step(n, label, r)
        if not r.get("success"):
            sys.exit(1)
        print(f"       {quality(params['output_path'])}")

    print(f"Done: {final}")


if __name__ == "__main__":
    main()
