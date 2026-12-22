# gimp-mcp — GitHub Copilot instructions

## Session Context

Before starting work in this repo, load tool awareness for gimp-mcp (see `.cursorrules` for the full prompt):

- 29 MCP tools (17 portmanteau, 8 Agent Lab, 4 agentic) led by `gimp_file_tool`, `gimp_transform_tool`, `gimp_color_tool`, `gimp_filter_tool`, `gimp_layer_tool`, `gimp_analysis_tool`, `gimp_batch_tool`, `gimp_system_tool`, plus the universal `gimp_pdb_tool` proxy for any of GIMP's ~1000 PDB procedures.
- Transports: stdio via `uv run python -m gimp_mcp.main`; HTTP backend on port 10773 (`src/gimp_mcp/http_app.py`); frontend on 10772; live GIMP bridge on 10824 with headless CLI fallback.
- Key files: `src/gimp_mcp/main.py`, `src/gimp_mcp/http_app.py`, `src/gimp_mcp/bridge_wrapper.py`, `skills/gimp-expert/SKILL.md`.
- Gates: `uv run ruff check src/`, `uv run pytest tests/ -q`, frontend `tsc --noEmit` + `biome ci`.
