# GIMP Plugins

## GIMP MCP Bridge Plugin

The bridge plugin (`src/gimp_mcp/plugins/gimp_mcp_bridge/gimp_mcp_bridge.py`) is a GIMP 3 plug-in that opens a TCP server inside GIMP's process, enabling real-time AI control.

### Installation

One routine (`src/gimp_mcp/bridge_install.py`) installs or updates the plug-in. All of these use it:

- `.\start.ps1`
- `just bridge-install`
- the red button on the dashboard
- `gimp_bridge_tool(operation="install")`

It finds the installed GIMP and copies the plug-in to `%APPDATA%\GIMP\<version>\plug-ins\gimp_mcp_bridge\`. If it
cannot tell the version, it uses every GIMP 3 profile that exists. `GIMP3_DIRECTORY` is respected. Restart GIMP afterwards.

**Verification**: After starting GIMP, check the bridge is listening:
```bash
just bridge-status
# Expected: "Bridge active on port 10824"
```

### Start

The bridge starts together with the GIMP window and stays up until GIMP is closed. It does not start in a GIMP without
a window (the headless calls of this server), or when port 10824 is taken, for example by another GIMP.

| Environment variable of GIMP | Effect |
|------------------------------|--------|
| `GIMP_MCP_BRIDGE_AUTOSTART=0` | Start the bridge only from `Filters > Development > MCP > Start MCP Bridge` |
| `GIMP_MCP_BRIDGE_PORT` | Use another port than 10824 |

### Plugin Architecture

```python
class GimpMcpBridge(Gimp.PlugIn):
```

| Aspect | Detail |
|--------|--------|
| **Base class** | `Gimp.PlugIn` (GIMP 3 API) |
| **Menu registration** | `<Image>/Filters/Development/MCP/Start MCP Bridge` |
| **TCP server** | `127.0.0.1:10824` |
| **Threading** | None: requests run one after the other in the plug-in process |
| **Protocol** | One JSON object per TCP connection. Anything else, such as an HTTP request, is refused |

### Plugin Lifecycle

1. GIMP starts and queries `gimp_mcp_bridge.py` when the file is new or changed
2. The plug-in registers `gimp-mcp-bridge-autostart` (a persistent procedure, which GIMP runs at every start) and
   `gimp-mcp-bridge-start` (the menu entry)
3. `autostart()` tells GIMP that it is ready, checks that GIMP has a window, and opens the port
4. `serve()` answers requests until GIMP ends the plug-in process

### Bridge Protocol

```json
Request:  {"code": "from gi.repository import Gimp; print(Gimp.get_version())"}
Response: {"result": "success", "stdout": "...", "error": null}
```

The `code` field contains arbitrary Python that runs inside GIMP's Python environment. The bridge provides these globals:

| Global | Source | Purpose |
|--------|--------|---------|
| `Gimp` | `gi.repository.Gimp` | GIMP API |
| `GObject` | `gi.repository.GObject` | GObject base |
| `GLib` | `gi.repository.GLib` | GLib utilities |
| `pdb` | `Gimp.get_pdb()` | PDB access |

### Extending the Bridge

To add new bridge capabilities:

1. Edit `src/gimp_mcp/plugins/gimp_mcp_bridge/gimp_mcp_bridge.py`
2. Add new globals to the `exec_globals` dict in `execute()`
3. Re-install: `just bridge-install`
4. Restart GIMP

### GIMP 3 Plugin Directory Locations

| OS | Path |
|----|------|
| Windows | `%APPDATA%\GIMP\3.2\plug-ins\` |
| Linux | `~/.config/GIMP/3.2/plug-ins/` |
| macOS | `~/Library/Application Support/GIMP/3.2/plug-ins/` |

### Cleaning Up

```bash
# Remove the bridge plugin
just clean-gimp
```

This deletes `%APPDATA%\GIMP\3.0\plug-ins\gimp_mcp_bridge` and `%APPDATA%\GIMP\3.2\plug-ins\gimp_mcp_bridge`.
