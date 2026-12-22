# Tools — gimp-mcp

30 MCP tools: 17 portmanteau, 8 Agent Lab, 4 agentic, 1 capabilities card. Nearly all portmanteau and
Agent Lab tools take an `operation` param and return
`{success, message, data, operation}`. Full schemas: Tools Explorer page
(`http://localhost:10772`) or `GET /api/tools`.

| Tool | Ops | Mode |
|------|-----|------|
| `gimp_file_tool` | load, save, convert, info, validate, list_formats | mixed |
| `gimp_transform_tool` | resize, crop, rotate, flip, scale, perspective, autocrop | MUTATING |
| `gimp_color_tool` | brightness_contrast, levels, curves, HSL, balance, auto, invert, threshold, posterize, desaturate, colorize | MUTATING |
| `gimp_filter_tool` | blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow | MUTATING |
| `gimp_layer_tool` | create, duplicate, delete, merge, flatten, reorder, properties (opacity, blend mode), rename, visibility, add_text, remove_background, info | MUTATING |
| `gimp_analysis_tool` | quality, statistics, histogram, compare, detect_issues, report, color_profile, metadata | READ_ONLY |
| `gimp_batch_tool` | resize, convert, process, watermark, rename, optimize, pbr_pack | MUTATING |
| `gimp_system_tool` | status, help, diagnostics, cache, config, performance, tools, version | mixed |
| `gimp_workspace_tool` | list_images, current_image, undo_group_start, undo_group_end, get_metadata, set_resolution, set_unit; `undo`, `redo` and `undo_count` return `not_implemented` | mixed |
| `gimp_channel_tool` | create, delete, list, set_color, set_opacity, set_show_masked, duplicate, info | MUTATING |
| `gimp_animation_tool` | list_frames, frame_count, set_frame_delay (XCF and GIF), export_gif, optimize_for_gif | MUTATING |
| `gimp_paths_tool` | delete, list, stroke, import_svg, export_svg, set_name, get_points; `create` returns `not_implemented` | MUTATING |
| `gimp_parasites_tool` | list, attach, detach, get (image/drawable XCF metadata), get_animation_delay | MUTATING |
| `gimp_gmic_tool` | list_categories, list_filters (names only); `apply` and `apply_named` return `not_implemented` | MUTATING |
| `gimp_gegl_tool` | list_ops, apply (stays an editable filter in XCF files and open images, unless `merge` is set) | MUTATING |
| `gimp_color_management_tool` | profile_info, get_effective_profile, assign_profile, convert_profile, simulation_profile, list_profiles; `soft_proofing` returns `not_implemented` | MUTATING |
| `gimp_pdb_tool` | **universal proxy**: any GIMP PDB procedure by name + args | MUTATING |
| `gimp_snapshot_tool` | `get_state_snapshot`: base64 PNG of the open image or of a file (region crop, max_size) | READ_ONLY |

### Agent Lab tools

| Tool | Ops | Mode |
|------|-----|------|
| `gimp_bridge_tool` | status, install, execution_mode, ping, list_open_images | `install` copies the plug-in into the GIMP profile, the rest only read |
| `gimp_render_tool` | bridge_status, capture_active, get_image_summary | writes capture file |
| `gimp_validation_tool` | validate_image, check_resolution, check_alpha, check_icc, audit_texture, audit_pbr_pack | READ_ONLY |
| `gimp_import_tool` | import_file, from_blender_render, list_staging, push_unity | MUTATING |
| `gimp_vision_refine_tool` | review_bundle, texture_review, validate_folder, ai_refine_loop | mixed |
| `gimp_sim_art_tool` | list_templates, gazebo_model_icons, build_atlas, build_decal_sheet, vrchat_icon_batch, stage_for_robotics, and more | MUTATING |
| `gimp_live_status` | no parameters; legacy, prefer `gimp_bridge_tool` | READ_ONLY |

`gimp_snapshot_tool` in the table above is the eighth Agent Lab tool.

## Tools that run inside GIMP

The gegl, pdb, channel, paths, parasites, color management and workspace tools,
most layer operations, and the animation tool (see below) run Python code in GIMP 3.2. `gimp_ops.py` holds that
code. There are two ways to run it:

- **Headless**: every call starts its own GIMP (about 5 to 12 seconds, about 40
  when the plug-in cache is missing). No image is open in it, so pass an image
  file.
- **Live Bridge**: the GIMP you have open runs the code. Tools with `image_id`
  can work on an open image; the ID may be omitted when only one is open.

Image files:

- `input_path` (paths, parasites and animation: `image_path`) is the file to work on.
- `output_path` is where the result goes. Without it an XCF file is updated in
  place; other formats need it. Set `overwrite` to replace another existing file.
- Channels, paths, parasites and the simulation profile are only stored in XCF.
- PNG, JPEG, TIFF, WebP, PSD and XCF files keep the color profile of the image.

`gimp_pdb_tool` takes the arguments in order, without the run mode. Images and
layers are passed as IDs, files as paths, colors as `#rrggbb`, enums by name.
With `input_path`, `"$image"`, `"$layer"` and `"$layers"` stand for the loaded
file:

```python
gimp_pdb_tool("gimp-image-get-width", ["$image"], input_path="photo.png")
gimp_pdb_tool("gimp-drawable-invert", ["$layer", False], input_path="photo.png", output_path="inverted.png")
gimp_gegl_tool("apply", "gaussian-blur", '{"std-dev-x": 5, "std-dev-y": 5}', input_path="photo.png", output_path="blurred.png")
```

### Animations

In an XCF file each layer is a frame. Frame 0 is the bottom layer, and the delay
is part of the layer name, such as `Frame 1 (100ms)`. GIMP also reads
`(replace)` and `(combine)` in the name: whether a frame replaces the one before
it or is drawn over it.

- `list_frames` and `frame_count` need GIMP for XCF files only.
- `set_frame_delay` changes `frame_index`, or all frames without it. An XCF file
  is updated in place unless `output_path` is given. A GIF needs `output_path`
  (the same path with `overwrite` replaces it). Only the delays in the GIF
  change, in steps of 10 ms, and GIMP is not needed. Other formats are refused.
- `export_gif` and `optimize_for_gif` always need GIMP and accept every file it
  can load. `frame_delay_ms` is the delay of frames that have none.
  `export_gif` plays once with `loop_forever=False`.
- A GIF has up to 255 colors here and no partial transparency: layer opacity and
  blend modes are ignored. Hidden layers are exported too, a layer group becomes
  one frame.

```python
gimp_animation_tool("set_frame_delay", "walk.xcf", frame_delay_ms=80, frame_index=2)
gimp_animation_tool("export_gif", "walk.xcf", output_path="walk.gif", frame_delay_ms=120)
gimp_animation_tool("set_frame_delay", "walk.gif", output_path="slow.gif", frame_delay_ms=300)
```

### Not possible in GIMP 3.2

These return `success: false` and an error that starts with `not_implemented`:

| Operation | Why |
|-----------|-----|
| workspace `undo`, `redo`, `undo_count` | plug-ins can group undo steps, but not undo, redo or count them |
| workspace `current_image` with several open images | GIMP does not tell plug-ins which image is active |
| color management `soft_proofing` | plug-ins can set the simulation profile, but not switch the proof view |
| gmic `apply`, `apply_named` | GIMP 3 has no `plug-in-gmic` procedure; use `gimp_gegl_tool` |
| paths `create` | GIMP 3.2.6 loses paths when it reloads an XCF with an empty path; use `import_svg` |
| PDB arguments that are arrays of numbers | GIMP's Python binding cannot set them |

## Agentic

`agentic_gimp_workflow` plans multi-step edits via `ctx.sample()` with
client-side fallback. Prompts: `gimp_edit_session`, `gimp_batch_folder_prep`,
`gimp_color_grading_pass`, `gimp_agentic_sampling_hint`. Resources:
`resource://gimp/documentation/*`, `skill://gimp-expert/SKILL.md`.
Prefab card: `gimp_capabilities_card` (`app=True`).

The other agentic tools are `generate_image`, `intelligent_image_processing`
and `conversational_gimp_assistant`.

## Two servers, two tool sets

The names above are what the stdio server (`python -m gimp_mcp.main`) registers.
The webapp backend (`gimp_mcp.http_app`) registers the portmanteau and Agent Lab
tools too, plus older single-purpose tools such as `resize_image` and
`load_image`, but not the four agentic tools. `/api/v1/tool` takes
`{"tool": name, "params": {...}}`. Both servers register the prompts and resources.

The file, transform, color and filter tools work on image files and refuse to
replace an existing output file. Tools marked mixed read or write depending on
the operation, so their MCP annotation is not read-only.

## Demos

The Demo Studio page of the webapp plays demos step by step: each step shows its
tool call, its answer and the picture before and after. The built-in demos are in
`src/gimp_mcp/demos/builtin.json`, their images and licences in
`src/gimp_mcp/demos/samples/`. Most steps need GIMP, open or headless.

Demos made on the page are saved as JSON files in `~/.gimp-mcp/demos`;
`GIMP_MCP_DEMOS_DIR` changes the folder. A demo has a `name`, a `description`, a
`sample` or an `input_path`, and `steps` with `label`, `tool` and `params`. In the
parameters, `{input}` is the image of the demo, `{previous}` the file written by the
step before, and `{out}` the output folder of the run.

"Send to depot" uploads the latest image of a run to depot-mcp at
`http://127.0.0.1:10727`; `DEPOT_MCP_URL` changes the address.

| Route | Purpose |
|-------|---------|
| `GET /api/demos` | All demos with their steps, and the sample images |
| `POST /api/demos`, `PUT /api/demos/{id}`, `DELETE /api/demos/{id}` | Create, change, delete a saved demo |
| `POST /api/demos/{id}/duplicate` | Copy any demo into the saved ones |
| `POST /api/demos/runs` | Start a run: `{"demo_id": "...", "input_path": "optional image"}` |
| `POST /api/demos/runs/{run_id}/step` | Run the next step: `{"index": 0}`. A failed step can be run again |
| `GET /api/demos/runs/{run_id}/result` | Download the latest image |
| `POST /api/demos/runs/{run_id}/depot` | Send the latest image to depot-mcp |
| `POST /api/demos/run` | Run a whole demo in one request |

## REST (webapp-consumed)

`/api/health`, `/api/status`, `/api/capabilities`, `/api/sota`,
`/api/skills`, `/api/tools`, `/api/demos`, `/api/llm/detect`,
`/api/llm/chat`, `/api/llm/understand`, `/api/llm/suggest`,
`/api/v1/tool`, `/api/v1/diagnostics`, `POST /api/shutdown`.
