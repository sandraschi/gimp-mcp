# GIMP Integration Guide

## Requirements

**GIMP 3.2+ standalone** is required. The Windows Store version of GIMP does not include `gimp-console-3.exe`, which means CLI batch mode will not work. Always download from [gimp.org](https://www.gimp.org/downloads/).

- GIMP 3.2 is the minimum — the bridge plugin uses `gi.repository.Gimp` (GIMP 3 API)
- GIMP 2.x is **not supported** (uses `gimpfu` instead of `gi.repository`)

## How the GIMP Live Bridge Works

The Live Bridge is a TCP server that runs **inside** GIMP's process:

1. GIMP starts and runs the bridge plug-in (`gimp_mcp_bridge.py`)
2. The plugin creates a `GimpMcpBridge` (subclass of `Gimp.PlugIn`) which opens a TCP socket on `127.0.0.1:10824`
3. The MCP server's `GimpBridgeWrapper` (`bridge_wrapper.py:20`) connects to this socket
4. Python code snippets are sent as JSON `{"code": "..."}` over TCP
5. The bridge executes them in the plug-in process, one at a time, and returns the result
6. The plug-in keeps serving until GIMP is closed

This means the GIMP UI remains responsive and the same GIMP session can handle many sequential operations without restarting.

### Bridge Protocol

```
Request:  {"code": "from gi.repository import Gimp; print(Gimp.get_version())"}
Response: {"result": "success", "stdout": "3.2.6\n", "error": null}
```

`stdout` is what the code printed; `error` holds the traceback when it failed.
The client does not have to close its side of the connection first.

The bridge provides these globals to all executed code:
- `Gimp` — `gi.repository.Gimp`
- `GObject` — `gi.repository.GObject`
- `GLib` — `gi.repository.GLib`
- `pdb` — `Gimp.get_pdb()` (the Procedural Database interface)

## GIMP PDB Proxy

The `gimp_pdb_tool` tool at `tools/pdb_proxy.py` is a universal escape hatch to call **any** of GIMP's ~1000+ PDB procedures by name.

```python
# Selection feather
gimp_pdb_tool("gimp-selection-feather", [image_id, 5.0])

# Invert the top layer of a file
gimp_pdb_tool("gimp-drawable-invert", ["$layer", False], input_path="in.png", output_path="out.png")

# Set font on a text layer
gimp_pdb_tool("gimp-text-layer-set-font", [layer_id, "Arial"])
```

The proxy uses GIMP 3's GI API. IDs from an earlier call are only valid in the GIMP that returned them, so `image_id` and `layer_id` need the Live Bridge; a headless call works on a file (`input_path`). `plug-in-gauss` and most other old filter plug-ins do not exist in GIMP 3: use `gimp_gegl_tool` for filters. See [TOOLS.md](../TOOLS.md) for argument types and limits.

## Additional Tool Domains

Beyond the universal proxy, the following dedicated portmanteau tools wrap specific GIMP domains:

| Tool | Purpose | Uses PDB |
|------|---------|----------|
| `gimp_workspace_tool` | List open images, undo groups, metadata, resolution. Undo and redo: `not_implemented` | `Gimp.get_images`, `gimp-image-undo-group-start`, `gimp-image-set-resolution` |
| `gimp_channel_tool` | Create/delete/set color/opacity on channels | `gimp-channel-new`, `gimp-channel-set-color`, etc. |
| `gimp_animation_tool` | Frame-based GIF animation (layers as frames) | `gimp-item-set-name` (delays), `file-gif-export` |
| `gimp_paths_tool` | SVG vector paths: stroke, import, export, rename. Create: `not_implemented` | `gimp-image-import-paths-from-file`, `gimp-drawable-edit-stroke-item` |
| `gimp_parasites_tool` | XCF metadata (parasites) on images/drawables | `gimp-image-get-parasite`, `gimp-image-attach-parasite` |
| `gimp_gmic_tool` | Lists G'MIC filter names. Apply: `not_implemented`, GIMP 3 has no `plug-in-gmic` | none |
| `gimp_gegl_tool` | GEGL non-destructive editing operations | `Gimp.DrawableFilter` |
| `gimp_color_management_tool` | ICC profiles, assignment, conversion, simulation profile. Soft proofing: `not_implemented` | `gimp-image-get-color-profile`, `gimp-image-convert-color-profile` |

## GIMP Python-Fu Differences (GIMP 3)

| Aspect | GIMP 2.x (gimpfu) | GIMP 3 (gi.repository) |
|--------|-------------------|----------------------|
| Import | `from gimpfu import *` | `from gi.repository import Gimp, GLib, GObject` |
| PDB access | `pdb.gimp_version()` | `pdb = Gimp.get_pdb(); proc = pdb.lookup_procedure("gimp-version")` |
| Image IDs | `image.ID` integer | `Gimp.Image` objects |
| Menu registration | `register()` function | `Gimp.PlugIn` subclass |
| Python version | Python 2.7 | Python 3.12+ |

The tools use the GIMP 3 API. You don't need to worry about these differences when using the portmanteau tools.

## Known Limitations

- **Windows Store GIMP** — CLI batch mode is unavailable. Only Live Bridge works.
- **The bridge starts with the GIMP window** - GIMP must have been started after the plug-in was installed. See [GIMP Plugins](GIMP_PLUGINS.md) for turning the automatic start off.
- **Single GIMP instance** — The bridge binds to a single TCP port (10824). Only one GIMP instance with bridge can run at a time.
- **Headless mode** — CLI batch (`gimp-console-3.exe`) spawns a new process for each operation. It's slower than Live Bridge but more reliable for automated pipelines.

## Troubleshooting Bridge Connection

| Symptom | Cause | Fix |
|---------|-------|-----|
| `Bridge inactive` | GIMP not running or bridge not started | `just start-gimp` to auto-launch |
| `Connection refused` | Bridge plugin not installed | `just bridge-install` |
| `Bridge inactive on port 10824` | GIMP was started before the plug-in was installed, or another GIMP has the port | Restart GIMP, or run `Filters > Development > MCP > Start MCP Bridge` |
| `Procedure ... not found` or an argument error | Invalid PDB procedure or args | Check the procedure name and the argument types in GIMP's Procedure Browser |
| `No GIMP execution method available` | GIMP not detected | Install standalone GIMP 3.2+ from gimp.org |
| Port still occupied | Previous GIMP instance not fully killed | `just kill` or Task Manager |

## Verification

```bash
# Check live bridge
just bridge-status

# Call GIMP version via PDB
just pdb "gimp-version"

# Run full PDB test
just test-pdb
```
