---
name: gimp-expert
description: Professional image editing with GIMP 3 via portmanteau tools, PDB proxy, batch pipelines, and live bridge workflows.
---
# GIMP MCP Expert

## When to use

- Multi-step edits (load → transform → color → export) with explicit paths.
- Batch folders: always set **separate output directories**; never overwrite masters.
- When **sampling** is available, use `agentic_gimp_workflow` for a one-shot plan, then execute with portmanteau tools.
- For operations not covered by the 17 portmanteaus, use the **`gimp_pdb_tool` universal proxy** to call any GIMP PDB procedure directly.

## Portmanteau tools

| Tool | Role |
|------|------|
| `gimp_file_tool` | load, save, convert, info, validate, list_formats |
| `gimp_transform_tool` | resize, crop, rotate, flip, scale, perspective, autocrop |
| `gimp_color_tool` | brightness_contrast, levels, curves, hue_saturation, … |
| `gimp_filter_tool` | blur, sharpen, noise, artistic, … |
| `gimp_layer_tool` | create, duplicate, merge, flatten, … |
| `gimp_analysis_tool` | quality, statistics, histogram, compare, … |
| `gimp_batch_tool` | folder resize/convert/watermark |
| `gimp_system_tool` | status, help, diagnostics, version |
| `gimp_pdb_tool` | **Universal PDB proxy** - call any GIMP procedure by name (selections, text, channels, plug-ins, etc.) |
| `gimp_workspace_tool` | list images, undo groups, metadata, resolution (undo, redo: `not_implemented`) |
| `gimp_channel_tool` | create, delete, list, set color/opacity, duplicate channels |
| `gimp_animation_tool` | list frames, set delay, optimize/export GIF |
| `gimp_paths_tool` | delete, stroke, rename, import/export SVG, vector paths (create: `not_implemented`) |
| `gimp_parasites_tool` | XCF metadata: list, attach, detach parasites on images/drawables |
| `gimp_gmic_tool` | G'MIC filter names; applying them returns `not_implemented`, use `gimp_gegl_tool` |
| `gimp_gegl_tool` | GEGL non-destructive editing operations |
| `gimp_color_management_tool` | ICC profiles, assignment, conversion, simulation profile (soft proofing: `not_implemented`) |

## gimp_pdb_tool

A generic escape hatch that accepts a **procedure name** (e.g. `gimp-selection-all`, `gimp-drawable-invert`, `gimp-text-layer-set-font`) and optional **positional args**. Runs via Live Bridge (TCP to running GIMP) or Headless CLI (batch mode). Use this for any operation not yet wrapped by the domain tools.

### Examples
- `gimp_pdb_tool("gimp-selection-all", [image_id])` - select entire image
- `gimp_pdb_tool("gimp-selection-feather", [image_id, 5.0])` - feather selection
- `gimp_pdb_tool("gimp-text-layer-set-font", [layer_id, "Arial"])` - change text font
- `gimp_pdb_tool("gimp-drawable-invert", ["$layer", False], input_path="in.png", output_path="out.png")` - invert a file (headless GIMP has no open image)

## Safety

- Respect **allowed_directories** in server config.
- Prefer **copy-on-write** outputs (`output_path` distinct from `input_path`).
- If GIMP is headless-only, avoid live UI assumptions; use CLI/script-fu operations.

## FastMCP 3.2

- **Resources**: `resource://gimp/documentation/llms`, `resource://gimp/documentation/capabilities`
- **Skills**: this file at `skill://gimp-expert/SKILL.md`
- **Prompts**: `gimp_edit_session`, `gimp_batch_folder_prep`, `gimp_color_grading_pass`, `gimp_agentic_sampling_hint`
- **Prefab**: `gimp_capabilities_card` (rich UI in capable hosts)
