# Onboarding - gimp-mcp

First-timer path from zero to an AI-edited image. Written for Windows; the
steps also work on macOS and Linux with adjusted paths.

## What this is for

gimp-mcp lets an AI agent edit images through GIMP 3: 30 MCP tools
(17 portmanteau, 8 Agent Lab, 4 agentic, 1 capabilities card), including a
universal `gimp_pdb_tool` proxy covering ~1000 GIMP procedures.
Two modes: **headless** (works on files, GIMP stays closed) and **live bridge**
(the agent works in the GIMP window you have open and can see the canvas).

## Cost and accounts (money / CC)

| Question | Answer |
|----------|--------|
| Do I need an account? | No |
| Free tier? | GIMP 3 is free software, everything runs locally |
| Credit card required? | No |
| Ongoing cost? | None. Only the optional cloud chat providers in Settings cost money |
| Who bills? | Nobody, unless you add a cloud key: then that provider |

Chat completions also work with local Ollama (`:11434`) or LM Studio (`:1234`).

## Prerequisites outside this repo

- **Standalone GIMP 3.2+** from [gimp.org](https://www.gimp.org/downloads/), NOT
  the Windows Store build (it has no `gimp-console-3.exe`, so headless mode fails).
- Free ports 10772 (frontend), 10773 (backend) and 10824 (bridge).

Python, uv and the rest: [INSTALL.md](readme/INSTALL.md).

## First-timer setup steps

1. Install GIMP 3.2+.
2. Install the dependencies:
   ```powershell
   just bootstrap
   ```
3. Start the backend and the dashboard. This also installs the bridge plug-in:
   ```powershell
   just start
   ```
4. Open GIMP. If it was already open, restart it. The bridge starts with GIMP.

Without `just start` (for example with the MCPB bundle in Claude Desktop), install
the plug-in in one of these ways, then restart GIMP:

- the red button on the dashboard
- ask the agent to call `gimp_bridge_tool(operation="install")`
- `just bridge-install`

All of them use the same routine. It finds the installed GIMP and copies the
plug-in to `%APPDATA%\GIMP\<version>\plug-ins\gimp_mcp_bridge\`.

## Pitfalls

- **The bridge runs Python code** that it receives on `127.0.0.1:10824`, whenever
  the GIMP window is open. It is not reachable from other computers, but any
  program on this one can use it. To start it only when you need it, set the
  environment variable `GIMP_MCP_BRIDGE_AUTOSTART=0` and use
  Filters > Development > MCP > Start MCP Bridge.
- Only one GIMP can have the bridge. A second GIMP window works without it.
- `start.ps1 -RestartGimp` ends GIMP without asking. Save your images first.
- `start.ps1` ends other programs on ports 10772 and 10773. It leaves the bridge alone.
- Never point batch output at your masters folder: always use a separate
  output directory (the skill enforces copy-on-write).

## Sanity check

1. The dashboard (`http://localhost:10772`) says **Working live in GIMP**, with a
   green check for the server, GIMP and the bridge.
2. The bridge answers:
   ```powershell
   just bridge-status
   ```
3. Resize one photo with `gimp_transform_tool(operation="resize", ...)`.

`gimp_bridge_tool(operation="status")` reports in `next_step` what is missing:
`install_gimp`, `install_plugin` or `start_gimp`.

## Declared doubles

None. Without GIMP the dashboard shows real, empty values. Tools that need the
bridge return an error that says so.
