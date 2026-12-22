# GIMP MCP Server

<p align="center">
  <a href="https://github.com/casey/just"><img src="https://img.shields.io/badge/just-ready_to_go-7c5cfc?style=flat-square&logo=just&logoColor=white" alt="Just"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"></a>
  <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"></a>
  <a href="https://biomejs.dev"><img src="https://img.shields.io/badge/Linted_with-Biome-60a5fa?style=flat-square&logo=biome&logoColor=white" alt="Biome"></a>
  <a href="https://github.com/PrefectHQ/fastmcp"><img src="https://img.shields.io/badge/FastMCP-3.4.4%2B-7c5cfc?style=flat-square" alt="FastMCP"></a>
</p>

**Professional image editing through GIMP 3 - controlled by AI agents via the Model Context Protocol.** 30 MCP tools (17 portmanteau, 8 Agent Lab, 4 agentic, 1 capabilities card) consolidate GIMP's ~1000 PDB procedures into clean, discoverable operations.

## Quick Start

```powershell
git clone https://github.com/sandraschi/gimp-mcp
cd gimp-mcp
just
```

This opens an interactive dashboard showing all available commands. Run `just bootstrap` to install dependencies, then `just serve` or `just dev` to start.

### Manual Setup

If you don't have `just` installed:
1. Install GIMP 3.2+ (standalone, not Windows Store) from gimp.org
2. Run `uv sync` to install Python dependencies
3. Launch GIMP with the bridge plugin: `.\start.ps1 -RestartGimp`
4. Open http://localhost:10772

## Table of Contents

| Document | What's inside |
|----------|---------------|
| [📦 Installation](docs/readme/INSTALL.md) | Prerequisites, MCPB install, GIMP 3, uv sync, Agent Lab pipelines |
| [Onboarding](docs/ONBOARDING.md) | First-timer setup: GIMP, bridge plug-in, pitfalls, sanity check |
| [Competitive Analysis](docs/COMPETITIVE_ANALYSIS.md) | GIMP MCP landscape and fleet differentiation |
| [Roadmap](docs/ROADMAP.md) | Agent Lab phases (bridge, vision, fleet handoff) |
| [Fleet Pipeline](docs/FLEET_PIPELINE.md) | blender -> gimp -> unity texture handoff |
| [Monitoring](docs/MONITORING.md) | Prometheus metrics and Loki JSON logs |
| [Sim Art Pipeline](docs/SIM_ART_PIPELINE.md) | Gazebo icons, atlases, VRChat handoff |
| [🏗️ Architecture](docs/readme/ARCHITECTURE.md) | 4-layer design, portmanteau pattern, tool registration flow, Live vs Headless, ports |
| [🖼️ GIMP Integration](docs/readme/GIMP_INTEGRATION.md) | Live Bridge mechanics, PDB proxy, GIMP 3 Python-Fu, known limitations, troubleshooting |
| [🧩 GIMP Plugins](docs/readme/GIMP_PLUGINS.md) | Bridge plugin architecture, installation, lifecycle, protocol, extending, directory locations |
| [⚙️ CLI & API](docs/readme/CLI_API.md) | CLI batch mode, PDB proxy ref, REST API, webapp pages, all 21 justfile recipes |

## Tools

| Tool | Ops | Description |
|------|-----|-------------|
| `gimp_file_tool` | 6 | load, save, convert, info, validate, list_formats |
| `gimp_transform_tool` | 7 | resize, crop, rotate, flip, scale, perspective, autocrop |
| `gimp_color_tool` | 12 | brightness, contrast, levels, curves, HSL, balance, auto, invert, threshold, posterize, desaturate, colorize |
| `gimp_filter_tool` | 8 | blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow |
| `gimp_layer_tool` | 12 | create, duplicate, delete, merge, flatten, reorder, properties, rename, visibility, add_text, remove_background, info |
| `gimp_analysis_tool` | 8 | quality, statistics, histogram, compare, detect_issues, report, color_profile, metadata |
| `gimp_batch_tool` | 6 | resize, convert, process, watermark, rename, optimize |
| `gimp_system_tool` | 8 | status, help, diagnostics, cache, config, performance, tools, version |
| `gimp_pdb_tool` | ∞ | **Universal PDB proxy** - call any of ~1000+ GIMP procedures by name |
| `gimp_workspace_tool` | 10 | list images, undo groups, metadata, resolution (undo, redo: `not_implemented`) |
| `gimp_channel_tool` | 8 | create, delete, list, set color/opacity, duplicate channels |
| `gimp_animation_tool` | 5 | list frames, set delay, optimize/export GIF |
| `gimp_paths_tool` | 8 | delete, stroke, rename, import/export SVG, vector paths (create: `not_implemented`) |
| `gimp_parasites_tool` | 9 | XCF metadata: list, attach, detach parasites on images/drawables |
| `gimp_gmic_tool` | 4 | G'MIC filter names; applying them returns `not_implemented` (GIMP 3 has no plug-in-gmic) |
| `gimp_gegl_tool` | 2 | GEGL non-destructive editing operations |
| `gimp_color_management_tool` | 7 | ICC profiles, assignment, conversion, simulation profile (soft proofing: `not_implemented`) |
| `gimp_snapshot_tool` | 1+ | **`get_state_snapshot`** - live base64 PNG of current canvas (region crop, max_size). Enables AI vision loop: edit → snapshot → assess → refine. Requires optional GIMP bridge plugin. |

### Optional: GIMP Bridge Plugin

For live interaction with a running GIMP (real-time snapshots, interactive editing),
install the bridge plugin:

1. Run `just bridge-install`, use the red button on the dashboard, or call `gimp_bridge_tool(operation="install")`.
   `start.ps1` does it too. The plug-in goes to:
   - Windows: `%APPDATA%\GIMP\3.2\plug-ins\gimp_mcp_bridge\`
   - macOS: `~/Library/Application Support/GIMP/3.2/plug-ins/gimp_mcp_bridge/`
   - Linux: `~/.config/GIMP/3.2/plug-ins/gimp_mcp_bridge/`
2. Restart GIMP. The bridge starts with it and the server finds it on port 10824

To start it by hand instead, set `GIMP_MCP_BRIDGE_AUTOSTART=0` and use **Filters > Development > MCP > Start MCP Bridge**.
First time? See [Onboarding](docs/ONBOARDING.md).

Without the plugin, all tools fall back to headless CLI mode (`gimp-console-3.exe`).

## Example: Resize an Image

```
User: "Resize this photo to 1920x1080"

Agent calls: gimp_transform_tool(operation="resize",
  input_path="C:/photos/sunset.jpg",
  output_path="C:/photos/sunset_1920.jpg",
  width=1920, height=1080)

Response: {"success": true, "message": "Resized sunset.jpg from
  4000x2250 to 1920x1080 (lanczos, 95% quality)", ...}
```

Behind the scenes — the tool detects whether GIMP is running (Live Bridge via TCP :10824) or not (Headless CLI via `gimp-console-3.exe`), and routes the operation accordingly.

## Webapp

The webapp (http://localhost:10772) is a full SOTA React/Tailwind/Zustand dashboard with:

| Page | Features |
|------|----------|
| **LLM Chat** | localStorage-persistent conversation history (100 msg cap), 5 personalities (GIMP Expert, Research Assistant, Expert Reviewer, Quick Summarizer, Custom), skills-as-preprompt (fetched from `/api/skills` on mount), 8 clickable example prompts, Export (.txt download), Clear, voice input (STT via Web Speech API), TTS read-aloud per message, editable model name, provider status indicator (green/red dot), `data-testid` attributes on all controls |
| **Dashboard** | System health, bridge status, version, KPIs |
| **Apps Hub** | Dynamic fleet discovery |
| **Tools Explorer** | Portmanteau drill-down with docstrings/schemas |
| **Skills** | Markdown-rendered skill browser |
| **Agent Tools** | Bridge, Vision, Validation, Capture Gallery tabs |
| **Settings** | AI provider API keys, local LLM provider/model |
| **API Docs** | Swagger UI + ReDoc via iframe |

## Claude Desktop

Claude-only one-liner (Windows, installs the released `.mcpb` bundle):

```powershell
irm https://github.com/sandraschi/gimp-mcp/releases/latest/download/install.ps1 | iex
```

Every other client (manual config, local clone):

```json
{
  "mcpServers": {
    "gimp-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/sandraschi/gimp-mcp", "gimp-mcp"]
    }
  }
}
```

Developer fallback (local checkout, stdio):

```json
{
  "mcpServers": {
    "gimp-mcp": {
      "command": "uv",
      "args": ["run", "python", "-m", "gimp_mcp.main"],
      "cwd": "D:\\Dev\\repos\\gimp-mcp"
    }
  }
}
```

Stdio transport is the default (`uv run python -m gimp_mcp.main`); the HTTP
backend (`http://127.0.0.1:10773`) serves the webapp and Tauri wrapper.

## License

MIT — see [LICENSE](LICENSE) for details.

---

*Built with [FastMCP 3.2](https://github.com/jlowin/fastmcp) by [sandraschi](https://github.com/sandraschi)*
