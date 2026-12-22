
## [Unreleased] - 2026-12-22

### Fixed
- The metrics server on port 9073 listened on all network interfaces, which makes Windows Firewall prompt. It now uses `127.0.0.1`; set `PROMETHEUS_HOST=0.0.0.0` to open it (the Docker image does)
- Tools that run code inside GIMP work on GIMP 3.2. Each operation is checked against GIMP 3.2.6 in `tests/test_real_gimp.py`:
  - `gimp_gegl_tool` lists the available operations and applies them as filters; both used functions that GIMP 3 does not have
  - `gimp_pdb_tool` returns the values of a procedure instead of the text of a `Gimp.ValueArray`, converts arguments to the types the procedure expects, and reports unknown procedures and failed calls
  - `gimp_channel_tool`, `gimp_paths_tool`, `gimp_parasites_tool`, `gimp_color_management_tool` and `gimp_workspace_tool` use the GIMP 3 API and save their changes
  - `gimp_layer_tool` keeps the other layers, blend modes and opacity when it edits an XCF file
  - `gimp_snapshot_tool` and the capture operation of `gimp_render_tool` no longer flatten the open image
- `gimp_animation_tool`:
  - `set_frame_delay` replaced an animated GIF with its first or selected frame. It now changes only the delays and keeps all frames, colors and the loop count
  - All operations work on XCF files, where layers are frames; they failed on every XCF
  - `export_gif` and `optimize_for_gif` failed on every file. GIMP now writes the GIF
  - `loop_forever=False` plays the GIF once instead of forever
- A headless call starts GIMP without its interface. It failed whenever another GIMP was open
- Live Bridge: the plug-in serves until GIMP is closed and returns what the code printed. It ended as soon as it was started, and every call fell back to headless. Run `just bridge-install` to update the installed plug-in
- `start.ps1` installed the bridge plug-in into an old GIMP 3.0 profile or a leftover Windows Store folder instead of the profile of the installed GIMP, and ended a running bridge
- `start.ps1 -RestartGimp` starts GIMP when it was not open, and brings the bridge up
- Webapp: the status pages never got the state of the bridge and always showed it as offline. The dashboard also sent web requests to the bridge port, which blocked the bridge for up to 10 seconds each; the bridge now refuses them at once
- The onboarding link on the dashboard led to a page that does not exist
- The bridge no longer makes GIMP report a missing locale folder at every start
- PNG, JPEG, TIFF and WebP files saved by these tools keep the color profile of the image
- Tool names in docs, prompts, help output and metadata now match the registered `*_tool` names (`gimp_file` -> `gimp_file_tool`); agentic tool is `agentic_gimp_workflow`
- Tool counts: 30 MCP tools (17 portmanteau, 8 Agent Lab, 4 agentic, 1 capabilities card)
- `gimp_file_tool` (save, convert), `gimp_transform_tool`, `gimp_color_tool` and `gimp_filter_tool` failed on every call because the wrappers passed parameters the functions do not have
- `gimp_color_tool` reaches curves, color balance, colorize and levels settings; `gimp_transform_tool` gains `scale_factor` and `corners`; color balance no longer applies the cyan-red shift twice
- Tools that write files or change the open image are no longer annotated `readOnlyHint: true`
- `gimp_workspace_tool` and `gimp_channel_tool` list operations failed on their own results
- Webapp demos and `/api/v1/tool`: a tool-level failure is reported as a failure
- `/api/tools` and `/api/v1/diagnostics` returned an empty tool list, which left the Tools page blank
- `gimp_file_tool` `operation=info` reported itself as `load`
- Default `process_timeout` raised from 30 to 120 seconds: a first headless GIMP start scans all plug-ins, about 40 seconds, and was killed before it could save the result
- `gimp_system_tool` version output and both health endpoints report the real package and FastMCP versions
- `gimp_system_tool` `operation=tools` lists all 17 portmanteau tools (was 8)
- The webapp backend finds the installed GIMP, so tools that run inside GIMP work without an open GIMP window
- Headless GIMP runs without opening a console window on Windows
- `start.ps1` and the `justfile` opened the dashboard to every device on the network, without a login. It now listens on `127.0.0.1` only
- `gimp_layer_tool` `create` failed with `fill_color="black"`. It now takes any CSS color name or `#rrggbb`
- `gimp_gegl_tool` `color-to-alpha` had no effect on an image without transparency
- `gimp_analysis_tool` `compare` returns `identical` and `similar` as booleans; they were the text "True" or "False", and the structured answer was missing
- Ruff and Biome errors; bare `pytest` now collects only `tests/`

### Added
- Demo Studio plays demos one step at a time (next, run all, restart, retry). Each step shows its tool call, its answer and a before and after picture; a failed step is shown as failed
- Saved demos: create, edit, duplicate and delete your own on the Demo Studio page. They are stored in `~/.gimp-mcp/demos`. "Send to depot" uploads a result to depot-mcp
- Nine built-in demos that run in GIMP, on three CC0 or public domain photos and a rendered vase
- `gimp_layer_tool`: `add_text` (font, color, outline, position) and `remove_background` (plain backgrounds, reports how much became transparent)
- `gimp_snapshot_tool`: `input_path` looks at a file, also XCF, without the live bridge
- The bridge starts together with the GIMP window. `GIMP_MCP_BRIDGE_AUTOSTART=0` in the environment of GIMP turns this off
- `gimp_bridge_tool` `install`: puts the bridge plug-in into the profile of the installed GIMP, also from the MCPB bundle. `start.ps1`, `just bridge-install` and a dashboard button use the same routine. `status` reports what is missing in `next_step`
- Webapp: new dashboard hero with the state of the server, GIMP and the bridge, and the next setup step
- `/api/status` reports GIMP and the bridge; it was the same as `/api/health`
- `input_path`, `output_path`, `image_id`, `layer_index` and `overwrite` on the tools that run inside GIMP: a headless GIMP has no open image, so they load the file, change it and save it
- `gimp_pdb_tool`: `"$image"`, `"$layer"` and `"$layers"` stand for the loaded file
- `gimp_gegl_tool`: `merge` renders the operation into the layer
- `tests/test_gimp_code.py` (generated code, without GIMP) and `tests/test_real_gimp.py` (all operations in a real GIMP, skipped when it is not installed)
- `GIMP_MCP_BRIDGE_PORT` environment variable for the port of the bridge plug-in
- `tests/test_surface_consistency.py`: fails when docs or metadata name unregistered tools
- `tests/test_mcp_surface.py`: calls the image tools through MCP and runs every demo
- The webapp backend registers the portmanteau tools; the stdio server registers the prompts, resources and capabilities card

### Changed
- The demos moved from `demos/*.py` into the package (`src/gimp_mcp/demos`), so that installed copies have them. `meme_generator` and `iterative_bg_remove` work now, `agentic_edit_demo` and `snapshot_zoom_demo` are demos on the page instead of scripts
- `gimp_animation_tool`: `set_frame_delay` on a GIF needs `output_path`, and existing output files are only replaced with the new `overwrite` parameter. The GIF exports need GIMP
- What GIMP 3.2 cannot do returns `not_implemented`: undo, redo and undo count, soft proofing, G'MIC filters, creating an empty path, PDB arguments that are arrays of numbers
- `gmic_art_pipeline` is now `art_pipeline` and uses GEGL filters

### Removed
- Four dead scripts in `webapp/backend/tests` (`test_fastmcp.py`, `test_tools.py`, `test_tool_decorator.py`, `test_new_tools.py`) that import removed modules or contain no tests

## [Unreleased] — 2026-10-08

### Added
- REST: `GET /api/capabilities` (standard shape), `GET /api/v1/diagnostics` (CUA-NSIS), `POST /api/shutdown` (orderly fleet-launcher exit)
- Docs: `docs/ONBOARDING.md`, `docs/CONFIGURATION.md`, `docs/DEVELOPMENT.md`, `docs/TOOLS.md`, `docs/TROUBLESHOOTING.md`
- Dashboard under-hero onboarding cue (`data-testid="onboarding-cue"`, shows when backend offline)
- `start.bat` root launcher (delegates to `start.ps1`); `just fmt` recipe
- NSIS: vendored fleet `mcp-clients.nsh` + register/unregister hooks (client registration on install)
- Session context: `.cursorrules` Session Context section, `.windsurfrules`, `.github/copilot-instructions.md`, `.claude-plugin/` (+ hooks)
- Frontend: `@tauri-apps/api` dependency, `bun.lock` committed, Tauri-gated backend URL in api-docs

### Fixed
- Biome 2.x: removed `preset` key (hard error); fixed unused `checkBackendHealth` (chat), `addLog` (dashboard)
- `justfile`: joined split `Set-Location` recipe lines (`;`), `pwsh` → `powershell.exe` in build-native
- `glama.json`: version 4.6.0, 18 tools (was stale 4.1.0/9)
- `.gitignore`: added `.venv/`, `node_modules/`, `reports/`, `*.mcpb`, `*.bak.*`, un-ignored root `start.bat`
- Contrast: `text-slate-400/500` → `text-slate-300` (demos, chat)
- Installed missing `.git/hooks/pre-commit`
- README/INSTALL: Claude Desktop config snippet + release-bundle install notes

## [Unreleased] — 2026-07-21

### Added
- SOTA chat compliance: localStorage persistence, 5 personalities with skills-as-preprompt, 8 clickable example prompts, Export/Clear, TTS/STT speech, model/provider controls, `data-testid` attributes
- `webapp/frontend/src/common/speech.ts` — shared TTS/STT module (Web Speech API)

### Fixed
- CORS middleware: `_mcp.add_middleware()` → `_mcp.http_app().add_middleware()` — FastMCP was passing starlette kwargs to wrong signature

## [4.6.0] — 2026-06-14

### Added
- Tauri native wrapper (native/ directory) with bundle.resources + std::process::Command
- CUA-NSIS: just cua-nsis-test recipe, scripts/cua-smoke.py, scripts/cua-nsis-config.json
- Tauri CORS: tauri://localhost origins for WebView API access
- NSIS installer at dist/ and native/target/release/bundle/nsis/

### Changed
- Frontend API calls use absolute http://127.0.0.1:{port} URLs in production build
- CORS middleware includes allow_origin_regex for tauri.localhost
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [4.6.0] - 2026-05-28

### Added
- **Agent Lab Phase 6**: PBR texture pack batch (`gimp_batch` → `pbr_pack`)
- `audit_pbr_pack` validation + `utils/pbr_presets.py`
- Decal UV sheets: `gimp_sim_art` → `build_decal_sheet` with margin/bleed atlas layout
- `gimp_vision_refine` → `ai_refine_loop` with Tripo/Rodin handoff manifest (`utils/ai_mesh_handoff.py`)
- CI fleet smoke: `scripts/fleet_e2e_smoke.py --offline --strict`
- Phase 6 tests: `tests/test_phase6_tools.py`

## [4.5.2] - 2026-05-28

### Added
- Fleet E2E smoke script (`scripts/fleet_e2e_smoke.py`)
- MCPB release workflow (tag `v*` uploads `.mcpb`)
- Avatar HTTP API import path in `fleet_sim_handoff`
- Webapp Sim Art auto-import fields

### Changed
- robotics-mcp / avatar-mcp integration via HTTP (documented in fleet docs)

## [4.5.1] - 2026-05-28

### Added
- Automated sim-art import: Gazebo model thumbnails, avatar `.thumb.png`, batch match by model name
- MCPB manifest v4.5.1; `build_mcpb.py` bundles install + fleet docs
- Expanded `docs/readme/INSTALL.md` with MCPB and Agent Lab pipeline steps

## [4.5.0] - 2026-05-28

### Added
- **Agent Lab Phase 5**: `gimp_sim_art_tool` for Gazebo icons, texture atlases, VRChat batch
- `utils/sim_art_templates.py`, `utils/fleet_sim_pipeline.py`
- `scripts/sim_art_pipeline.py`, `scripts/run-sim-art-pipeline.ps1`
- `docs/SIM_ART_PIPELINE.md`, webapp Agent Tools Sim Art tab

## [4.4.0] - 2026-05-28

### Added
- **Agent Lab Phase 4**: Prometheus metrics (`utils/telemetry.py`), JSON logging (`utils/structured_logging.py`)
- `/api/metrics` and sidecar `:9073` scrape endpoint
- `Dockerfile`, `docker-compose.yml` with `--profile monitoring`
- `scripts/smoke_test.py`, GHCR `docker-publish` workflow
- `docs/MONITORING.md`, `docs/DOCKER.md`

### Changed
- Optional `monitoring` extra: `prometheus-client`
- Bridge status updates Prometheus gauges

## [4.3.0] - 2026-05-28

### Added
- **Agent Lab Phase 3**: `gimp_import_tool`, `gimp_vision_refine_tool`, fleet texture pipeline
- `utils/fleet_pipeline.py`, `scripts/fleet_pipeline.py`, `scripts/run-fleet-pipeline.ps1`
- `docs/FLEET_PIPELINE.md` — blender → gimp → unity texture handoff
- Webapp Agent Tools **Fleet** tab

## [4.2.0] - 2026-05-28

### Added
- **Agent Lab Phase 2**: `gimp_validation_tool` (validate_image, check_resolution, check_alpha, check_icc, audit_texture)
- Webapp **Agent Tools** page (`/agent-tools`) with Bridge, Vision, Validation, and Capture Gallery tabs
- `POST /api/v1/tool` bridge in `http_app.py` for webapp MCP tool calls
- Shared `tools/agent_lab_registration.py` for CLI + webapp tool registration

### Changed
- `server.py` registers Agent Lab tools for webapp backend
- Dashboard bridge port display updated to **10824**

## [4.1.1] - 2026-05-28

### Added
- **Agent Lab Phase 1**: `gimp_bridge_tool` (status, execution_mode, ping, list_open_images) and `gimp_render_tool` (bridge_status, capture_active, get_image_summary)
- `utils/gimp_runtime.py` and `utils/execution_mode.py` for Hands-In vs Hands-Off agent guidance
- `docs/COMPETITIVE_ANALYSIS.md` and `docs/ROADMAP.md`
- `tests/test_phase1_tools.py`

### Changed
- Bridge TCP port documented as **10824** fleet standard (replaces stale 10775 references)
- `gimp_live_status` delegates to `gimp_bridge` (kept for backwards compatibility)

## [4.1.0] - 2026-05-19

### Added
- **Generic PDB Proxy Tool** (`gimp_pdb`): Universal escape hatch to GIMP's full ~1000-procedure PDB. Accepts any procedure name + positional args, generates Python-Fu code on the fly. Registered on both CLI and webapp servers.
- **AI Image Generation**: Three real backends — Google Gemini Imagen, Stability AI, BFL/Flux. Switchable via `model` parameter on `generate_image` tool. API keys configured through Settings page or env vars (`GEMINI_API_KEY`, `STABILITY_API_KEY`, `BFL_API_KEY`).
- **Local LLM (Glom On)**: Auto-detect Ollama (:11434) and LM Studio (:1234) running on localhost. Settings dropdown to select provider and model. Multimodal models (Gemma 4:4B, LLaVA, etc.) supported for image understanding.
- **Chat Page**: Now tries local LLM first, falls back to cloud API. Provider indicator shows which LLM is active.
- **Image Understanding API**: `/api/llm/understand` and `/api/llm/suggest` endpoints — multimodal LLM can describe an image or propose GIMP operations to achieve a requested edit.
- **Settings Page**: API key management for all three AI providers + local LLM provider/model dropdown with Glom On scan button.
- **9 New Portmanteau Tools** — 17 total:
  - `gimp_workspace` (10 ops): list images, undo/redo, undo groups, metadata, resolution
  - `gimp_channel` (8 ops): create, delete, list, set color/opacity, duplicate channels
  - `gimp_gmic` (4 ops): G'MIC filter integration — 500+ filters via plug-in-gmic
  - `gimp_gegl` (2 ops): GEGL non-destructive editing operations
  - `gimp_color_management` (7 ops): ICC profiles, assignment, conversion, soft proofing
  - `gimp_animation` (5 ops): list frames, set delay, optimize/export GIF
  - `gimp_paths` (8 ops): create, delete, stroke, import/export SVG, vector paths
  - `gimp_parasites` (9 ops): XCF metadata — list, attach, detach parasites on images/drawables
- **SOTA Webapp Dashboard**: 5 new fleet-standard pages — Dashboard, Apps Hub, Chat, Skills, API Docs
- **State Management**: Zustand store for app state, toast notifications, global logger modal, help modal.
- **Standalone GIMP 3.2.4 Support**: Detects and uses standalone (non-Store) GIMP via `gimp-console-3.exe`. Uninstalled sandboxed Windows Store version.
- **GIMP Bridge Plugin**: Auto-installed to GIMP's plug-ins directory. Port changed to 10775 (10774 was squatted by Store remnants). `--restart-gimp` start.ps1 flag.
- **Fleet-wide `strictPort: true`**: Added to 63 repos' vite.config files to prevent silent port drift.

### Changed
- **CLI Batch Mode Fix**: Replaced hanging `pdb.gimp_quit(1)` with `--quit` flag. Fixed `\U` unicode escape bug in temp file paths. Both Script-Fu and Python-Fu modes work.
- **PDB Proxy Code Gen**: Uses `gi.repository.Gimp.get_pdb()` for GIMP 3 (no `gimpfu` module) with `lookup_procedure`/`create_config`/`run` pattern. Falls back to gimpfu for GIMP 2.x bridge.
- **GIMP Detector**: Added Windows Store path detection via process list and package directory scan.
- **justfile**: Expanded from 6 to 21 recipes covering startup, bridge, PDB, testing, cleaning.

### Fixed
- Port squatters on 10772/10773/10774 from repos missing `strictPort: true`.
- `start.ps1` port clearing now verifies port is actually free after kill attempts.

## [4.0.1] - 2026-04-27

### Added
- **Industrial Startup Script**: Root `start.ps1` with `-Headless`, `-BackendOnly`, and `-NoBrowser` support.
- **Improved Port Handling**: Automatic TCP squatter termination and health-check polling.

## [4.0.0] - 2026-03-24

### Added
- **SOTA v13.1 Industrial Modernization**: Comprehensive refactor of the entire control plane.
- **Centralized Schema Registry**: Implementation of `schemas.py` with 17+ Pydantic request models.
- **Standardized Response Interface**: `GimpToolOutput[T]` generic wrapper for consistent success/error signaling and telemetry.
- **Enhanced Error Handling**: Centralized `handle_operation_error` in `BaseToolCategory`.

### Changed
- **Tool Documentation**: All tools and parameters expanded to 50-200 character LLM-optimized range.
- **Validation Layer**: Replaced legacy dictionary inputs with strict Pydantic validation.
- **Layer Management**: Refactored to utilize structured request models.
- **Image Analysis**: Refactored to utilize structured request models.
- **Performance Tools**: Modernized with caching and resource monitoring schemas.
- **Help System**: Transitioned to schema-backed dynamic documentation.

### Fixed
- Resolved 20+ linting issues related to unused imports and undefined names.
- Fixed circular dependency risks in tool registration.
- Corrected missing `Path` and optional type annotations in batch processing.

---

## [3.0.0] - 2026-01-19

### Added
- **AI Image Generation System**: Revolutionary conversational image creation using advanced AI models
- **generate_image tool**: Create images from natural language descriptions with GIMP post-processing
- **AI Model Support**: Integration with flux-dev and nano-banana-pro models
- **Style Presets**: photorealistic, artistic, technical, fantasy, and abstract styles
- **Quality Levels**: draft, standard, high, and ultra quality options
- **GIMP Post-Processing Pipeline**: Automatic application of sharpen, color correction, and enhancement operations
- **Image Repository**: Versioned asset management with comprehensive metadata and search capabilities
- **Quality Assessment**: Automatic evaluation and enhancement of generated images
- **Conversational Refinement**: Iterative improvement cycles with user feedback
- **Batch Processing**: Generate multiple images with consistent parameters

### Changed
- Updated server instructions to include AI image generation capabilities
- Enhanced help system with comprehensive AI generation documentation
- Improved portmanteau architecture to support agentic workflows

### Fixed
- N/A

### Removed
- N/A

---

## [2.0.0] - 2025-10-21

### Added
- Initial release
- Core functionality implemented
- Documentation created

### Changed
- N/A

### Fixed
- N/A

### Removed
- N/A

---

## How to Update This File

When making changes, add them under the appropriate section:
- **Added** for new features
- **Changed** for changes in existing functionality
- **Deprecated** for soon-to-be removed features
- **Removed** for now removed features
- **Fixed** for any bug fixes
- **Security** for vulnerability fixes
