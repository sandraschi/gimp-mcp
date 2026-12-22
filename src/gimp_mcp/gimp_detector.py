"""
GIMP Installation Detection and Validation.

This module handles cross-platform detection of GIMP installations,
version validation, and executable path resolution.
"""

import logging
import os
import platform
import re
import subprocess
import winreg
from pathlib import Path

logger = logging.getLogger(__name__)

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class GimpDetector:
    """
    Cross-platform GIMP installation detector and validator.
    """

    def __init__(self):
        self.system = platform.system().lower()
        self.logger = logging.getLogger(__name__)

    def detect_gimp_installation(self) -> str | None:
        """
        Detect GIMP installation across different platforms.

        Returns:
            Optional[str]: Path to GIMP executable if found, None otherwise
        """
        self.logger.info(f"Detecting GIMP installation on {self.system}")

        if self.system == "windows":
            return self._prefer_console(self._detect_windows())
        elif self.system == "darwin":  # macOS
            return self._detect_macos()
        elif self.system == "linux":
            return self._detect_linux()
        else:
            self.logger.warning(f"Unsupported platform: {self.system}")
            return None

    @staticmethod
    def _prefer_console(path: str | None) -> str | None:
        """gimp-console-3.exe next to gimp-3.exe. With gimp-3.exe every Python plug-in opens a terminal window."""
        if path and Path(path).name.lower() in ("gimp-3.exe", "gimp-3.0.exe"):
            console = Path(path).with_name("gimp-console-3.exe")
            if console.is_file():
                return str(console)
        return path

    def _detect_windows(self) -> str | None:
        """
        Detect GIMP on Windows using process list, registry, and common paths.

        Returns:
            Optional[str]: Path to GIMP executable
        """
        # Try running process first (fastest, handles Windows Store GIMP)
        proc_path = self._detect_from_running_process()
        if proc_path:
            return proc_path

        # Try registry next
        registry_path = self._check_windows_registry()
        if registry_path and self._validate_executable(registry_path):
            return registry_path

        # Try common installation paths
        common_paths = [
            r"C:\Program Files\GIMP 3\bin\gimp-console-3.exe",
            r"C:\Program Files\GIMP 3\bin\gimp-3.exe",
            r"C:\Program Files\GIMP 3\bin\gimp-3.0.exe",
            r"C:\Program Files\GIMP 2\bin\gimp-2.10.exe",
            r"C:\Program Files (x86)\GIMP 3\bin\gimp-3.exe",
            r"C:\Program Files (x86)\GIMP 2\bin\gimp-2.10.exe",
            r"C:\Users\{}\AppData\Local\Programs\GIMP 3\bin\gimp-3.exe".format(os.environ.get("USERNAME", "")),
            r"C:\Users\{}\AppData\Local\Programs\GIMP 3\bin\gimp-console-3.exe".format(os.environ.get("USERNAME", "")),
        ]

        for path in common_paths:
            if self._validate_executable(path):
                return path

        # Try Windows Store package paths
        store_base = Path(os.environ.get("LOCALAPPDATA", "")) / "Packages"
        if store_base.is_dir():
            for pkg_dir in store_base.iterdir():
                if "GIMP" in pkg_dir.name:
                    exe_candidate = pkg_dir / "VFS" / "ProgramFilesX64" / "GIMP" / "bin" / "gimp-3.exe"
                    if exe_candidate.exists():
                        return str(exe_candidate)

        # Try PATH environment
        path_executable = self._check_path_environment(["gimp-console-3.exe", "gimp-3.exe", "gimp-3.0.exe", "gimp-2.10.exe", "gimp.exe"])
        if path_executable:
            return path_executable

        return None

    def _detect_from_running_process(self) -> str | None:
        """Detect GIMP from running process list using WMI."""
        try:
            import subprocess

            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process -Filter \"name='gimp-3.exe'\" | Select-Object -ExpandProperty ExecutablePath"],
                capture_output=True,
                text=True,
                timeout=10,
                creationflags=NO_WINDOW,
            )
            path = result.stdout.strip()
            if path and path.lower().endswith("gimp-3.exe") and os.path.exists(path):
                return path
        except Exception:
            pass
        return None

    def _check_windows_registry(self) -> str | None:
        """
        Check Windows registry for GIMP installation.

        Returns:
            Optional[str]: Path from registry if found
        """
        try:
            # Check HKEY_LOCAL_MACHINE
            registry_keys = [
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GIMP-3_is1",
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\GIMP-2_is1",
                r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\GIMP-3_is1",
                r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\GIMP-2_is1",
            ]

            for key_path in registry_keys:
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path) as key:
                        install_location, _ = winreg.QueryValueEx(key, "InstallLocation")

                        # Look for executable in bin directory
                        bin_dir = Path(install_location) / "bin"
                        for exe_name in ["gimp-3.0.exe", "gimp-2.10.exe", "gimp.exe"]:
                            exe_path = bin_dir / exe_name
                            if exe_path.exists():
                                return str(exe_path)

                except (FileNotFoundError, OSError):
                    continue

        except ImportError:
            # winreg not available (non-Windows)
            pass
        except Exception as e:
            self.logger.debug(f"Registry check failed: {e}")

        return None

    def _detect_macos(self) -> str | None:
        """
        Detect GIMP on macOS.

        Returns:
            Optional[str]: Path to GIMP executable
        """
        common_paths = [
            "/Applications/GIMP 3.0.app/Contents/MacOS/gimp",
            "/Applications/GIMP-2.10.app/Contents/MacOS/gimp",
            "/Applications/GIMP.app/Contents/MacOS/gimp",
            "/usr/local/bin/gimp",
            "/opt/homebrew/bin/gimp",
        ]

        for path in common_paths:
            if self._validate_executable(path):
                return path

        # Try PATH environment
        path_executable = self._check_path_environment(["gimp"])
        if path_executable:
            return path_executable

        return None

    def _detect_linux(self) -> str | None:
        """
        Detect GIMP on Linux.

        Returns:
            Optional[str]: Path to GIMP executable
        """
        # Try PATH first (most common)
        path_executable = self._check_path_environment(["gimp", "gimp-3.0", "gimp-2.10"])
        if path_executable:
            return path_executable

        # Try common installation paths
        common_paths = [
            "/usr/bin/gimp",
            "/usr/local/bin/gimp",
            "/snap/bin/gimp",
            "/flatpak/app/org.gimp.GIMP/current/active/export/bin/gimp",
            "~/.local/bin/gimp",
        ]

        for path in common_paths:
            expanded_path = os.path.expanduser(path)
            if self._validate_executable(expanded_path):
                return expanded_path

        return None

    def _check_path_environment(self, executable_names: list[str]) -> str | None:
        """
        Check if GIMP is available in PATH environment.

        Args:
            executable_names: List of possible executable names

        Returns:
            Optional[str]: Full path to executable if found in PATH
        """
        for exe_name in executable_names:
            try:
                # Use 'where' on Windows, 'which' on Unix-like systems
                cmd = "where" if self.system == "windows" else "which"
                result = subprocess.run([cmd, exe_name], shell=False, capture_output=True, text=True, timeout=10, creationflags=NO_WINDOW)

                if result.returncode == 0 and result.stdout.strip():
                    path = result.stdout.strip().split("\n")[0]  # Take first result
                    if self._validate_executable(path):
                        return path

            except (subprocess.TimeoutExpired, subprocess.SubprocessError, FileNotFoundError):
                continue

        return None

    def _validate_executable(self, path: str) -> bool:
        """
        Validate that the given path is a valid GIMP executable.

        Args:
            path: Path to validate

        Returns:
            bool: True if valid executable
        """
        if not path:
            return False

        try:
            path_obj = Path(path)

            # Check if file exists and is executable
            if not path_obj.exists() or not os.access(path, os.X_OK):
                return False

            # Quick validation by checking if it's likely a GIMP executable
            path_str = str(path_obj).lower()
            if "gimp" not in path_str:
                return False

            return True

        except Exception as e:
            self.logger.debug(f"Validation failed for {path}: {e}")
            return False

    def validate_gimp_version(self, executable_path: str) -> str:
        """
        Validate GIMP version and check compatibility.

        Args:
            executable_path: Path to GIMP executable

        Returns:
            str: Version string

        Raises:
            RuntimeError: If version check fails or version is incompatible
        """
        try:
            # Run GIMP with version flag
            result = subprocess.run([executable_path, "--version"], shell=False, capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)

            if result.returncode != 0:
                raise RuntimeError(f"GIMP version check failed: {result.stderr}")

            # Parse version from output (e.g., "GNU Image Manipulation Program version 3.0.0")
            version_match = re.search(r"version (\d+\.\d+\.\d+)", result.stdout)
            if not version_match:
                raise RuntimeError(f"Could not parse GIMP version from: {result.stdout}")

            version = version_match.group(1)
            major, minor, _patch = map(int, version.split("."))

            # Check minimum version requirements
            if major < 2 or (major == 2 and minor < 10):
                raise RuntimeError(f"GIMP version {version} is too old. Please install GIMP 2.10+ or preferably GIMP 3.0+")

            self.logger.info(f"Validated GIMP version: {version}")
            return version

        except subprocess.TimeoutExpired:
            raise RuntimeError("GIMP version check timed out") from None
        except Exception as e:
            raise RuntimeError(f"GIMP version validation failed: {e}") from e

    def get_default_paths(self) -> list[str]:
        """
        Get platform-specific default installation paths.

        Returns:
            List[str]: List of default paths to check
        """
        if self.system == "windows":
            return [
                r"C:\Program Files\GIMP 3\bin\gimp-console-3.exe",
                r"C:\Program Files\GIMP 3\bin\gimp-3.exe",
                r"C:\Program Files\GIMP 2\bin\gimp-console-2.10.exe",
                r"C:\Program Files\GIMP 2\bin\gimp-2.10.exe",
            ]
        elif self.system == "darwin":
            return [
                "/Applications/GIMP 3.0.app/Contents/MacOS/gimp",
                "/Applications/GIMP-2.10.app/Contents/MacOS/gimp",
                "/Applications/GIMP.app/Contents/MacOS/gimp",
            ]
        elif self.system == "linux":
            return [
                "/usr/bin/gimp",
                "/usr/local/bin/gimp",
                "/snap/bin/gimp",
            ]
        else:
            return []
