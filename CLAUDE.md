# CLAUDE.md — gimp-mcp

FastMCP 3.2+ server for professional image editing using GIMP.

## Quick Start
```powershell
uv run python -m gimp_mcp.main          # stdio
set MCP_PORT=10773 && uv run python -m gimp_mcp.main  # SSE
just lint                                # Ruff + Biome
```

## Ports
- Frontend: 10772, Backend: 10773, GIMP Bridge: 10824, Logging: 11062

## 17 Portmanteau Tools
| Tool | Operations | Mode |
|------|-----------|------|
| `gimp_file_tool` | load, save, convert, info, validate, list_formats | READ_ONLY / MUTATING |
| `gimp_transform_tool` | resize, crop, rotate, flip, scale, perspective, autocrop | MUTATING |
| `gimp_color_tool` | brightness_contrast, levels, curves, color_balance, HSL, colorize, threshold, posterize, desaturate, invert, auto_levels, auto_color | MUTATING |
| `gimp_filter_tool` | blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow | MUTATING |
| `gimp_layer_tool` | create, duplicate, delete, merge, flatten, reorder, properties, rename, visibility, add_text, remove_background, info | MUTATING |
| `gimp_analysis_tool` | quality, statistics, histogram, compare, detect_issues, report, color_profile, metadata | READ_ONLY |
| `gimp_batch_tool` | resize, convert, process, watermark, rename, optimize, pbr_pack | MUTATING |
| `gimp_system_tool` | status, help, diagnostics, cache, config, performance, tools, version | mixed |
| `gimp_workspace_tool` | list_images, current_image, undo groups, metadata, resolution (undo/redo: not_implemented) | mixed |
| `gimp_channel_tool` | create, delete, list, set_color, set_opacity, show_masked, duplicate, info | MUTATING |
| `gimp_animation_tool` | list_frames, set_frame_delay, optimize_for_gif, export_gif, frame_count | MUTATING |
| `gimp_paths_tool` | delete, list, stroke, import/export SVG, set_name, get_points (create: not_implemented) | MUTATING |
| `gimp_parasites_tool` | list/attach/detach image/drawable parasites | MUTATING |
| `gimp_color_management_tool` | profile_info, assign/convert profile, simulation, list_profiles (soft_proofing: not_implemented) | mixed |
| `gimp_gegl_tool` | list_ops, apply (non-destructive GEGL graph) | MUTATING |
| `gimp_gmic_tool` | list_categories, list_filters (apply, apply_named: not_implemented) | MUTATING |
| `gimp_pdb_tool` | Call ANY GIMP PDB procedure by name | MUTATING |

## Linting
- Python: `ruff` (E/F/W/I/B/S/UP/RUF, line length 120)
- Webapp: `biome` (no console.log)
