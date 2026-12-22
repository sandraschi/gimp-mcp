"""Call the tools the way clients do: through MCP and through the webapp API."""

import asyncio
from pathlib import Path

import pytest
from PIL import Image
from starlette.testclient import TestClient

from gimp_mcp import http_app
from gimp_mcp.main import GimpMCPServer
from gimp_mcp.tools import PORTMANTEAU_TOOLS

DEMOS = Path(__file__).resolve().parent.parent / "demos"
READ_ONLY = {
    "agentic_gimp_workflow",
    "conversational_gimp_assistant",
    "gimp_analysis_tool",
    "gimp_bridge_tool",
    "gimp_live_status",
    "gimp_snapshot_tool",
    "gimp_validation_tool",
}
EXTRA = {
    "resize": {"width": 40, "height": 30},
    "crop": {"width": 40, "height": 30},
    "rotate": {"degrees": 90},
    "scale": {"scale_factor": 0.5},
    "perspective": {"corners": [[0, 0], [79, 5], [79, 55], [0, 59]]},
    "curves": {"control_points": [[0, 0], [0.5, 0.7], [1, 1]]},
}


@pytest.fixture(scope="module")
def stdio():
    server = GimpMCPServer()
    assert asyncio.run(server.initialize())
    return server.mcp


@pytest.fixture
def image(tmp_path):
    path = tmp_path / "in.png"
    img = Image.new("RGB", (80, 60), (200, 40, 40))
    img.paste((20, 90, 200), (20, 15, 60, 45))
    img.save(path)
    return path


def call(app, name, **params):
    return asyncio.run(app.call_tool(name, params)).structured_content


def image_operations():
    names = {"gimp_transform_tool", "gimp_color_tool", "gimp_filter_tool"}
    for tool in PORTMANTEAU_TOOLS:
        if tool["name"] in names:
            for op in tool["operations"]:
                yield pytest.param(tool["name"], op, id=f"{tool['name']}-{op}")


@pytest.mark.parametrize(("tool", "op"), image_operations())
def test_every_image_operation_writes_an_image(stdio, image, tmp_path, tool, op):
    out = tmp_path / "out.png"
    result = call(stdio, tool, operation=op, input_path=str(image), output_path=str(out), **EXTRA.get(op, {}))
    assert result["success"], result
    with Image.open(out) as img:
        img.load()


def test_wrapper_parameters_reach_the_function(stdio, image, tmp_path):
    def run(tool, name, **params):
        out = tmp_path / name
        result = call(stdio, tool, input_path=str(image), output_path=str(out), **params)
        assert result["success"], result
        return Image.open(out)

    assert run("gimp_transform_tool", "a.png", operation="crop", width=40, height=30).size == (40, 30)
    assert run("gimp_transform_tool", "b.png", operation="rotate", degrees=90).size == (60, 80)
    assert run("gimp_transform_tool", "c.png", operation="scale", scale_factor=0.5).size == (40, 30)
    bright = run("gimp_color_tool", "d.png", operation="brightness_contrast", brightness=0.5)
    assert bright.getpixel((0, 0)) == (255, 60, 60)
    reddish = run("gimp_color_tool", "g.png", operation="color_balance", cyan_red=[60, 60, 60])
    assert reddish.getpixel((30, 30))[0] > 20
    tints = [run("gimp_color_tool", f"h{hue}.png", operation="colorize", hue=hue).tobytes() for hue in (0, 120)]
    assert tints[0] != tints[1]
    small = run("gimp_filter_tool", "e.png", operation="blur", radius=1)
    large = run("gimp_filter_tool", "f.png", operation="blur", radius=10)
    assert small.tobytes() != large.tobytes()


def test_file_operations(stdio, image, tmp_path):
    info = call(stdio, "gimp_file_tool", operation="info", input_path=str(image))
    assert (info["success"], info["operation"]) == (True, "info")
    out = tmp_path / "out.jpg"
    params = {"operation": "convert", "input_path": str(image), "output_path": str(out), "progressive": True}
    assert call(stdio, "gimp_file_tool", **params)["success"]
    with Image.open(out) as img:
        assert img.info.get("progressive")
    # The create-only annotation promises that existing files are not replaced.
    assert not call(stdio, "gimp_file_tool", **params)["success"]


@pytest.mark.parametrize("server", ["stdio", "http"])
def test_surface(server, stdio):
    app = stdio if server == "stdio" else http_app._mcp
    tools = asyncio.run(app.list_tools())
    assert {t["name"] for t in PORTMANTEAU_TOOLS} <= {t.name for t in tools}
    assert {t.name for t in tools if t.annotations and t.annotations.readOnlyHint} <= READ_ONLY
    assert asyncio.run(app.list_prompts())
    assert asyncio.run(app.list_resources())


def test_http_reports_tool_failure():
    client = TestClient(http_app.app)
    body = {"tool": "gimp_file_tool", "params": {"operation": "info", "input_path": "missing.png"}}
    reply = client.post("/api/v1/tool", json=body).json()
    assert reply["success"] is False
    assert reply["error"]


@pytest.mark.parametrize("demo", sorted(p.stem for p in DEMOS.glob("*.py")))
def test_demo_runs_or_says_it_cannot(demo, image):
    reply = TestClient(http_app.app).post("/api/demos/run", json={"demo_id": demo, "input_path": str(image)})
    if reply.status_code == 501:
        assert reply.json()["error"].startswith("not_implemented")
    else:
        assert reply.json()["success"], reply.json()


def test_color_balance_treats_the_axes_alike(stdio, tmp_path):
    source, out = tmp_path / "gray.png", tmp_path / "out.png"
    Image.new("RGB", (4, 4), (128, 128, 128)).save(source)
    shift = [10, 10, 10]
    params = {"cyan_red": shift, "magenta_green": shift, "yellow_blue": shift}
    assert call(stdio, "gimp_color_tool", operation="color_balance", input_path=str(source), output_path=str(out), **params)["success"]
    red, green, blue = Image.open(out).getpixel((0, 0))
    assert red == green == blue


def test_tools_endpoint_lists_the_registered_tools():
    client = TestClient(http_app.app)
    reply = client.get("/api/tools").json()
    assert {t["name"] for t in PORTMANTEAU_TOOLS} <= {t["name"] for t in reply["tools"]}
    assert client.get("/api/v1/diagnostics").json()["tools"] == reply["tools"]
