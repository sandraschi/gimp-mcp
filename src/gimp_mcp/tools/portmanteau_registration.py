"""Register the portmanteau tools on a FastMCP app.

Shared by the stdio server (main.py) and the webapp backend (server.py), so both
expose the same tools. The wrappers offer a small, client-friendly parameter set
and translate it to the parameters of the underlying functions.
"""

from typing import Annotated, Any

from fastmcp import FastMCP
from pydantic import Field

from . import (
    gimp_analysis,
    gimp_animation,
    gimp_batch,
    gimp_channel,
    gimp_color,
    gimp_color_management,
    gimp_file,
    gimp_filter,
    gimp_gegl,
    gimp_gmic,
    gimp_layer,
    gimp_parasites,
    gimp_paths,
    gimp_pdb,
    gimp_system,
    gimp_transform,
    gimp_workspace,
)

READ_ONLY = {"readOnlyHint": True}
# Writes new files only; refuses to replace an existing output file.
CREATES_FILES = {"readOnlyHint": False, "destructiveHint": False}
# May overwrite files or change the image open in GIMP.
MUTATING = {"readOnlyHint": False, "destructiveHint": True}

# gimp_filter_tool: operation -> function parameter for (method, amount, radius, effect)
FILTER_PARAMS = {
    "blur": ("blur_method", "", "blur_radius", ""),
    "sharpen": ("sharpen_method", "sharpen_amount", "", ""),
    "noise": ("noise_method", "noise_amount", "", ""),
    "edge_detect": ("edge_method", "edge_amount", "", ""),
    "artistic": ("", "artistic_intensity", "artistic_size", "artistic_effect"),
    "enhance": ("enhance_method", "enhance_amount", "", ""),
    "distort": ("", "", "distort_amplitude", "distort_effect"),
    "light_shadow": ("", "light_amount", "", "light_effect"),
}


def register_portmanteau_tools(app: FastMCP, interaction_manager: Any, cli_wrapper: Any, config: Any) -> dict[str, Any]:
    """Register all portmanteau tools and return them keyed by registered name."""
    executor = interaction_manager or cli_wrapper

    @app.tool(annotations=CREATES_FILES, version="4.1.0")
    async def gimp_file_tool(
        operation: Annotated[str, Field(description="Operation to execute: load, save, convert, info, validate, list_formats.")],
        input_path: Annotated[str | None, Field(description="Source image file path.")] = None,
        output_path: Annotated[str | None, Field(description="Destination image file path.")] = None,
        format: Annotated[str | None, Field(description="Output format (jpg, png, webp, gif, bmp, tiff).")] = None,
        quality: Annotated[int, Field(description="Output quality 1-100.")] = 95,
        compression: Annotated[int, Field(description="Compression level 0-9.")] = 6,
        progressive: Annotated[bool, Field(description="Enable progressive JPEG.")] = False,
    ) -> dict[str, Any]:
        """Consolidated file operations for GIMP.

        [RATIONALE] All file I/O is consolidated into one portmanteau to prevent
        tool explosion while keeping load, save, convert, and info operations
        discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_file_tool(operation="info", input_path="/images/photo.png")
        gimp_file_tool(operation="convert", input_path="/images/photo.png", output_path="/images/photo.webp", format="webp")
        """
        return await gimp_file(
            operation=operation,
            input_path=input_path,
            output_path=output_path,
            format=format,
            quality=quality,
            compression=compression,
            progressive=progressive,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=CREATES_FILES, version="4.1.0")
    async def gimp_transform_tool(
        operation: Annotated[str, Field(description="Operation to execute: resize, crop, rotate, flip, scale, perspective, autocrop.")],
        input_path: Annotated[str, Field(description="Source image file path.")],
        output_path: Annotated[str, Field(description="Destination image file path.")],
        width: Annotated[int | None, Field(description="Target width in pixels (resize, crop).")] = None,
        height: Annotated[int | None, Field(description="Target height in pixels (resize, crop).")] = None,
        maintain_aspect: Annotated[bool, Field(description="Maintain aspect ratio when resizing.")] = True,
        x: Annotated[int, Field(description="Crop start X coordinate.")] = 0,
        y: Annotated[int, Field(description="Crop start Y coordinate.")] = 0,
        degrees: Annotated[float, Field(description="Rotation angle in degrees.")] = 0.0,
        direction: Annotated[str, Field(description="Flip direction: horizontal, vertical, both.")] = "horizontal",
        fill_color: Annotated[str, Field(description="Fill color for transparent areas.")] = "transparent",
        scale_factor: Annotated[float, Field(description="Scale multiplier for the scale operation.")] = 1.0,
        corners: Annotated[list[tuple[int, int]] | None, Field(description="Four corner points for the perspective operation.")] = None,
    ) -> dict[str, Any]:
        """Consolidated geometric transforms for GIMP.

        [RATIONALE] All geometric transforms are consolidated into one portmanteau to
        prevent tool explosion across resize, crop, rotate, flip, and perspective operations.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_transform_tool(operation="resize", input_path="/images/photo.png", output_path="/images/photo_small.png", width=800, height=600)
        gimp_transform_tool(operation="rotate", input_path="/images/photo.png", output_path="/images/photo_rotated.png", degrees=90)
        """
        return await gimp_transform(
            operation=operation,
            input_path=input_path,
            output_path=output_path,
            width=width,
            height=height,
            maintain_aspect=maintain_aspect,
            x=x,
            y=y,
            crop_width=width,
            crop_height=height,
            angle=degrees,
            scale_factor=scale_factor,
            corners=corners,
            direction=direction,
            fill_color=fill_color,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=CREATES_FILES, version="4.1.0")
    async def gimp_color_tool(
        operation: Annotated[
            str,
            Field(description="Operation to execute: brightness_contrast, levels, curves, hue_saturation, color_balance, colorize, threshold, posterize, desaturate, invert, auto_levels, auto_color."),
        ],
        input_path: Annotated[str, Field(description="Source image file path.")],
        output_path: Annotated[str, Field(description="Destination image file path.")],
        brightness: Annotated[float, Field(description="Brightness adjustment (-1.0 to 1.0).")] = 0.0,
        contrast: Annotated[float, Field(description="Contrast adjustment (-1.0 to 1.0).")] = 0.0,
        hue: Annotated[float, Field(description="Hue shift in degrees (-180 to 180), or the tint hue for colorize (0 to 360).")] = 0.0,
        saturation: Annotated[float, Field(description="Saturation adjustment (-1.0 to 1.0).")] = 0.0,
        lightness: Annotated[float, Field(description="Lightness adjustment (-1.0 to 1.0).")] = 0.0,
        gamma: Annotated[float, Field(description="Gamma correction value (0.1 to 10.0).")] = 1.0,
        levels: Annotated[int, Field(description="Number of levels for posterize operation.")] = 8,
        threshold: Annotated[float, Field(description="Threshold value (0.0 to 1.0).")] = 0.5,
        mode: Annotated[str, Field(description="Desaturate method: luminosity, luma, average, lightness.")] = "luminosity",
        input_black: Annotated[float, Field(description="Levels: input black point (0.0 to 1.0).")] = 0.0,
        input_white: Annotated[float, Field(description="Levels: input white point (0.0 to 1.0).")] = 1.0,
        output_black: Annotated[float, Field(description="Levels: output black point (0.0 to 1.0).")] = 0.0,
        output_white: Annotated[float, Field(description="Levels: output white point (0.0 to 1.0).")] = 1.0,
        control_points: Annotated[list[tuple[float, float]] | None, Field(description="Curves: required (x, y) points, each 0.0 to 1.0.")] = None,
        cyan_red: Annotated[tuple[float, float, float], Field(description="Color balance: shadows, midtones, highlights (-100 to 100).")] = (0, 0, 0),
        magenta_green: Annotated[tuple[float, float, float], Field(description="Color balance: shadows, midtones, highlights (-100 to 100).")] = (0, 0, 0),
        yellow_blue: Annotated[tuple[float, float, float], Field(description="Color balance: shadows, midtones, highlights (-100 to 100).")] = (0, 0, 0),
    ) -> dict[str, Any]:
        """Consolidated color adjustment operations for GIMP.

        [RATIONALE] All color operations are consolidated into one portmanteau to
        prevent tool explosion while keeping brightness, curves, levels, and HSL
        adjustments discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_color_tool(operation="brightness_contrast", input_path="/images/photo.png", output_path="/images/photo_adjusted.png", brightness=0.2, contrast=0.3)
        gimp_color_tool(operation="hue_saturation", input_path="/images/photo.png", output_path="/images/photo_hsl.png", hue=30, saturation=0.5)
        """
        return await gimp_color(
            operation=operation,
            input_path=input_path,
            output_path=output_path,
            brightness=brightness * 100,
            contrast=contrast * 100,
            hue=hue,
            saturation=saturation * 100,
            lightness=lightness * 100,
            gamma=gamma,
            posterize_levels=levels,
            threshold_value=threshold,
            desaturate_mode=mode,
            input_black=input_black,
            input_white=input_white,
            output_black=output_black,
            output_white=output_white,
            control_points=control_points,
            cyan_red=cyan_red,
            magenta_green=magenta_green,
            yellow_blue=yellow_blue,
            colorize_hue=hue % 360,
            colorize_saturation=saturation * 100 if saturation else 50.0,
            colorize_lightness=lightness * 100,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=CREATES_FILES, version="4.1.0")
    async def gimp_filter_tool(
        operation: Annotated[str, Field(description="Operation to execute: blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow.")],
        input_path: Annotated[str, Field(description="Source image file path.")],
        output_path: Annotated[str, Field(description="Destination image file path.")],
        radius: Annotated[float | None, Field(description="Blur radius, artistic brush size or distort amplitude, in pixels.")] = None,
        amount: Annotated[float | None, Field(description="Strength of the operation. Sharpen and edge_detect take 0.1-5.0, the others 0.0-1.0.")] = None,
        method: Annotated[
            str | None,
            Field(
                description=(
                    "blur: gaussian, box, motion, pixelize. sharpen: unsharp_mask, high_pass. noise: add, reduce, spread. "
                    "edge_detect: sobel, laplace, prewitt, canny. enhance: sharpen, detail, smooth."
                )
            ),
        ] = None,
        effect: Annotated[
            str | None,
            Field(description="artistic: oilify, cartoon, emboss, pencil. distort: ripple, wave, twirl. light_shadow: vignette."),
        ] = None,
    ) -> dict[str, Any]:
        """Consolidated filter operations for GIMP.

        [RATIONALE] All filter operations are consolidated into one portmanteau to
        prevent tool explosion across blur, sharpen, noise, edge detection, and
        artistic filter categories.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_filter_tool(operation="blur", input_path="/images/photo.png", output_path="/images/photo_blurred.png", radius=3.0)
        gimp_filter_tool(operation="sharpen", input_path="/images/photo.png", output_path="/images/photo_sharp.png", amount=0.8)
        """
        method_param, amount_param, radius_param, effect_param = FILTER_PARAMS.get(operation, ("", "", "", ""))
        given = {method_param: method, amount_param: amount, radius_param: radius, effect_param: effect}
        return await gimp_filter(
            operation=operation,
            input_path=input_path,
            output_path=output_path,
            **{name: value for name, value in given.items() if name and value is not None},
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_layer_tool(
        operation: Annotated[str, Field(description="Operation to execute: create, duplicate, delete, merge, flatten, reorder, properties, rename, visibility, add_text, remove_background, info.")],
        input_path: Annotated[str, Field(description="Source image file path.")],
        output_path: Annotated[str, Field(description="Destination image file path. XCF and PSD keep the layers.")],
        layer_name: Annotated[str | None, Field(description="Name for create, duplicate and rename.")] = None,
        layer_index: Annotated[int, Field(description="Layer to work on, or position of the new layer. 0 = top.")] = 0,
        opacity: Annotated[float | None, Field(description="Layer opacity percentage (0-100). Used by: create, properties.")] = None,
        blend_mode: Annotated[str | None, Field(description="Layer blend mode: normal, multiply, screen, overlay, etc. Used by: create, properties.")] = None,
        visible: Annotated[bool | None, Field(description="Layer visibility state. Used by: visibility, properties.")] = None,
        locked: Annotated[bool | None, Field(description="Lock the layer content. Used by: properties.")] = None,
        new_position: Annotated[int, Field(description="Target position for reorder. 0 = top.")] = 0,
        merge_down: Annotated[bool, Field(description="merge: merge the layer with the one below it.")] = False,
        merge_visible: Annotated[bool, Field(description="merge: merge all visible layers.")] = False,
        layer_type: Annotated[str, Field(description="create: normal, or mask to add a white mask to layer_index.")] = "normal",
        fill_color: Annotated[str, Field(description="create: transparent, foreground, background, a CSS color name or #rrggbb.")] = "transparent",
        width: Annotated[int | None, Field(description="create: layer width in pixels. Default: image width.")] = None,
        height: Annotated[int | None, Field(description="create: layer height in pixels. Default: image height.")] = None,
        text: Annotated[str | None, Field(description="add_text: the text of the new layer.")] = None,
        font: Annotated[str, Field(description="add_text: font name as GIMP lists it, or how it begins.")] = "Sans-serif Bold",
        font_size: Annotated[float | None, Field(description="add_text: size in pixels. Default: a seventh of the image height. Text wider than the image is made smaller.")] = None,
        color: Annotated[str, Field(description="add_text: text color (CSS color name or #rrggbb).")] = "white",
        outline_color: Annotated[str, Field(description="add_text: outline color (CSS color name or #rrggbb).")] = "black",
        outline_width: Annotated[float, Field(description="add_text: outline width in pixels, 0 = none. Needs GIMP 3.2.")] = 0,
        position: Annotated[str, Field(description="add_text: top, center or bottom.")] = "bottom",
        margin: Annotated[int | None, Field(description="add_text: distance to the image edge in pixels.")] = None,
        threshold: Annotated[float, Field(description="remove_background: color tolerance 0-100. Raise it while transparent_percent is too low.")] = 15,
        shrink: Annotated[int, Field(description="remove_background: pixels to trim off the subject, against a colored rim.")] = 1,
        feather: Annotated[float, Field(description="remove_background: pixels over which the edge fades.")] = 1,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Consolidated layer management operations for GIMP.

        [RATIONALE] All layer operations are consolidated into one portmanteau to
        prevent tool explosion while keeping create, merge, flatten, and reorder
        operations discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_layer_tool(operation="info", input_path="/images/photo.xcf", output_path="/images/photo.xcf")
        gimp_layer_tool(operation="flatten", input_path="/images/photo.xcf", output_path="/images/flattened.png")
        gimp_layer_tool(operation="add_text", input_path="/images/cat.jpg", output_path="/images/meme.png", text="HELLO", outline_width=4)
        gimp_layer_tool(operation="remove_background", input_path="/images/vase.jpg", output_path="/images/vase.png", threshold=15)
        """
        return await gimp_layer(
            operation=operation,
            input_path=input_path,
            output_path=output_path,
            layer_name=layer_name,
            layer_index=layer_index,
            opacity=opacity,
            blend_mode=blend_mode,
            visible=visible,
            locked=locked,
            new_position=new_position,
            merge_down=merge_down,
            merge_visible=merge_visible,
            layer_type=layer_type,
            fill_color=fill_color,
            width=width,
            height=height,
            text=text,
            font=font,
            font_size=font_size,
            color=color,
            outline_color=outline_color,
            outline_width=outline_width,
            position=position,
            margin=margin,
            threshold=threshold,
            shrink=shrink,
            feather=feather,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=READ_ONLY, version="4.1.0")
    async def gimp_analysis_tool(
        operation: Annotated[str, Field(description="Operation to execute: quality, statistics, histogram, compare, detect_issues, report.")],
        input_path: Annotated[str, Field(description="Source image file path.")],
        compare_path: Annotated[str | None, Field(description="Second image path for comparison operations.")] = None,
        include_histogram: Annotated[bool, Field(description="Include histogram data in results.")] = True,
        analysis_type: Annotated[str, Field(description="Analysis scope: comprehensive, quick, technical, aesthetic.")] = "comprehensive",
        report_format: Annotated[str, Field(description="Report verbosity: detailed, summary, json.")] = "detailed",
    ) -> dict[str, Any]:
        """Consolidated image analysis operations for GIMP.

        [RATIONALE] All analysis operations are consolidated into one portmanteau to
        prevent tool explosion across quality assessment, statistics, histogram, and
        comparison features.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_analysis_tool(operation="statistics", input_path="/images/photo.png")
        gimp_analysis_tool(operation="compare", input_path="/images/photo.png", compare_path="/images/photo_edited.png")
        """
        return await gimp_analysis(
            operation=operation,
            input_path=input_path,
            compare_path=compare_path,
            include_histogram=include_histogram,
            analysis_type=analysis_type,
            report_format=report_format,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_batch_tool(
        operation: Annotated[str, Field(description="Operation to execute: resize, convert, process, watermark, rename, optimize, pbr_pack.")],
        input_directory: Annotated[str, Field(description="Directory containing source images.")],
        output_directory: Annotated[str, Field(description="Directory for processed images.")],
        width: Annotated[int | None, Field(description="Target width in pixels for resize operations.")] = None,
        height: Annotated[int | None, Field(description="Target height in pixels for resize operations.")] = None,
        output_format: Annotated[str, Field(description="Output format for convert operations.")] = "jpg",
        quality: Annotated[int, Field(description="Output quality 1-100.")] = 90,
        file_pattern: Annotated[str, Field(description="Glob pattern for input files.")] = "*.jpg",
        map_size: Annotated[int, Field(description="Square POT size for pbr_pack.")] = 1024,
        validate_pbr: Annotated[bool, Field(description="Run audit_pbr_pack after pbr_pack.")] = True,
        pack_prefix: Annotated[str, Field(description="Output filename prefix for pbr_pack.")] = "material",
        max_workers: Annotated[int, Field(description="Maximum parallel workers.")] = 4,
    ) -> dict[str, Any]:
        """Consolidated batch processing operations for GIMP.

        [RATIONALE] All batch processing is consolidated into one portmanteau to
        prevent tool explosion while keeping resize, convert, watermark, and optimize
        operations discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_batch_tool(operation="resize", input_directory="/images/input", output_directory="/images/output", width=800, height=600)
        gimp_batch_tool(operation="convert", input_directory="/images/input", output_directory="/images/output", output_format="webp", quality=85)
        """
        return await gimp_batch(
            operation=operation,
            input_directory=input_directory,
            output_directory=output_directory,
            width=width,
            height=height,
            output_format=output_format,
            quality=quality,
            file_pattern=file_pattern,
            map_size=map_size,
            validate_pbr=validate_pbr,
            pack_prefix=pack_prefix,
            max_workers=max_workers,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_system_tool(
        operation: Annotated[str, Field(description="Operation to execute: status, help, diagnostics, cache, config, performance, tools, version.")],
        topic: Annotated[str | None, Field(description="Help topic or diagnostic area.")] = None,
        level: Annotated[str, Field(description="Detail level: basic, detailed, debug.")] = "basic",
        cache_action: Annotated[str, Field(description="Cache action: status, clear, warm.")] = "status",
    ) -> dict[str, Any]:
        """Consolidated system operations for GIMP MCP.

        [RATIONALE] All system-level operations are consolidated into one portmanteau
        to prevent tool explosion across status, help, diagnostics, and cache management.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_system_tool(operation="status")
        gimp_system_tool(operation="help", topic="file_operations", level="detailed")
        """
        return await gimp_system(
            operation=operation,
            topic=topic,
            level=level,
            cache_action=cache_action,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_pdb_tool(
        procedure: Annotated[str, Field(description="GIMP PDB procedure name (e.g. gimp-version, gimp-drawable-invert).")],
        args: Annotated[
            list[Any] | None, Field(description="Positional arguments without run-mode. Items as IDs, files as paths, colors as #rrggbb; '$image', '$layer' and '$layers' refer to input_path.")
        ] = None,
        input_path: Annotated[str | None, Field(description="Image file to load before the call.")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. Needs input_path.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Call any GIMP PDB procedure by name.

        Universal escape hatch to GIMP full Procedural Database with
        about 1000 procedures available without individual wrappers. A wrong
        call answers with the procedure's argument list. Image and layer IDs of a
        headless call end with it: pass input_path and '$image' instead.

        ## Return Format
        {"success": bool, "procedure": str, "result": Any, "values": {name: value}, "error": str | None, "mode": str}

        ## Examples
        gimp_pdb_tool(procedure="gimp-version")
        gimp_pdb_tool(procedure="gimp-drawable-invert", args=["$layer", false], input_path="/images/photo.png", output_path="/images/inverted.png")
        """
        return await gimp_pdb(
            procedure=procedure,
            args=args or [],
            input_path=input_path,
            output_path=output_path,
            overwrite=overwrite,
            interaction_manager=interaction_manager,
            cli_wrapper=cli_wrapper,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_animation_tool(
        operation: Annotated[str, Field(description="Operation to execute: list_frames, set_frame_delay, optimize_for_gif, export_gif, frame_count.")],
        image_path: Annotated[str, Field(description="Source file: XCF (each layer is a frame, the bottom one is frame 0), GIF or another animated image.")],
        output_path: Annotated[
            str | None, Field(description="File to save the result to. Required for the GIF exports and for set_frame_delay on a GIF; without it set_frame_delay updates an XCF in place.")
        ] = None,
        frame_delay_ms: Annotated[int, Field(description="set_frame_delay: the new delay in milliseconds (GIF stores steps of 10). GIF exports: delay of the frames that have none.")] = 100,
        frame_index: Annotated[int | None, Field(description="set_frame_delay: frame to change, 0 = first. Default: all frames.")] = None,
        loop_forever: Annotated[bool, Field(description="export_gif: loop forever. False plays the animation once.")] = True,
        dither: Annotated[bool, Field(description="Apply Floyd-Steinberg dithering on GIF export.")] = True,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Frame-based animation operations for GIMP.

        [RATIONALE] Animation operations are consolidated into one portmanteau to
        prevent tool explosion across frame listing, delay setting, and GIF export.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_animation_tool(operation="list_frames", image_path="/images/animation.xcf")
        gimp_animation_tool(operation="export_gif", image_path="/images/animation.xcf", output_path="/images/output.gif")
        """
        return await gimp_animation(
            operation=operation,
            image_path=image_path,
            output_path=output_path,
            frame_delay_ms=frame_delay_ms,
            frame_index=frame_index,
            loop_forever=loop_forever,
            dither=dither,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_paths_tool(
        operation: Annotated[str, Field(description="Operation to execute: create, delete, list, stroke, import_svg, export_svg, set_name, get_points.")],
        image_path: Annotated[str, Field(description="Source image file path.")],
        svg_path: Annotated[str | None, Field(description="SVG file path for import/export operations.")] = None,
        path_name: Annotated[str | None, Field(description="Name of the vector path. May be omitted when the image has one path; export_svg then exports all.")] = None,
        new_name: Annotated[str | None, Field(description="New name for set_name operation.")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. XCF, except for stroke; without it an XCF image is updated in place.")] = None,
        line_width: Annotated[float, Field(description="stroke: line width in pixels.")] = 1.0,
        color: Annotated[str, Field(description="stroke: line color (CSS color name or hex).")] = "black",
        layer_index: Annotated[int | None, Field(description="stroke: layer to draw on, 0 = top. Default: the selected layer.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Vector path (SVG) operations for GIMP.

        [RATIONALE] All vector path operations are consolidated into one portmanteau
        to prevent tool explosion across create, delete, stroke, and SVG I/O operations.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_paths_tool(operation="list", image_path="/images/photo.xcf")
        gimp_paths_tool(operation="import_svg", image_path="/images/photo.png", output_path="/images/photo.xcf", svg_path="/paths/design.svg")
        """
        return await gimp_paths(
            operation=operation,
            image_path=image_path,
            svg_path=svg_path,
            path_name=path_name,
            new_name=new_name,
            output_path=output_path,
            line_width=line_width,
            color=color,
            layer_index=layer_index,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_parasites_tool(
        operation: Annotated[
            str, Field(description="Operation: list_image, list_drawable, attach_image, attach_drawable, detach_image, detach_drawable, get_image, get_drawable, get_animation_delay.")
        ],
        image_path: Annotated[str, Field(description="Source image file path.")],
        parasite_name: Annotated[str | None, Field(description="Name of the parasite.")] = None,
        parasite_data: Annotated[str | None, Field(description="Data payload for attach operations.")] = None,
        frame_delay_ms: Annotated[int, Field(description="get_animation_delay: value to return when the file has no frame delay.")] = 100,
        output_path: Annotated[str | None, Field(description="File to save the result to. Must be XCF; without it an XCF input is updated in place.")] = None,
        layer_index: Annotated[int | None, Field(description="Layer for the drawable operations, 0 = top. Default: the selected layer.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """XCF metadata (parasite) operations for GIMP.

        [RATIONALE] Parasite operations are consolidated into one portmanteau to
        prevent tool explosion across list, attach, detach, and get operations
        for both image-level and drawable-level parasites.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_parasites_tool(operation="list_image", image_path="/images/photo.xcf")
        gimp_parasites_tool(operation="attach_image", image_path="/images/photo.xcf", parasite_name="my-metadata", parasite_data="...")
        """
        return await gimp_parasites(
            operation=operation,
            image_path=image_path,
            parasite_name=parasite_name,
            parasite_data=parasite_data,
            frame_delay_ms=frame_delay_ms,
            output_path=output_path,
            layer_index=layer_index,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_gmic_tool(
        operation: Annotated[str, Field(description="Operation: list_categories, apply, apply_named, list_filters.")],
        filter_command: Annotated[str | None, Field(description="Raw G'MIC command string (e.g. '-fx_meteor', '-blur_gaussian 5'). Used with operation='apply'.")] = None,
        filter_name: Annotated[str | None, Field(description="Known filter name from presets. Used with operation='apply_named'.")] = None,
        filter_params: Annotated[dict[str, Any] | None, Field(description="Optional parameter overrides for named filter.")] = None,
    ) -> dict[str, Any]:
        """G'MIC filter reference lists. Applying filters is not implemented.

        apply and apply_named return not_implemented, because GIMP 3 has no
        plug-in-gmic procedure. Use gimp_gegl_tool for filters.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_gmic_tool(operation="list_categories")
        gimp_gmic_tool(operation="list_filters")
        """
        return await gimp_gmic(
            operation=operation,
            filter_command=filter_command,
            filter_name=filter_name,
            filter_params=filter_params,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_gegl_tool(
        operation: Annotated[str, Field(description="Operation: list_ops, apply.")],
        operation_name: Annotated[str | None, Field(description="GEGL operation name (e.g. 'gaussian-blur', 'gegl:sepia'). Used with operation='apply'.")] = None,
        config_string: Annotated[str | None, Field(description="JSON config string for the GEGL operation (e.g. '{\"std-dev-x\": 5, \"std-dev-y\": 5}'). Used with operation='apply'.")] = None,
        input_path: Annotated[str | None, Field(description="Image file to work on. Omit to use an image open in GIMP (bridge required).")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. Required with input_path unless that is an XCF file.")] = None,
        image_id: Annotated[int | None, Field(description="ID of an image open in GIMP, instead of input_path.")] = None,
        layer_index: Annotated[int | None, Field(description="Layer to filter, 0 = top. Default: the selected layer.")] = None,
        merge: Annotated[bool, Field(description="Render the filter into the layer instead of keeping it editable.")] = False,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """GEGL operation wrapper - GIMP 3 non-destructive editing engine.

        [RATIONALE] GEGL operations power GIMP 3's non-destructive editing.
        Wrapping operation discovery and application into one tool prevents
        tool explosion while keeping the full GEGL surface accessible.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_gegl_tool(operation="list_ops")
        gimp_gegl_tool(operation="apply", operation_name="gaussian-blur", config_string='{"std-dev-x": 5, "std-dev-y": 5}', input_path="/images/photo.png", output_path="/images/blurred.png")
        """
        return await gimp_gegl(
            operation=operation,
            operation_name=operation_name,
            config_string=config_string,
            input_path=input_path,
            output_path=output_path,
            image_id=image_id,
            layer_index=layer_index,
            merge=merge,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_color_management_tool(
        operation: Annotated[str, Field(description="Operation: profile_info, assign_profile, convert_profile, get_effective_profile, soft_proofing, simulation_profile, list_profiles.")],
        profile_path: Annotated[str | None, Field(description="Path to ICC profile file. Required for: assign_profile, convert_profile. simulation_profile sets it when given.")] = None,
        soft_proofing_enabled: Annotated[bool | None, Field(description="Unused: soft_proofing is not implemented, GIMP 3 has no procedure for it.")] = None,
        input_path: Annotated[str | None, Field(description="Image file to work on. Omit to use an image open in GIMP (bridge required).")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. Required with input_path unless that is an XCF file.")] = None,
        image_id: Annotated[int | None, Field(description="ID of an image open in GIMP, instead of input_path.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """ICC color management - profile info, assignment, conversion, soft proofing.

        [RATIONALE] All color management operations are consolidated into one
        portmanteau to prevent tool explosion across profile info, assignment,
        conversion, and proofing workflows.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_color_management_tool(operation="profile_info", input_path="/images/photo.jpg")
        gimp_color_management_tool(operation="list_profiles")
        gimp_color_management_tool(operation="assign_profile", profile_path="/path/to/sRGB.icc", input_path="/images/photo.jpg", output_path="/images/photo_srgb.jpg")
        """
        return await gimp_color_management(
            operation=operation,
            profile_path=profile_path,
            soft_proofing_enabled=soft_proofing_enabled,
            input_path=input_path,
            output_path=output_path,
            image_id=image_id,
            overwrite=overwrite,
            cli_wrapper=executor,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_workspace_tool(
        operation: Annotated[
            str, Field(description="Operation: list_images, current_image, undo_group_start, undo_group_end, get_metadata, set_resolution, set_unit. Not implemented: undo, redo, undo_count.")
        ],
        image_id: Annotated[int | None, Field(description="ID of an image open in GIMP (bridge required).")] = None,
        xresolution: Annotated[float, Field(description="Horizontal resolution in DPI for set_resolution.")] = 72.0,
        yresolution: Annotated[float, Field(description="Vertical resolution in DPI for set_resolution.")] = 72.0,
        unit: Annotated[int, Field(description="Unit ID for set_unit (0=pixels, 1=inches, 2=mm, 3=points, 4=picas).")] = 0,
        input_path: Annotated[str | None, Field(description="Image file for get_metadata, set_resolution and set_unit, instead of image_id.")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. Required with input_path unless that is an XCF file.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Consolidated image workspace state management for GIMP.

        [RATIONALE] All workspace operations are consolidated into one portmanteau
        to prevent tool explosion while keeping image listing, undo groups, metadata,
        resolution, and unit ops discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_workspace_tool(operation="list_images")
        gimp_workspace_tool(operation="current_image")
        gimp_workspace_tool(operation="set_resolution", input_path="/images/a.png", output_path="/images/b.png", xresolution=300, yresolution=300)
        gimp_workspace_tool(operation="get_metadata", image_id=42)
        """
        return await gimp_workspace(
            operation=operation,
            image_id=image_id,
            xresolution=xresolution,
            yresolution=yresolution,
            unit=unit,
            input_path=input_path,
            output_path=output_path,
            overwrite=overwrite,
            interaction_manager=interaction_manager,
            cli_wrapper=cli_wrapper,
            config=config,
        )

    @app.tool(annotations=MUTATING, version="4.1.0")
    async def gimp_channel_tool(
        operation: Annotated[str, Field(description="Operation to execute: create, delete, list, set_color, set_opacity, set_show_masked, duplicate, info.")],
        image_id: Annotated[int | None, Field(description="ID of an image open in GIMP, instead of input_path.")] = None,
        channel_id: Annotated[int | None, Field(description="Target channel ID, for an image open in GIMP. For files use channel_name.")] = None,
        channel_name: Annotated[str | None, Field(description="Name of the new channel (create), or of the channel to work on.")] = None,
        width: Annotated[int, Field(description="Channel width in pixels. 0 = image width. Used by: create.")] = 0,
        height: Annotated[int, Field(description="Channel height in pixels. 0 = image height. Used by: create.")] = 0,
        color: Annotated[str, Field(description="Channel color (CSS color name or hex). Used by: create, set_color.")] = "red",
        opacity: Annotated[float, Field(description="Channel opacity 0-100. Used by: create, set_opacity.")] = 100.0,
        show_masked: Annotated[bool, Field(description="Show masked area instead of selection. Used by: set_show_masked.")] = False,
        input_path: Annotated[str | None, Field(description="Image file to work on. Omit to use an image open in GIMP (bridge required).")] = None,
        output_path: Annotated[str | None, Field(description="File to save the result to. Must be XCF; without it an XCF input is updated in place.")] = None,
        overwrite: Annotated[bool, Field(description="Allow replacing an existing output file.")] = False,
    ) -> dict[str, Any]:
        """Consolidated channel management operations for GIMP.

        [RATIONALE] All channel operations are consolidated into one portmanteau
        to prevent tool explosion while keeping create, delete, list, color,
        opacity, and duplication operations discoverable under a single namespace.

        ## Return Format
        {"success": bool, "message": str, "data": {...}, "operation": str}

        ## Examples
        gimp_channel_tool(operation="list", input_path="/images/photo.xcf")
        gimp_channel_tool(operation="create", input_path="/images/photo.png", output_path="/images/photo.xcf", channel_name="Alpha Mask")
        gimp_channel_tool(operation="set_color", image_id=42, channel_id=7, color="blue")
        """
        return await gimp_channel(
            operation=operation,
            image_id=image_id,
            channel_id=channel_id,
            channel_name=channel_name,
            width=width,
            height=height,
            color=color,
            opacity=opacity,
            show_masked=show_masked,
            input_path=input_path,
            output_path=output_path,
            overwrite=overwrite,
            interaction_manager=interaction_manager,
            cli_wrapper=cli_wrapper,
            config=config,
        )

    return {
        "gimp_file_tool": gimp_file_tool,
        "gimp_transform_tool": gimp_transform_tool,
        "gimp_color_tool": gimp_color_tool,
        "gimp_filter_tool": gimp_filter_tool,
        "gimp_layer_tool": gimp_layer_tool,
        "gimp_analysis_tool": gimp_analysis_tool,
        "gimp_batch_tool": gimp_batch_tool,
        "gimp_system_tool": gimp_system_tool,
        "gimp_pdb_tool": gimp_pdb_tool,
        "gimp_workspace_tool": gimp_workspace_tool,
        "gimp_channel_tool": gimp_channel_tool,
        "gimp_animation_tool": gimp_animation_tool,
        "gimp_paths_tool": gimp_paths_tool,
        "gimp_parasites_tool": gimp_parasites_tool,
        "gimp_gmic_tool": gimp_gmic_tool,
        "gimp_gegl_tool": gimp_gegl_tool,
        "gimp_color_management_tool": gimp_color_management_tool,
    }
