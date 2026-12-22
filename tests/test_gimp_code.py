"""The code sent to GIMP and the handling of its answers. No GIMP needed."""

import ast
import asyncio
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from gimp_mcp.tools import (
    gimp_channel,
    gimp_color_management,
    gimp_gegl,
    gimp_gmic,
    gimp_layer,
    gimp_parasites,
    gimp_paths,
    gimp_pdb,
    gimp_workspace,
)
from gimp_mcp.utils import gimp_exec

SOURCE = Path(gimp_exec.__file__).with_name("gimp_ops.py").read_text(encoding="utf-8")
OPS = set(re.findall(r"^@op\(.*\)\ndef (\w+)", SOURCE, re.M))


class FakeGimp:
    """Records the operation in the generated code and answers with a fixed output."""

    last_mode = "headless"

    def __init__(self, output='noise\nGIMP_RESULT:{"success": true, "result": {}}\nnoise'):
        self.output = output
        self.calls = []

    async def execute_python_fu(self, code, timeout=None):
        call = ast.parse(code).body[-1].value
        assert call.func.id == "run"
        self.calls.append((call.args[0].value, json.loads(call.args[1].args[0].value)))
        return self.output


@pytest.fixture
def gimp():
    return FakeGimp()


@pytest.fixture
def files(tmp_path):
    Image.new("RGB", (8, 6), "red").save(tmp_path / "in.png")
    (tmp_path / "in.xcf").write_bytes(b"not read by these tests")
    (tmp_path / "p.icc").write_bytes(b"x")
    (tmp_path / "p.svg").write_text("<svg/>")
    return tmp_path


def run(coroutine):
    return asyncio.run(coroutine)


def test_source_is_ascii_and_uses_no_removed_gimp_api():
    assert SOURCE.isascii()
    for removed in ("gimpfu", "get_image_list", "get_active_", "list_layers", "Gimp.RGB", "get_procedures", "gegl-apply"):
        assert removed not in SOURCE
    assert f'RESULT_MARKER = "{gimp_exec.RESULT_MARKER}"' in SOURCE


def test_parameters_cannot_become_code():
    nasty = {"a": "\"'''\\\n{x}'); import os #", "b": "\u00fcml\U0001f600", "c": None, "d": True}
    call = ast.parse(gimp_exec.build_code("gegl_apply", nasty)).body[-1].value
    assert json.loads(call.args[1].args[0].value) == nasty


def test_every_operation_reaches_an_existing_gimp_operation(gimp, files):
    png, xcf = str(files / "in.png"), str(files / "in.xcf")
    calls = [gimp_gegl("list_ops", cli_wrapper=gimp), gimp_gegl("apply", "sepia", input_path=xcf, cli_wrapper=gimp), gimp_pdb("gimp-version", cli_wrapper=gimp)]
    for op in ("profile_info", "get_effective_profile", "assign_profile", "convert_profile", "simulation_profile"):
        calls.append(gimp_color_management(op, str(files / "p.icc"), input_path=xcf, cli_wrapper=gimp))
    for op in ("create", "delete", "list", "set_color", "set_opacity", "set_show_masked", "duplicate", "info"):
        calls.append(gimp_channel(op, channel_name="c", input_path=xcf, cli_wrapper=gimp))
    for op in ("undo_group_start", "undo_group_end", "get_metadata", "set_resolution", "set_unit"):
        calls.append(gimp_workspace(op, image_id=1, cli_wrapper=gimp))
    for op in ("create", "duplicate", "delete", "merge", "flatten", "reorder", "properties", "info", "rename", "visibility"):
        calls.append(gimp_layer(op, xcf, str(files / f"{op}.xcf"), layer_name="n", opacity=50, merge_down=True, cli_wrapper=gimp))
    for op in ("delete", "list", "stroke", "import_svg", "export_svg", "set_name", "get_points"):
        svg = files / ("p.svg" if op == "import_svg" else "new.svg")
        calls.append(gimp_paths(op, xcf, path_name="p", new_name="q", svg_path=str(svg), cli_wrapper=gimp))
    for op in ("list", "attach", "detach", "get"):
        for target in ("image", "drawable"):
            calls.append(gimp_parasites(f"{op}_{target}", xcf, "n", "data", cli_wrapper=gimp))
    results = [run(c) for c in calls]
    assert [r for r in results if not r["success"]] == []
    assert len(gimp.calls) == len(calls)
    assert {name for name, _ in gimp.calls} <= OPS
    assert png


@pytest.mark.parametrize("output", ["", "LIVE_SUCCESS|success", "ERROR: no GIMP", "GIMP_RESULT:{broken", 'GIMP_RESULT:{"success": false, "error": "boom"}'])
def test_missing_or_failed_result_is_a_failure(files, output):
    gimp = FakeGimp(output)
    xcf = str(files / "in.xcf")
    for call in (
        gimp_gegl("list_ops", cli_wrapper=gimp),
        gimp_pdb("gimp-version", cli_wrapper=gimp),
        gimp_channel("list", input_path=xcf, cli_wrapper=gimp),
        gimp_workspace("list_images", cli_wrapper=gimp),
        gimp_workspace("current_image", cli_wrapper=gimp),
        gimp_color_management("profile_info", input_path=xcf, cli_wrapper=gimp),
        gimp_layer("info", xcf, xcf, cli_wrapper=gimp),
        gimp_paths("list", xcf, cli_wrapper=gimp),
        gimp_parasites("list_image", xcf, cli_wrapper=gimp),
    ):
        result = run(call)
        assert result["success"] is False
        assert result["error"]


def test_no_gimp_is_a_failure(files):
    assert run(gimp_gegl("list_ops"))["error"] == "No GIMP execution layer available"
    assert run(gimp_paths("list", str(files / "in.xcf")))["success"] is False


def test_impossible_operations_say_not_implemented(gimp):
    results = [run(gimp_workspace(op, image_id=1, cli_wrapper=gimp)) for op in ("undo", "redo", "undo_count", "current_image")]
    results.append(run(gimp_gmic("apply", filter_command="-blur 3", cli_wrapper=gimp)))
    results.append(run(gimp_gmic("apply_named", filter_name="fx_rays", cli_wrapper=gimp)))
    results.append(run(gimp_color_management("soft_proofing", soft_proofing_enabled=True, cli_wrapper=gimp)))
    results.append(run(gimp_paths("create", "in.xcf", path_name="p", cli_wrapper=gimp)))
    for result in results:
        assert result["success"] is False
        assert result["error"].startswith("not_implemented"), result
    assert gimp.calls == []


def test_output_rules(gimp, files):
    png, xcf = str(files / "in.png"), str(files / "in.xcf")

    def error(call):
        result = run(call)
        assert not result["success"]
        return result["error"]

    assert "output_path is required" in error(gimp_gegl("apply", "sepia", input_path=png, cli_wrapper=gimp))
    assert "Output file exists" in error(gimp_gegl("apply", "sepia", input_path=png, output_path=xcf, cli_wrapper=gimp))
    assert "must be an XCF" in error(gimp_channel("create", input_path=png, output_path=str(files / "o.png"), cli_wrapper=gimp))
    assert "must be an XCF" in error(gimp_paths("delete", png, output_path=str(files / "o.png"), cli_wrapper=gimp))
    assert "without the profile" in error(gimp_color_management("assign_profile", str(files / "p.icc"), input_path=png, output_path=str(files / "o.gif"), cli_wrapper=gimp))
    assert "File not found" in error(gimp_parasites("list_image", "missing.xcf", cli_wrapper=gimp))
    assert "JSON object" in error(gimp_gegl("apply", "sepia", "[1]", input_path=xcf, cli_wrapper=gimp))
    assert "properties needs" in error(gimp_layer("properties", xcf, str(files / "o.xcf"), cli_wrapper=gimp))
    assert gimp.calls == []
    # An XCF input is updated in place.
    assert run(gimp_parasites("attach_image", xcf, "n", "d", cli_wrapper=gimp))["success"]
    assert gimp.calls[0][1]["output_path"] == str((files / "in.xcf").resolve())


def test_layer_properties_only_changes_what_is_given(gimp, files):
    run(gimp_layer("properties", str(files / "in.xcf"), str(files / "o.xcf"), layer_index=1, blend_mode="multiply", cli_wrapper=gimp))
    name, params = gimp.calls[0]
    assert name == "layer_set"
    assert {k: v for k, v in params.items() if not k.endswith("_path")} == {"layer_index": 1, "blend_mode": "multiply"}


def test_animation_delay_of_a_gif(files):
    gif = files / "a.gif"
    frames = [Image.new("L", (4, 4), i * 100) for i in range(3)]
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=[50, 70, 90])
    data = run(gimp_parasites("get_animation_delay", str(gif)))["data"]
    assert (data["frame_delay_ms"], data["from_file"]) == (50, True)
    assert run(gimp_parasites("get_animation_delay", str(files / "in.png"), frame_delay_ms=30))["data"]["frame_delay_ms"] == 30
