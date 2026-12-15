# gimp-mcp — Agent Context

FastMCP 3.2+ server for professional image editing using GIMP.

## Quick Start
```powershell
uv run python -m gimp_mcp.main          # stdio mode (Claude Desktop)
uv run python -m gimp_mcp.main          # SSE mode (MCP_PORT=10773)
uv run ruff check src/                   # Lint
```

## Ports
- Frontend: 10772
- Backend: 10773
- GIMP Bridge: 10824
- Logging: 11062

## Architecture
- 17 portmanteau tools (gimp_file, gimp_transform, gimp_color, gimp_filter, gimp_layer, gimp_analysis, gimp_batch, gimp_system, gimp_workspace, gimp_channel, gimp_animation, gimp_paths, gimp_parasites, gimp_color_management, gimp_gegl, gimp_gmic, gimp_pdb)
- Dual transport: stdio (default) and SSE/HTTP
- Live bridge (port 10824) + headless CLI modes
- FastMCP 3.2+ sampling, prompts, resources, skills, Prefab UI

## Code Rules
- Ruff Python linting (line length 120)
- No bare `except: pass` — log exceptions
- Use `from gimp_mcp.logging_config import get_logger` for logging
- Tauri native wrapper at `native/`

## Key Files
| File | Purpose |
|------|---------|
| `main.py` | Portmanteau tool registration |
| `http_app.py` | FastAPI web backend |
| `bridge_wrapper.py` | Live GIMP TCP bridge |
| `cli_wrapper.py` | Headless GIMP CLI |
| `gimp_detector.py` | Cross-platform GIMP detection |


## Fleet rules: line endings and branches

- Line endings are LF only (UTF-8, no BOM); only `.bat` and `.cmd` keep CRLF. The repo's
  `.gitattributes` (`* text=auto eol=lf`) and `.editorconfig` enforce this; do not remove or
  loosen them. If a tool wrote CRLF, convert your own files back to LF before committing, and
  never commit a whole-file line-ending diff.
- One trunk: work on the default branch. Do not leave `agent/*`, feature or WIP branches behind.
  If a risky change needs isolation, use a short-lived branch or worktree, rebase it onto the
  trunk, merge it and delete it before you finish.
- Before pushing, `git fetch` and rebase onto the remote trunk. Never force-push the trunk.
- Full rules: `mcp-central-docs/templates/agent_kit/AGENTS.md` and
  `mcp-central-docs/standards/GIT_AND_GITHUB.md`.
