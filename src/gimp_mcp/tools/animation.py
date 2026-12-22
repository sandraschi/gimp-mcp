"""
GIMP Animation Portmanteau Tool.

Frame-based animation operations for GIMP MCP.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from ..utils.gimp_exec import failure, file_params, run_in_gimp, tool_result

# A GIF stores the delay as a 16-bit number of 10 ms steps.
MAX_DELAY_MS = 655350


async def gimp_animation(
    operation: Literal[
        "list_frames",
        "set_frame_delay",
        "optimize_for_gif",
        "export_gif",
        "frame_count",
    ],
    image_path: str,
    output_path: str | None = None,
    # Frame delay parameters
    frame_delay_ms: int = 100,
    frame_index: int | None = None,
    # GIF export parameters
    loop_forever: bool = True,
    loop_count: int = 0,
    dither: bool = True,
    overwrite: bool = False,
    # Dependencies
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """Frame-based animation operations for GIMP MCP.

    PORTMANTEAU PATTERN RATIONALE:
    Instead of creating 5+ separate tools (one per animation operation), this tool
    consolidates related frame-based animation operations into a single interface.

    In an XCF file each layer is a frame. Frame 0 is the bottom layer, and the
    delay is part of the layer name, such as "Frame 1 (100ms)".

    SUPPORTED OPERATIONS:
    - list_frames: List the frames and their delays (None when a frame has none)
    - frame_count: Count the frames
    - set_frame_delay: Set the delay of frame_index, or of all frames. XCF and GIF
      only. An XCF file is updated in place unless output_path is given; a GIF
      needs output_path
    - export_gif: Export as animated GIF. frame_delay_ms is used for frames
      without a delay. With loop_forever=False it plays loop_count times (0: once)
    - optimize_for_gif: Convert to a GIF with 255 colors that loops forever

    XCF files and both GIF exports need GIMP.

    ## Return Format
    {"success": bool, "message": str, "data": {...}, "operation": str}

    ## Examples
    gimp_animation(operation="list_frames", image_path="/images/animation.xcf")
    gimp_animation(operation="export_gif", image_path="/images/animation.xcf", output_path="/images/output.gif", loop_forever=True)
    """
    start = time.time()
    is_xcf = Path(image_path).suffix.lower() == ".xcf"
    try:
        if operation in ("list_frames", "frame_count"):
            params = file_params(image_path, None, writes=False)
            payload = await run_in_gimp(cli_wrapper, "frame_list", params) if is_xcf else {"success": True, "result": _read_frames(params["input_path"])}
            if payload["success"] and operation == "frame_count":
                payload["result"] = {"frame_count": payload["result"]["frame_count"]}
            message = "Found {frame_count} frame(s)"
        elif operation == "set_frame_delay":
            if not 0 <= frame_delay_ms <= MAX_DELAY_MS:
                raise ValueError(f"frame_delay_ms must be between 0 and {MAX_DELAY_MS}")
            if not is_xcf:
                _require_gif(image_path, "set_frame_delay works on GIF and XCF files")
                if output_path:
                    _require_gif(output_path, "The output must be a GIF file, like the input")
            params = file_params(image_path, output_path, writes=True, overwrite=overwrite, xcf_only=is_xcf)
            if is_xcf:
                payload = await run_in_gimp(cli_wrapper, "frame_set_delay", params | {"delay_ms": frame_delay_ms, "frame_index": frame_index})
            else:
                payload = {"success": True, "result": _set_gif_delay(params["input_path"], params["output_path"], frame_delay_ms, frame_index)}
            message = "Set the delay of " + ("all frames" if frame_index is None else f"frame {frame_index}")
        elif operation in ("optimize_for_gif", "export_gif"):
            if not output_path:
                raise ValueError(f"output_path is required for {operation}")
            _require_gif(output_path, "The output must be a GIF file")
            params = file_params(image_path, output_path, writes=True, overwrite=overwrite)
            loop = loop_forever or operation == "optimize_for_gif"
            params |= {"default_delay_ms": frame_delay_ms, "loop": loop, "repeats": 0 if loop else loop_count, "dither": dither}
            if Path(image_path).suffix.lower() in (".png", ".apng"):
                # GIMP loads the frames of an animated PNG, but not their delays.
                params["delays_ms"] = [frame["delay_ms"] for frame in _read_frames(params["input_path"])["frames"]]
            payload = await run_in_gimp(cli_wrapper, "frame_export_gif", params)
            message = "Exported {frame_count} frame(s) as GIF"
        else:
            return failure(operation, f"Unknown operation: {operation}", start)
    except (OSError, ValueError) as exc:
        return failure(operation, str(exc), start)
    return tool_result(operation, payload, start, message.format(**payload["result"]) if payload["success"] else "")


def _require_gif(path: str, reason: str) -> None:
    if Path(path).suffix.lower() != ".gif":
        raise ValueError(reason)


def _read_frames(path: str) -> dict[str, Any]:
    """The frames of a file that Pillow can read."""
    from PIL import Image, ImageSequence

    with Image.open(path) as img:
        frames = [{"index": i, "size": list(frame.size), "mode": frame.mode, "delay_ms": frame.info.get("duration")} for i, frame in enumerate(ImageSequence.Iterator(img))]
    return {"frame_count": len(frames), "frames": frames}


def _set_gif_delay(source: str, target: str, delay_ms: int, frame_index: int | None) -> dict[str, Any]:
    """Change only the delay bytes, so that the picture, colors and loop count stay as they are."""
    data = bytearray(Path(source).read_bytes())
    frames = _find_gif_frames(data)
    if frame_index is not None and not 0 <= frame_index < len(frames):
        raise ValueError(f"Frame index {frame_index} is out of range: the animation has {len(frames)} frame(s)")
    delay = (delay_ms // 10).to_bytes(2, "little")
    # From the end, because inserting a block moves what follows it.
    for control, start in reversed(frames if frame_index is None else [frames[frame_index]]):
        if control is None:
            data[start:start] = b"\x21\xf9\x04\x00" + delay + b"\x00\x00"
            data[:6] = b"GIF89a"
        else:
            data[control + 4 : control + 6] = delay
    Path(target).write_bytes(data)
    delays = [frame["delay_ms"] for frame in _read_frames(target)["frames"]]
    return {"frame_count": len(frames), "delays_ms": delays, "output_path": target, "output_size_bytes": len(data)}


def _find_gif_frames(data: bytearray) -> list[tuple[int | None, int]]:
    """Per frame the position of its graphic control block (None without one) and of its image block."""
    if data[:6] not in (b"GIF87a", b"GIF89a"):
        raise ValueError("Not a GIF file")

    def color_table_size(flags: int) -> int:
        return 3 << ((flags & 7) + 1) if flags & 0x80 else 0

    frames: list[tuple[int | None, int]] = []
    control = None
    try:
        pos = 13 + color_table_size(data[10])
        while pos < len(data) and data[pos] != 0x3B:
            if data[pos] == 0x21:
                if data[pos + 1] == 0xF9:
                    control = pos
                pos += 2
            elif data[pos] == 0x2C:
                frames.append((control, pos))
                control = None
                pos += 11 + color_table_size(data[pos + 9])
            else:
                raise ValueError("The GIF file is damaged")
            while data[pos]:
                pos += data[pos] + 1
            pos += 1
    except IndexError:
        raise ValueError("The GIF file is damaged") from None
    if not frames:
        raise ValueError("The GIF file has no frames")
    return frames
