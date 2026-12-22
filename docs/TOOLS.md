# Tools — gimp-mcp

29 MCP tools: 17 portmanteau, 8 Agent Lab, 4 agentic. Nearly all portmanteau and
Agent Lab tools take an `operation` param and return
`{success, message, data, operation}`. Full schemas: Tools Explorer page
(`http://localhost:10772`) or `GET /api/tools`.

| Tool | Ops | Mode |
|------|-----|------|
| `gimp_file_tool` | load, save, convert, info, validate, list_formats | mixed |
| `gimp_transform_tool` | resize, crop, rotate, flip, scale, perspective, autocrop | MUTATING |
| `gimp_color_tool` | brightness_contrast, levels, curves, HSL, balance, auto, invert, threshold, posterize, desaturate, colorize | MUTATING |
| `gimp_filter_tool` | blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow | MUTATING |
| `gimp_layer_tool` | create, duplicate, merge, flatten, opacity, blend, reorder, info | MUTATING |
| `gimp_analysis_tool` | quality, statistics, histogram, compare, detect_issues, report, color_profile, metadata | READ_ONLY |
| `gimp_batch_tool` | resize, convert, process, watermark, rename, optimize, pbr_pack | MUTATING |
| `gimp_system_tool` | status, help, diagnostics, cache, config, performance, tools, version | READ_ONLY |
| `gimp_workspace_tool` | list_images, current_image, undo, redo, metadata, resolution | READ_ONLY |
| `gimp_channel_tool` | create, delete, list, set_color, set_opacity, duplicate, info | MUTATING |
| `gimp_animation_tool` | list_frames, set_frame_delay, optimize_for_gif, export_gif, frame_count | MUTATING |
| `gimp_paths_tool` | create, delete, list, stroke, import/export SVG, set_name, get_points | MUTATING |
| `gimp_parasites_tool` | list, attach, detach (image/drawable XCF metadata) | MUTATING |
| `gimp_gmic_tool` | list_categories, apply, apply_named, list_filters (500+ filters) | MUTATING |
| `gimp_gegl_tool` | list_ops, apply (non-destructive) | MUTATING |
| `gimp_color_management_tool` | profile_info, assign, convert, soft_proofing | MUTATING |
| `gimp_pdb_tool` | **universal proxy**: any GIMP PDB procedure by name + args | MUTATING |
| `gimp_snapshot_tool` | `get_state_snapshot`: live base64 PNG (region crop, max_size) | READ_ONLY |

### Agent Lab tools

| Tool | Ops | Mode |
|------|-----|------|
| `gimp_bridge_tool` | status, execution_mode, ping, list_open_images | READ_ONLY |
| `gimp_render_tool` | bridge_status, capture_active, get_image_summary | writes capture file |
| `gimp_validation_tool` | validate_image, check_resolution, check_alpha, check_icc, audit_texture, audit_pbr_pack | READ_ONLY |
| `gimp_import_tool` | import_file, from_blender_render, list_staging, push_unity | MUTATING |
| `gimp_vision_refine_tool` | review_bundle, texture_review, validate_folder, ai_refine_loop | mixed |
| `gimp_sim_art_tool` | list_templates, gazebo_model_icons, build_atlas, build_decal_sheet, vrchat_icon_batch, stage_for_robotics, and more | MUTATING |
| `gimp_live_status` | no parameters; legacy, prefer `gimp_bridge_tool` | READ_ONLY |

`gimp_snapshot_tool` in the table above is the eighth Agent Lab tool.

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
The webapp backend (`gimp_mcp.http_app`) registers a different set: the Agent Lab
tools plus older single-purpose tools such as `resize_image` and `load_image`.
It does not register the portmanteau tools, so `/api/v1/tool` cannot call them.
Prompts and resources are currently registered only by the webapp backend.

## REST (webapp-consumed)

`/api/health`, `/api/status`, `/api/capabilities`, `/api/sota`,
`/api/skills`, `/api/tools`, `/api/demos`, `/api/llm/detect`,
`/api/llm/chat`, `/api/llm/understand`, `/api/llm/suggest`,
`/api/v1/tool`, `/api/v1/diagnostics`, `POST /api/shutdown`.
