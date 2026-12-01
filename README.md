# GIMP MCP Server

<<<<<<< HEAD
Professional image editing through Model Context Protocol (MCP) using GIMP.

## Overview

GIMP-MCP provides Claude and other AI agents with professional image editing capabilities through GIMP (GNU Image Manipulation Program). This MCP server enables powerful image processing operations via a clean, standardized interface.

## Features

### Core Image Operations
- **File Management**: Load, save, and convert between formats (JPEG, PNG, WebP, TIFF, etc.)
- **Transformations**: Resize, crop, rotate, and flip images with quality preservation
- **Color Adjustments**: Brightness, contrast, hue, saturation, and color balance
- **Filters & Effects**: Blur, sharpen, noise reduction, and artistic filters
- **Batch Processing**: Process multiple images efficiently

### Technical Highlights
- **Cross-platform**: Windows, macOS, and Linux support
- **Performance optimized**: Async operations with process management
- **Robust error handling**: Comprehensive validation and recovery
- **Flexible configuration**: YAML-based settings with sensible defaults
- **Security focused**: File validation and access controls

## Installation

### Prerequisites
- Python 3.10 or higher
- GIMP 2.10+ (GIMP 3.0+ recommended)

### Quick Install
```bash
# Clone the repository
git clone https://github.com/sandraschi/gimp-mcp.git
cd gimp-mcp

# Install dependencies
pip install -r requirements.txt

# Install the package
pip install -e .
```

### Verify Installation
```bash
# Check GIMP detection
gimp-mcp --validate-only
```

## Configuration

GIMP-MCP works out of the box with automatic GIMP detection and sensible defaults.

### Custom Configuration
Create `config.yaml` in your working directory:

```yaml
# GIMP Configuration
gimp_executable: "/custom/path/to/gimp"  # Optional: auto-detected

# Performance Settings
max_concurrent_processes: 3
process_timeout: 30

# File Handling
temp_directory: "/tmp/gimp-mcp"
max_file_size_mb: 100
preserve_metadata: true
```

## Usage

### Start the Server
```bash
gimp-mcp --host localhost --port 8000
```

### Claude Desktop Integration
Add to your Claude Desktop MCP configuration:

```json
{
  "mcpServers": {
    "gimp-mcp": {
      "command": "gimp-mcp",
      "args": []
    }
  }
}
```

## Available Tools

### File Operations
- `load_image` - Load and analyze image files
- `get_image_info` - Extract comprehensive metadata
- `save_image` - Save with format conversion
- `convert_format` - Format conversion with quality options

### Transformations
- `resize_image` - Smart resizing with aspect ratio preservation
- `crop_image` - Precise rectangular cropping
- `rotate_image` - Rotation with background fill options
- `flip_image` - Horizontal and vertical flipping

### Color Adjustments
- `adjust_brightness_contrast` - Basic tonal adjustments
- `adjust_hue_saturation` - HSL color manipulation
- `color_balance` - Professional color grading

### Filters & Effects
- `apply_blur` - Gaussian, motion, and radial blur
- `apply_sharpen` - Unsharp mask sharpening
- `noise_reduction` - Intelligent noise filtering

### Batch Processing
- `batch_resize` - Bulk image resizing
- `batch_convert` - Mass format conversion
- `batch_apply_filter` - Apply filters to multiple images

## Development Status

**Current Phase**: Foundation Complete ✅
- Repository scaffolding
- GIMP detection system
- Configuration management
- CLI wrapper framework
- Core tool structure

**Next Phase**: Tool Implementation
- File operations (in progress)
- Transform operations (basic complete)
- Color adjustments (planned)
- Filters and effects (planned)

## Architecture

The server uses a modular architecture with:
- **FastMCP Integration**: Standard MCP protocol implementation
- **CLI Wrapper**: Robust GIMP command-line interface
- **Tool Categories**: Organized by functionality for maintainability
- **Error Handling**: Comprehensive validation and recovery
- **Cross-platform**: Windows, macOS, and Linux support

## Contributing

See the detailed implementation plan in `docs/IMPLEMENTATION_ROADMAP.md` for development guidelines and current status.

## License

MIT License - see LICENSE file for details.
=======
<p align="center">
  <a href="https://github.com/casey/just"><img src="https://img.shields.io/badge/just-ready_to_go-7c5cfc?style=flat-square&logo=just&logoColor=white" alt="Just"></a>
  <a href="https://github.com/astral-sh/ruff"><img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff"></a>
  <a href="https://python.org"><img src="https://img.shields.io/badge/Python-3.13+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python"></a>
  <a href="https://biomejs.dev"><img src="https://img.shields.io/badge/Linted_with-Biome-60a5fa?style=flat-square&logo=biome&logoColor=white" alt="Biome"></a>
  <a href="https://github.com/PrefectHQ/fastmcp"><img src="https://img.shields.io/badge/FastMCP-3.2-7c5cfc?style=flat-square" alt="FastMCP"></a>
</p>

**Professional image editing through GIMP 3 — controlled by AI agents via the Model Context Protocol.** 17 portmanteau tools consolidate GIMP's ~1000 PDB procedures into clean, discoverable operations.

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
| `gimp_file` | 6 | load, save, convert, info, validate, list_formats |
| `gimp_transform` | 7 | resize, crop, rotate, flip, scale, perspective, autocrop |
| `gimp_color` | 12 | brightness, contrast, levels, curves, HSL, balance, auto, invert, threshold, posterize, desaturate, colorize |
| `gimp_filter` | 8 | blur, sharpen, noise, edge_detect, artistic, enhance, distort, light_shadow |
| `gimp_layer` | 8 | create, duplicate, merge, flatten, opacity, blend, reorder, info |
| `gimp_analysis` | 8 | quality, statistics, histogram, compare, detect_issues, report, color_profile, metadata |
| `gimp_batch` | 6 | resize, convert, process, watermark, rename, optimize |
| `gimp_system` | 8 | status, help, diagnostics, cache, config, performance, tools, version |
| `gimp_pdb` | ∞ | **Universal PDB proxy** — call any of ~1000+ GIMP procedures by name |
| `gimp_workspace` | 10 | list images, undo/redo, undo groups, metadata, resolution |
| `gimp_channel` | 8 | create, delete, list, set color/opacity, duplicate channels |
| `gimp_animation` | 5 | list frames, set delay, optimize/export GIF |
| `gimp_paths` | 8 | create, delete, stroke, import/export SVG, vector paths |
| `gimp_parasites` | 9 | XCF metadata: list, attach, detach parasites on images/drawables |
| `gimp_gmic` | 4 | G'MIC filter integration — 500+ filters via plug-in-gmic |
| `gimp_gegl` | 2 | GEGL non-destructive editing operations |
| `gimp_color_management` | 7 | ICC profiles, assignment, conversion, soft proofing |

## Example: Resize an Image

```
User: "Resize this photo to 1920x1080"

Agent calls: gimp_transform(operation="resize",
  input_path="C:/photos/sunset.jpg",
  output_path="C:/photos/sunset_1920.jpg",
  width=1920, height=1080)

Response: {"success": true, "message": "Resized sunset.jpg from
  4000x2250 to 1920x1080 (lanczos, 95% quality)", ...}
```

Behind the scenes — the tool detects whether GIMP is running (Live Bridge via TCP :10824) or not (Headless CLI via `gimp-console-3.exe`), and routes the operation accordingly.

## License

MIT — see [LICENSE](LICENSE) for details.

---

*Built with [FastMCP 3.2](https://github.com/jlowin/fastmcp) by [sandraschi](https://github.com/sandraschi)*
>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
