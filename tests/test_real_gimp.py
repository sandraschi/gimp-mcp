"""Every GIMP operation, called through MCP against a real GIMP 3.

One headless GIMP serves all tests through the live bridge, so only the first
test pays for the start. Skipped when GIMP is not installed.
"""

import ast
import asyncio
import base64
import io
import json
import os
import socket
import subprocess
import time
from pathlib import Path

import pytest
from PIL import Image

import gimp_mcp
from gimp_mcp.bridge_wrapper import GimpBridgeWrapper
from gimp_mcp.cli_wrapper import GimpCliWrapper
from gimp_mcp.config import GimpConfig
from gimp_mcp.gimp_detector import GimpDetector
from gimp_mcp.interaction_manager import GimpInteractionManager
from gimp_mcp.main import GimpMCPServer
from gimp_mcp.tools import gimp_pdb

GIMP = GimpDetector().detect_gimp_installation()
pytestmark = pytest.mark.skipif(not (GIMP and Path(GIMP).is_file()), reason="GIMP is not installed")
BRIDGE = Path(gimp_mcp.__file__).parent / "plugins" / "gimp_mcp_bridge" / "gimp_mcp_bridge.py"
RED, BLUE = (255, 0, 0), (0, 0, 255)


@pytest.fixture(scope="module")
def bridge():
    """A headless GIMP that runs the serving loop of the bridge plug-in."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    code = f"ns = {{'__name__': 'bridge'}}; exec(open({BRIDGE.as_posix()!r}, encoding='utf-8').read(), ns); ns['serve'](ns['open_listener']({port}))"
    args = [GIMP, "-c", "-d", "-f", "-s", "--batch-interpreter", "python-fu-eval", "-b", code, "--quit"]
    process = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    client = GimpBridgeWrapper(GimpConfig(bridge_port=port))
    deadline = time.time() + 110
    while not asyncio.run(client.is_alive()):
        assert process.poll() is None, "GIMP ended before the bridge was up"
        assert time.time() < deadline, "The bridge did not start"
        time.sleep(0.3)
    yield client
    # Ending the plug-in process lets GIMP reach --quit.
    asyncio.run(client.execute_live_python("import os; os._exit(0)"))
    try:
        process.wait(20)
    except subprocess.TimeoutExpired:
        process.kill()


@pytest.fixture(scope="module")
def app(bridge):
    server = GimpMCPServer()
    assert asyncio.run(server.initialize())
    server.config.bridge_port = bridge.port
    server.interaction_manager.config.bridge_port = bridge.port
    server.interaction_manager.bridge.port = bridge.port
    return server.mcp


@pytest.fixture
def call(app):
    def _call(tool, operation=None, **params):
        if operation:
            params["operation"] = operation
        result = asyncio.run(app.call_tool(tool, params)).structured_content
        assert result.get("mode", result.get("data", {}).get("mode", "live")) == "live", result
        return result

    return _call


@pytest.fixture
def ok(call):
    def _ok(tool, operation=None, **params):
        result = call(tool, operation, **params)
        assert result["success"], result
        return result.get("data", result)

    return _ok


@pytest.fixture
def png(tmp_path):
    path = tmp_path / "in \u00fc'.png"
    img = Image.new("RGB", (40, 30), RED)
    img.paste(BLUE, (20, 0, 40, 30))
    img.save(path)
    return str(path)


@pytest.fixture
def xcf(ok, png, tmp_path):
    """Two layers: "Top" (white) above the photo."""
    path = str(tmp_path / "work.xcf")
    ok("gimp_layer_tool", "create", input_path=png, output_path=path, layer_name="Top", fill_color="white")
    return path


@pytest.fixture
def opened(ok, bridge, xcf):
    """An image that stays open in GIMP. Yields its ID."""
    code = f"from gi.repository import Gio; print(Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path({xcf!r})).get_id())"
    image_id = int(asyncio.run(bridge.execute_live_python(code))["stdout"])
    yield image_id
    asyncio.run(bridge.execute_live_python(f"Gimp.Image.get_by_id({image_id}).delete()"))


def pixel(path, xy):
    with Image.open(path) as img:
        return img.convert("RGB").getpixel(xy)


# --- GEGL, G'MIC and PDB ---


def test_gegl_list(ok):
    data = ok("gimp_gegl_tool", "list_ops")
    assert "gegl:gaussian-blur" in data["operations"]
    assert data["count"] > 100


def test_gegl_apply_changes_the_picture(ok, png, tmp_path):
    out = str(tmp_path / "out.png")
    ok("gimp_gegl_tool", "apply", operation_name="gegl:invert-gamma", input_path=png, output_path=out)
    assert pixel(out, (5, 5)) == (0, 255, 255)
    blurred = str(tmp_path / "blur.png")
    data = ok("gimp_gegl_tool", "apply", operation_name="gaussian-blur", config_string='{"std-dev-x": 5, "std_dev_y": 5.5}', input_path=png, output_path=blurred)
    assert (data["settings"]["std-dev-x"], data["settings"]["std-dev-y"]) == (5, 5.5)
    assert 20 < pixel(blurred, (20, 15))[0] < 235


def test_gegl_filter_stays_editable_in_xcf_unless_merged(ok, xcf):
    params = {"operation_name": "sepia", "input_path": xcf, "layer_index": 1}
    ok("gimp_gegl_tool", "apply", **params)
    info = ok("gimp_layer_tool", "info", input_path=xcf, output_path=xcf)
    assert [layer["filters"] for layer in info["layers"]] == [[], ["gegl:sepia"]]
    ok("gimp_gegl_tool", "apply", merge=True, **params)
    info = ok("gimp_layer_tool", "info", input_path=xcf, output_path=xcf)
    assert [layer["filters"] for layer in info["layers"]] == [[], []]


@pytest.mark.parametrize(
    ("name", "settings", "message"),
    [
        ("gausian-blur", "{}", "gegl:gaussian-blur"),
        ("gaussian-blur", '{"radius": 5}', "std-dev-x"),
        ("gaussian-blur", '{"filter": "nope"}', "does not accept"),
        ("gaussian-blur", '{"std-dev-x": -5}', "std-dev-x"),
        ("gaussian-blur", '{"std-dev-x": "wide"}', "std-dev-x"),
    ],
)
def test_gegl_errors_explain_themselves(call, png, tmp_path, name, settings, message):
    out = tmp_path / "out.png"
    result = call("gimp_gegl_tool", "apply", operation_name=name, config_string=settings, input_path=png, output_path=str(out))
    assert not result["success"]
    assert message in result["error"]
    assert "Traceback" not in result["error"]
    assert not out.exists()


def test_pdb_returns_values(ok, png, xcf):
    version = ok("gimp_pdb_tool", procedure="gimp-version")
    assert version["result"].startswith("3.")
    assert version["values"] == {"version": version["result"]}
    assert ok("gimp_pdb_tool", procedure="gimp_image_get_width", args=["$image"], input_path=png)["result"] == 40
    layers = ok("gimp_pdb_tool", procedure="gimp-image-get-layers", args=["$image"], input_path=xcf)["result"]
    assert layers[0]["name"] == "Top"
    assert len(ok("gimp_pdb_tool", procedure="gimp-image-get-resolution", args=["$image"], input_path=png)["result"]) == 2


def test_pdb_converts_arguments(ok, png, xcf, tmp_path):
    out = str(tmp_path / "out.png")
    ok("gimp_pdb_tool", procedure="gimp-drawable-invert", args=["$layer", False], input_path=png, output_path=out)
    assert pixel(out, (5, 5)) == (0, 255, 255)
    # Enum by name, then an array of items.
    ok("gimp_pdb_tool", procedure="gimp-layer-set-mode", args=["$layer", "multiply"], input_path=xcf, output_path=xcf, overwrite=True)
    assert ok("gimp_layer_tool", "info", input_path=xcf, output_path=xcf)["layers"][0]["blend_mode"] == "multiply"
    ok("gimp_pdb_tool", procedure="gimp-image-set-selected-layers", args=["$image", "$layers"], input_path=xcf)
    ok("gimp_pdb_tool", procedure="gimp-context-set-foreground", args=["#00ff00"])
    assert ok("gimp_pdb_tool", procedure="gimp-context-get-foreground")["result"] == "#00ff00"
    ok("gimp_pdb_tool", procedure="gimp-image-set-unit", args=["$image", "millimeters"], input_path=png)


@pytest.mark.parametrize(
    ("procedure", "args", "message"),
    [
        ("gimp-versio", [], "gimp-version"),
        ("gimp-image-get-width", [], "image (GimpImage)"),
        ("gimp-image-get-width", [99999], "ID 99999"),
        ("gimp-image-get-width", ["$image", 1, 2], "takes 1 argument"),
        ("gimp-layer-set-mode", ["$layer", "nope"], "GimpLayerMode"),
        ("gimp-context-set-foreground", ["nocolor"], "Unknown color"),
    ],
)
def test_pdb_errors_explain_themselves(call, png, procedure, args, message):
    result = call("gimp_pdb_tool", procedure=procedure, args=args, input_path=png)
    assert not result["success"]
    assert message in result["error"]
    assert "Traceback" not in result["error"]


# --- Color management ---


@pytest.fixture
def icc(tmp_path):
    from PIL import ImageCms

    path = tmp_path / "srgb.icc"
    path.write_bytes(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    return str(path)


def test_color_profiles(ok, png, xcf, icc, tmp_path):
    before = ok("gimp_color_management_tool", "profile_info", input_path=png)
    assert before["profile"] is None
    assert "sRGB" in before["effective_profile"]["label"]
    for op, ext in (("assign_profile", "png"), ("convert_profile", "png"), ("convert_profile", "jpg"), ("convert_profile", "tif"), ("convert_profile", "webp")):
        out = str(tmp_path / f"{op}.{ext}")
        ok("gimp_color_management_tool", op, profile_path=icc, input_path=png, output_path=out)
        assert ok("gimp_color_management_tool", "get_effective_profile", input_path=out)["profile"]["icc_size_bytes"] > 100
    assert ok("gimp_color_management_tool", "simulation_profile", input_path=xcf)["simulation_profile"] is None
    ok("gimp_color_management_tool", "simulation_profile", profile_path=icc, input_path=xcf)
    assert ok("gimp_color_management_tool", "simulation_profile", input_path=xcf)["simulation_profile"]["label"]


def test_broken_profile_is_reported(call, png, tmp_path):
    bad = tmp_path / "bad.icc"
    bad.write_bytes(b"no profile")
    assert not call("gimp_color_management_tool", "assign_profile", profile_path=str(bad), input_path=png, output_path=str(tmp_path / "o.png"))["success"]


# --- Channels ---


def test_channels_in_a_file(ok, call, png, tmp_path):
    path = str(tmp_path / "ch.xcf")
    made = ok("gimp_channel_tool", "create", input_path=png, output_path=path, channel_name="Mask", color="orange", opacity=40)
    assert (made["width"], made["height"], made["color"]) == (40, 30, "#ffa500")
    ok("gimp_channel_tool", "set_color", input_path=path, channel_name="Mask", color="blue")
    ok("gimp_channel_tool", "set_opacity", input_path=path, channel_name="Mask", opacity=75)
    ok("gimp_channel_tool", "set_show_masked", input_path=path, channel_name="Mask", show_masked=True)
    info = ok("gimp_channel_tool", "info", input_path=path, channel_name="Mask")
    assert (info["color"], round(info["opacity"]), info["show_masked"]) == ("#0000ff", 75, True)
    ok("gimp_channel_tool", "duplicate", input_path=path, channel_name="Mask")
    assert ok("gimp_channel_tool", "list", input_path=path)["count"] == 2
    ok("gimp_channel_tool", "delete", input_path=path, channel_name="Mask")
    assert ok("gimp_channel_tool", "list", input_path=path)["count"] == 1
    assert "not found" in call("gimp_channel_tool", "info", input_path=path, channel_name="Mask")["error"]


# --- Open images ---


def test_open_image(ok, call, opened, tmp_path):
    images = ok("gimp_workspace_tool", "list_images")
    assert [(i["id"], i["width"], i["layer_count"]) for i in images["items"]] == [(opened, 40, 2)]
    assert ok("gimp_workspace_tool", "current_image")["image_id"] == opened
    ok("gimp_workspace_tool", "undo_group_start", image_id=opened)
    ok("gimp_workspace_tool", "set_resolution", image_id=opened, xresolution=300, yresolution=150)
    ok("gimp_workspace_tool", "set_unit", image_id=opened, unit=2)
    ok("gimp_workspace_tool", "undo_group_end", image_id=opened)
    assert not call("gimp_workspace_tool", "undo_group_end", image_id=opened)["success"]
    meta = ok("gimp_workspace_tool", "get_metadata", image_id=opened)
    assert (round(meta["resolution_x"]), round(meta["resolution_y"]), meta["unit_name"], meta["base_type"]) == (300, 150, "millimeters", "rgb")
    channel = ok("gimp_channel_tool", "create", image_id=opened, channel_name="Live")
    assert ok("gimp_channel_tool", "info", image_id=opened, channel_id=channel["id"])["name"] == "Live"
    out = str(tmp_path / "live.png")
    ok("gimp_gegl_tool", "apply", operation_name="invert-gamma", image_id=opened, layer_index=0, output_path=out)
    assert pixel(out, (5, 5)) == (0, 0, 0)
    # Saving through a copy leaves the filter on the open image.
    assert ok("gimp_pdb_tool", procedure="gimp-image-get-layers", args=[opened])["result"][0]["name"] == "Top"
    assert "99999" in call("gimp_workspace_tool", "get_metadata", image_id=99999)["error"]


def test_snapshot_leaves_the_image_alone(ok, opened, tmp_path):
    shot = ok("gimp_snapshot_tool", max_size=10, region={"x": 0, "y": 0, "width": 20, "height": 20})
    with Image.open(io.BytesIO(base64.b64decode(shot["image_base64"]))) as img:
        assert img.size == (10, 10)
    assert (shot["width"], shot["height"]) == (10, 10)
    out = tmp_path / "capture.png"
    assert ok("gimp_render_tool", "capture_active", output_path=str(out))["width"] == 40
    assert pixel(out, (5, 5)) == (255, 255, 255)
    summary = ok("gimp_bridge_tool", "list_open_images")
    assert [(i["id"], i["width"], i["height"]) for i in summary["images"]] == [(opened, 40, 30)]
    assert ok("gimp_bridge_tool", "ping")


def test_no_open_image_is_explained(call):
    assert "No image is open" in call("gimp_gegl_tool", "apply", operation_name="sepia")["error"]


def test_metadata_of_a_file(ok, png, tmp_path):
    out = str(tmp_path / "res.png")
    ok("gimp_workspace_tool", "set_resolution", input_path=png, output_path=out, xresolution=300, yresolution=300)
    assert round(ok("gimp_workspace_tool", "get_metadata", input_path=out)["resolution_x"]) == 300
    ok("gimp_workspace_tool", "set_unit", input_path=png, output_path=str(tmp_path / "u.xcf"), unit=2)
    assert ok("gimp_workspace_tool", "get_metadata", input_path=str(tmp_path / "u.xcf"))["unit"] == 2


# --- Layers ---


def test_layers(ok, call, xcf, tmp_path):
    def step(operation, **params):
        data = ok("gimp_layer_tool", operation, input_path=xcf, output_path=xcf, overwrite=True, **params)
        return data["layers"]

    def names(layers):
        return [layer["name"] for layer in layers]

    photo = step("info")[1]["name"]
    assert names(step("duplicate", layer_index=0, layer_name="Copy")) == ["Copy", "Top", photo]
    assert names(step("reorder", layer_index=0, new_position=2)) == ["Top", photo, "Copy"]
    assert names(step("rename", layer_index=2, layer_name="Base")) == ["Top", photo, "Base"]
    changed = step("properties", layer_index=0, opacity=50, blend_mode="multiply", locked=True)[0]
    assert (round(changed["opacity"]), changed["blend_mode"], changed["locked"]) == (50, "multiply", True)
    changed = step("properties", layer_index=0, locked=False)[0]
    assert (round(changed["opacity"]), changed["blend_mode"], changed["locked"]) == (50, "multiply", False)
    assert step("visibility", layer_index=0, visible=False)[0]["visible"] is False
    assert step("visibility", layer_index=0)[0]["visible"] is True
    assert step("create", layer_type="mask", layer_index=0)[0]["has_mask"] is True
    assert names(step("delete", layer_index=2)) == ["Top", photo]
    assert "out of range" in call("gimp_layer_tool", "delete", input_path=xcf, output_path=xcf, overwrite=True, layer_index=9)["error"]
    assert "nothing below" in call("gimp_layer_tool", "merge", input_path=xcf, output_path=xcf, overwrite=True, layer_index=1, merge_down=True)["error"]
    out = str(tmp_path / "flat.png")
    ok("gimp_layer_tool", "flatten", input_path=xcf, output_path=out)
    assert 120 < pixel(out, (5, 5))[0] <= 255
    assert len(step("merge", layer_index=0, merge_down=True)) == 1


def test_merge_visible_and_psd(ok, xcf, tmp_path):
    psd = str(tmp_path / "out.psd")
    ok("gimp_layer_tool", "rename", input_path=xcf, output_path=psd, layer_index=0, layer_name="Renamed")
    assert ok("gimp_layer_tool", "info", input_path=psd, output_path=psd)["layers"][0]["name"] == "Renamed"
    merged = ok("gimp_layer_tool", "merge", input_path=xcf, output_path=str(tmp_path / "m.xcf"), merge_visible=True)
    assert merged["layer_count"] == 1


# --- Paths ---


def test_paths(ok, call, png, tmp_path):
    svg = tmp_path / "in.svg"
    svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" height="30"><path id="Line" d="M 0,15 L 40,15"/></svg>')
    path = str(tmp_path / "p.xcf")
    imported = ok("gimp_paths_tool", "import_svg", image_path=png, output_path=path, svg_path=str(svg))["imported"]
    assert len(imported) == 1
    ok("gimp_paths_tool", "set_name", image_path=path, path_name=imported[0], new_name="Horizon")
    points = ok("gimp_paths_tool", "get_points", image_path=path, path_name="Horizon")
    assert points["point_count"] == 6
    assert points["strokes"][0]["control_points"][0] == [0, 15]
    out = str(tmp_path / "stroked.png")
    ok("gimp_paths_tool", "stroke", image_path=path, output_path=out, path_name="Horizon", line_width=4, color="lime")
    assert pixel(out, (10, 15)) == (0, 255, 0)
    assert pixel(out, (10, 5)) == RED
    exported = tmp_path / "out.svg"
    ok("gimp_paths_tool", "export_svg", image_path=path, svg_path=str(exported))
    assert "Horizon" in exported.read_text()
    ok("gimp_paths_tool", "import_svg", image_path=path, svg_path=str(svg))
    assert ok("gimp_paths_tool", "list", image_path=path)["path_count"] == 2
    ok("gimp_paths_tool", "delete", image_path=path, path_name="Horizon")
    assert ok("gimp_paths_tool", "list", image_path=path)["path_count"] == 1
    assert "not found" in call("gimp_paths_tool", "delete", image_path=path, path_name="Nope")["error"]


# --- Parasites ---


@pytest.mark.parametrize("target", ["image", "drawable"])
def test_parasites(ok, call, xcf, target):
    text = "caf\u00e9 'quoted'\nline 2"
    ok("gimp_parasites_tool", f"attach_{target}", image_path=xcf, parasite_name="note", parasite_data=text)
    assert "note" in [p["name"] for p in ok("gimp_parasites_tool", f"list_{target}", image_path=xcf)["parasites"]]
    assert ok("gimp_parasites_tool", f"get_{target}", image_path=xcf, parasite_name="note")["data"] == text
    ok("gimp_parasites_tool", f"detach_{target}", image_path=xcf, parasite_name="note")
    assert "not found" in call("gimp_parasites_tool", f"get_{target}", image_path=xcf, parasite_name="note")["error"]


def test_animation_delay_of_an_xcf(ok, xcf):
    ok("gimp_layer_tool", "rename", input_path=xcf, output_path=xcf, overwrite=True, layer_index=1, layer_name="Frame 1 (250ms)")
    data = ok("gimp_parasites_tool", "get_animation_delay", image_path=xcf)
    assert (data["frame_delay_ms"], data["delays_ms"]) == (250, [250, None])


# --- Prompt examples ---


def test_prompt_examples_run(ok, png, xcf, tmp_path):
    examples = json.loads((Path(__file__).parents[1] / "assets/prompts/examples.json").read_text(encoding="utf-8"))["examples"]
    calls = [e["call"] for e in examples if e["tool"] in ("gimp_pdb_tool", "gimp_gegl_tool")]
    assert len(calls) > 10
    for i, text in enumerate(calls):
        call = ast.parse(text, mode="eval").body
        params = {k.arg: ast.literal_eval(k.value) for k in call.keywords}
        if "input_path" in params:
            params["input_path"] = xcf if params["input_path"].endswith(".xcf") else png
        if "output_path" in params:
            params["output_path"] = str(tmp_path / f"{i}.png")
        ok(call.func.id, **params)


# --- Execution paths ---


def test_headless_run(bridge, png, tmp_path):
    """The path without a bridge: a new GIMP per call, also while another GIMP runs."""
    config = GimpConfig(gimp_executable=GIMP, enable_live_mode=False, temp_directory=os.fspath(tmp_path))
    manager = GimpInteractionManager(config, GimpCliWrapper(config))
    out = str(tmp_path / "out.png")
    result = asyncio.run(gimp_pdb("gimp-drawable-invert", ["$layer", False], png, out, interaction_manager=manager))
    assert (result["success"], result["mode"]) == (True, "headless"), result
    assert pixel(out, (5, 5)) == (0, 255, 255)


def test_bridge_reports_errors_and_keeps_serving(bridge):
    broken = asyncio.run(bridge.execute_live_python("print('before'); 1/0"))
    assert "ZeroDivisionError" in broken["error"]
    big = asyncio.run(bridge.execute_live_python(f"print(len({'x' * 100000!r}) * 'y')"))
    assert big["stdout"].strip() == "y" * 100000
