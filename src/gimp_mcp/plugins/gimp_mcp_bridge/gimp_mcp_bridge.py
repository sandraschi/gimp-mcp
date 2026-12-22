#!/usr/bin/env python3
"""
GIMP MCP Bridge Plugin (v3.2.0)
Lets gimp-mcp run Python code in the GIMP the user has open, over a local TCP port.
"""

import contextlib
import io
import json
import logging
import os
import socket
import sys
import traceback

import gi

# Require GIMP 3.0
gi.require_version("Gimp", "3.0")
from gi.repository import Gimp, GLib, GObject

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("GimpMcpBridge")

PORT = int(os.environ.get("GIMP_MCP_BRIDGE_PORT", "10824"))
HOST = "127.0.0.1"


def execute(code):
    """Run code and return what it printed. GIMP calls must stay on this thread."""
    output = io.StringIO()
    exec_globals = {"Gimp": Gimp, "GObject": GObject, "GLib": GLib, "pdb": Gimp.get_pdb(), "logger": logger}
    try:
        with contextlib.redirect_stdout(output):
            exec(code, exec_globals)
    except Exception:
        logger.error("Execution error", exc_info=True)
        return {"result": None, "stdout": output.getvalue(), "error": traceback.format_exc()}
    return {"result": "success", "stdout": output.getvalue(), "error": None}


def read_request(conn):
    """Read one JSON request. Returns None when the client only checked the port."""
    data = b""
    while True:
        chunk = conn.recv(65536)
        if not chunk:
            return json.loads(data) if data else None
        data += chunk
        try:
            return json.loads(data)
        except ValueError:
            continue  # Incomplete: keep reading


def open_listener(port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            # On Windows SO_REUSEADDR would let a second bridge share the port.
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((HOST, port))
        listener.listen(5)
    except OSError:
        listener.close()
        raise
    listener.settimeout(0.5)
    return listener


def serve(listener):
    """Answer requests until GIMP ends this plug-in process."""
    context = GLib.MainContext.default()
    while True:
        Gimp.getpid()  # Ends this process if GIMP is gone, so that the port is freed
        while context.pending():
            context.iteration(False)
        try:
            conn, _addr = listener.accept()
        except TimeoutError:
            continue
        with conn:
            conn.settimeout(10)
            try:
                request = read_request(conn)
                if request is None:
                    continue
                conn.settimeout(None)
                response = execute(request["code"])
            except Exception as exc:
                logger.error(f"Bad request: {exc}")
                response = {"result": None, "stdout": "", "error": f"Bad request: {exc}"}
            try:
                conn.sendall(json.dumps(response).encode("utf-8"))
            except OSError as exc:
                logger.error(f"Could not send the response: {exc}")


class GimpMcpBridge(Gimp.PlugIn):
    """
    GIMP 3.0 Plugin that provides an MCP bridge server.
    """

    def do_query_procedures(self):
        """Register the bridge procedure."""
        return ["gimp-mcp-bridge-start"]

    def do_create_procedure(self, name):
        """Create the bridge start procedure."""
        procedure = Gimp.ImageProcedure.new(self, name, Gimp.PDBProcType.PLUGIN, self.run, None)
        procedure.set_image_types("*")
        procedure.set_sensitivity_mask(Gimp.ProcedureSensitivityMask.ALWAYS)
        procedure.set_menu_label("Start MCP Bridge")
        procedure.set_documentation(
            "Starts the MCP JSON-RPC server",
            f"Listens for MCP commands on port {PORT} until GIMP is closed",
            name,
        )
        procedure.set_attribution("Sandra Schipal", "Sandra Schipal", "2026")
        procedure.add_menu_path("<Image>/Filters/Development/MCP")

        return procedure

    def run(self, procedure, run_mode, image, drawables, config, data):
        """Start the bridge. GIMP ends a plug-in process when run() returns, so this keeps serving."""
        try:
            listener = open_listener(PORT)
        except OSError as exc:
            error = GLib.Error(f"Port {PORT} is not available, the MCP Bridge may already be running: {exc}")
            return procedure.new_return_values(Gimp.PDBStatusType.EXECUTION_ERROR, error)
        Gimp.message(f"GIMP MCP Bridge Active on port {PORT}")
        with listener:
            serve(listener)
        return procedure.new_return_values(Gimp.PDBStatusType.SUCCESS, GLib.Error())


# Entry point
if __name__ == "__main__":
    Gimp.main(GimpMcpBridge.__gtype__, sys.argv)
