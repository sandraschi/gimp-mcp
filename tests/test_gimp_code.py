"""The code sent to GIMP and the handling of its answers. No GIMP needed."""

import ast
import asyncio
import json
import re
from pathlib import Path

import pytest
from PIL import Image, ImageSequence

from gimp_mcp.tools import (
    gimp_animation,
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


@pytest.mark.parametrize(
    ("operation", "settings", "expected"),
    [
        ("add_text", {"text": "Hi", "position": "top"}, ("layer_add_text", {"text": "Hi", "position": "top", "font": "Sans-serif Bold"})),
        ("remove_background", {"threshold": 20, "shrink": 2}, ("layer_remove_background", {"threshold": 20, "shrink": 2, "layer_index": 0})),
        ("add_text", {}, "text is required"),
        ("add_text", {"text": "Hi", "position": "left"}, "Unknown position"),
        ("add_text", {"text": "Hi", "font_size": 0}, "font_size"),
        ("remove_background", {"threshold": 101}, "between 0 and 100"),
        ("remove_background", {"feather": -1}, "negative"),
    ],
)
def test_text_and_background_parameters(gimp, files, operation, settings, expected):
    result = run(gimp_layer(operation, str(files / "in.png"), str(files / "new.png"), cli_wrapper=gimp, **settings))
    if isinstance(expected, str):
        assert expected in result["error"]
        assert not gimp.calls
    else:
        assert result["success"]
        name, params = gimp.calls[0]
        assert name == expected[0]
        assert expected[1].items() <= params.items()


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


# --- Animation ---


@pytest.fixture
def gif(files):
    """Three frames of 50, 70 and 90 ms that play 3 times. The second one only covers a part."""
    path = files / "anim.gif"
    frames = [Image.new("RGB", (8, 6), color) for color in ("red", "red", "blue")]
    frames[1].paste((0, 255, 0), (2, 2, 5, 5))
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=[50, 70, 90], loop=3)
    return path


def gif_frames(path):
    with Image.open(path) as img:
        return [(f.info.get("duration"), f.convert("RGB").tobytes()) for f in ImageSequence.Iterator(img)], img.info.get("loop")


@pytest.mark.parametrize(("index", "delays"), [(None, [200, 200, 200]), (0, [200, 70, 90]), (1, [50, 200, 90]), (2, [50, 70, 200])])
def test_set_frame_delay_keeps_the_frames_of_a_gif(gif, files, index, delays):
    before, _ = gif_frames(gif)
    out = files / "out.gif"
    result = run(gimp_animation("set_frame_delay", str(gif), str(out), frame_delay_ms=200, frame_index=index))
    assert result["success"], result
    assert result["data"]["delays_ms"] == delays
    after, loop = gif_frames(out)
    assert [delay for delay, _ in after] == delays
    assert [pixels for _, pixels in after] == [pixels for _, pixels in before]
    assert loop == 3
    assert gif_frames(gif)[0] == before


def test_set_frame_delay_can_replace_the_gif(gif):
    assert "output_path is required" in run(gimp_animation("set_frame_delay", str(gif)))["error"]
    assert "Output file exists" in run(gimp_animation("set_frame_delay", str(gif), str(gif)))["error"]
    assert run(gimp_animation("set_frame_delay", str(gif), str(gif), frame_delay_ms=30, overwrite=True))["success"]
    assert [delay for delay, _ in gif_frames(gif)[0]] == [30, 30, 30]


def test_set_frame_delay_of_a_gif_without_delays(files):
    """GIF87a has no place for a delay, so the block that holds it is added."""
    source, out = files / "old.gif", files / "out.gif"
    Image.new("P", (4, 4)).save(source)
    assert source.read_bytes().startswith(b"GIF87a")
    result = run(gimp_animation("set_frame_delay", str(source), str(out), frame_delay_ms=125))
    # GIF counts in steps of 10 ms.
    assert result["data"]["delays_ms"] == [120]
    assert out.read_bytes().startswith(b"GIF89a")
    assert [delay for delay, _ in gif_frames(out)[0]] == [120]


def test_set_frame_delay_errors(gif, files):
    out = files / "o.gif"
    broken = files / "broken.gif"
    broken.write_bytes(gif.read_bytes()[:40])

    def error(path, target=out, **params):
        result = run(gimp_animation("set_frame_delay", str(path), str(target), **params))
        assert not result["success"]
        assert not target.exists()
        return result["error"]

    assert "out of range: the animation has 3 frame(s)" in error(gif, frame_index=3)
    assert "out of range" in error(gif, frame_index=-1)
    assert "frame_delay_ms" in error(gif, frame_delay_ms=-10)
    assert "frame_delay_ms" in error(gif, frame_delay_ms=700000)
    assert "GIF and XCF" in error(files / "in.png")
    assert "GIF file" in error(gif, target=files / "o.webp")
    assert "damaged" in error(broken)


def test_frames_of_a_gif_are_read_without_gimp(gif):
    data = run(gimp_animation("list_frames", str(gif)))["data"]
    assert (data["frame_count"], [f["index"] for f in data["frames"]], [f["delay_ms"] for f in data["frames"]]) == (3, [0, 1, 2], [50, 70, 90])
    assert run(gimp_animation("frame_count", str(gif)))["data"]["frame_count"] == 3
    assert not run(gimp_animation("list_frames", str(gif.parent / "p.svg")))["success"]


def test_animation_operations_that_use_gimp(gimp, gif, files):
    xcf, out = str(files / "in.xcf"), str(files / "out.gif")
    gimp.output = 'GIMP_RESULT:{"success": true, "result": {"frame_count": 2, "frames": []}}'
    for op in ("list_frames", "frame_count", "set_frame_delay"):
        assert run(gimp_animation(op, xcf, cli_wrapper=gimp))["success"]
    for source in (xcf, str(gif)):
        for op in ("optimize_for_gif", "export_gif"):
            assert run(gimp_animation(op, source, out, cli_wrapper=gimp))["success"]
    assert {name for name, _ in gimp.calls} <= OPS
    # An XCF input is updated in place.
    assert gimp.calls[2][1]["output_path"] == str(Path(xcf).resolve())
    gimp.calls.clear()
    for params in ({}, {"loop_forever": False}, {"loop_forever": False, "loop_count": 4}):
        run(gimp_animation("export_gif", xcf, out, cli_wrapper=gimp, **params))
    assert [(p["loop"], p["repeats"]) for _, p in gimp.calls] == [(True, 0), (False, 0), (False, 4)]


def test_animation_output_rules(gimp, gif, files):
    xcf = str(files / "in.xcf")

    def error(*args, **params):
        result = run(gimp_animation(*args, cli_wrapper=gimp, **params))
        assert not result["success"]
        return result["error"]

    assert "output_path is required" in error("export_gif", xcf)
    assert "Output file exists" in error("export_gif", xcf, str(gif))
    assert "GIF file" in error("optimize_for_gif", xcf, str(files / "o.png"))
    assert "must be an XCF" in error("set_frame_delay", xcf, str(files / "o.gif"))
    assert "File not found" in error("list_frames", "missing.xcf")
    assert "Unknown operation" in error("explode", xcf)
    assert gimp.calls == []
    assert run(gimp_animation("list_frames", xcf))["error"] == "No GIMP execution layer available"
