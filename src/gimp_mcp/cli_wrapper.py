"""
GIMP CLI Wrapper for executing GIMP operations via command line.

This module provides a robust interface for executing GIMP batch operations
through command line interface with proper error handling and cross-platform support.
"""

import asyncio
import logging
import os
import platform
<<<<<<< HEAD
import shlex
import subprocess
import tempfile
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union
=======
from pathlib import Path
>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)

from .config import GimpConfig

logger = logging.getLogger(__name__)

<<<<<<< HEAD
class GimpCliError(Exception):
    """Base exception for GIMP CLI operations."""
    pass

class GimpTimeoutError(GimpCliError):
    """GIMP operation timed out."""
    pass

class GimpExecutionError(GimpCliError):
    """GIMP execution failed."""
    pass

class GimpCliWrapper:
    """
    Cross-platform GIMP command-line interface wrapper.
    
    Provides a high-level interface for executing GIMP batch operations
    with proper error handling, timeout management, and result parsing.
    """
    
    def __init__(self, config: GimpConfig):
        """
        Initialize GIMP CLI wrapper.
        
=======

class GimpCliError(Exception):
    """Base exception for GIMP CLI operations."""

    pass


class GimpTimeoutError(GimpCliError):
    """GIMP operation timed out."""

    pass


class GimpExecutionError(GimpCliError):
    """GIMP execution failed."""

    pass


class GimpCliWrapper:
    """
    Cross-platform GIMP command-line interface wrapper.

    Provides a high-level interface for executing GIMP batch operations
    with proper error handling, timeout management, and result parsing.
    """

    def __init__(self, config: GimpConfig):
        """
        Initialize GIMP CLI wrapper.

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Args:
            config: GIMP configuration object
        """
        self.config = config
        self.logger = logging.getLogger(__name__)
        self.system = platform.system().lower()
<<<<<<< HEAD
        
        # Validate GIMP executable
        if not self.config.gimp_executable:
            raise GimpCliError("GIMP executable not configured")
        
        if not Path(self.config.gimp_executable).exists():
            raise GimpCliError(f"GIMP executable not found: {self.config.gimp_executable}")
    
    async def execute_script_fu(self, script_content: str, timeout: Optional[int] = None) -> str:
        """
        Execute a Script-Fu script in GIMP batch mode.
        
        Args:
            script_content: Script-Fu code to execute
            timeout: Operation timeout in seconds
            
        Returns:
            str: GIMP output
            
=======

        # Validate GIMP executable (non-fatal warning during init)
        self._available = False
        if not self.config.gimp_executable:
            self.logger.warning(
                "GIMP executable not configured and auto-detection failed. Headless CLI operations will be unavailable."
            )
        elif not Path(self.config.gimp_executable).exists():
            self.logger.warning(
                f"GIMP executable not found at: {self.config.gimp_executable}. "
                "Headless CLI operations will be unavailable."
            )
        else:
            self._available = True
            self.logger.info(f"Using GIMP executable: {self.config.gimp_executable}")

    def is_available(self) -> bool:
        """Check if GIMP CLI is available for execution."""
        return self._available

    async def execute_script_fu(self, script_content: str, timeout: int | None = None) -> str:
        """
        Execute a Script-Fu script in GIMP batch mode.

        Args:
            script_content: Script-Fu code to execute
            timeout: Operation timeout in seconds

        Returns:
            str: GIMP output

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Raises:
            GimpExecutionError: If execution fails
            GimpTimeoutError: If operation times out
        """
        timeout = timeout or self.config.process_timeout
<<<<<<< HEAD
        
        # Build command arguments
        cmd_args = [
            self.config.gimp_executable,
            "-i",  # No interface
            "-d",  # No data (faster startup)
            "-f",  # No fonts (faster startup)
            "-b", script_content,
            "-b", "(gimp-quit 0)"
        ]
        
        return await self._execute_command(cmd_args, timeout)
    
    async def execute_python_fu(self, python_content: str, timeout: Optional[int] = None) -> str:
        """
        Execute Python-Fu code in GIMP (GIMP 3.0+).
        
        Args:
            python_content: Python code to execute
            timeout: Operation timeout in seconds
            
        Returns:
            str: GIMP output
            
=======

        # Build command arguments
        cmd_args = [
            self.config.gimp_executable,
            "-c",  # Console messages
            "-d",  # No data (faster startup)
            "-f",  # No fonts (faster startup)
            "-s",  # No splash
            "-b",
            script_content,
            "--quit",
        ]

        return await self._execute_command(cmd_args, timeout)

    async def execute_python_fu(self, python_content: str, timeout: int | None = None) -> str:
        """
        Execute Python-Fu code in GIMP (GIMP 3.0+).

        Args:
            python_content: Python code to execute
            timeout: Operation timeout in seconds

        Returns:
            str: GIMP output

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Raises:
            GimpExecutionError: If execution fails
            GimpTimeoutError: If operation times out
        """
        timeout = timeout or self.config.process_timeout
<<<<<<< HEAD
        
        # Create temporary Python script file
        temp_script = self.config.get_temp_file_path(".py")
        
        try:
            with open(temp_script, 'w', encoding='utf-8') as f:
                f.write(python_content)
            
            # Build command arguments for Python-Fu
            cmd_args = [
                self.config.gimp_executable,
                "-i",  # No interface
                "-d",  # No data
                "-f",  # No fonts
                "--batch-interpreter", "python-fu-eval",
                "-b", f"exec(open('{temp_script}').read())",
                "-b", "pdb.gimp_quit(1)"
            ]
            
            return await self._execute_command(cmd_args, timeout)
            
=======

        # Create temporary Python script file
        temp_script = self.config.get_temp_file_path(".py")

        try:
            with open(temp_script, "w", encoding="utf-8") as f:
                f.write(python_content)

            # Build command arguments for Python-Fu
            # NOTE: path must use forward slashes to avoid \U unicode escape issue
            script_path = str(temp_script).replace("\\", "/")
            cmd_args = [
                self.config.gimp_executable,
                "-c",  # Console messages
                "-d",  # No data
                "-f",  # No fonts
                "-s",  # No splash
                "--no-shm",  # No shared memory
                "--batch-interpreter",
                "python-fu-eval",
                "-b",
                f"exec(open('{script_path}').read())",
                "--quit",
            ]

            return await self._execute_command(cmd_args, timeout)

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        finally:
            # Clean up temporary script file
            try:
                temp_script.unlink(missing_ok=True)
            except Exception as e:
                self.logger.warning(f"Failed to clean up temp script {temp_script}: {e}")
<<<<<<< HEAD
    
    async def load_image_info(self, file_path: str) -> Dict:
        """
        Load basic image information using GIMP.
        
        Args:
            file_path: Path to image file
            
=======

    async def load_image_info(self, file_path: str) -> dict:
        """
        Load basic image information using GIMP.

        Args:
            file_path: Path to image file

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            Dict: Image metadata
        """
        # Convert to absolute path for cross-platform compatibility
        abs_path = str(Path(file_path).resolve())
<<<<<<< HEAD
        
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        script = f"""
(let* ((image (car (gimp-file-load RUN-NONINTERACTIVE "{abs_path}" "{abs_path}")))
       (width (car (gimp-image-width image)))
       (height (car (gimp-image-height image)))
       (base-type (car (gimp-image-base-type image)))
       (precision (car (gimp-image-precision image))))
  (gimp-message (string-append "WIDTH:" (number->string width)
                              "|HEIGHT:" (number->string height)
                              "|TYPE:" (number->string base-type)
                              "|PRECISION:" (number->string precision)))
  (gimp-image-delete image))
"""
<<<<<<< HEAD
        
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        try:
            output = await self.execute_script_fu(script)
            return self._parse_image_info(output)
        except Exception as e:
            raise GimpExecutionError(f"Failed to load image info for {file_path}: {e}")
<<<<<<< HEAD
    
    async def convert_image(self, 
                           input_path: str, 
                           output_path: str,
                           output_format: Optional[str] = None,
                           quality: Optional[int] = None) -> bool:
        """
        Convert image format using GIMP.
        
=======

    async def convert_image(
        self, input_path: str, output_path: str, output_format: str | None = None, quality: int | None = None
    ) -> bool:
        """
        Convert image format using GIMP.

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Args:
            input_path: Source image path
            output_path: Destination image path
            output_format: Target format (auto-detected from extension if None)
            quality: JPEG quality (1-100)
<<<<<<< HEAD
            
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            bool: True if conversion succeeded
        """
        input_abs = str(Path(input_path).resolve())
        output_abs = str(Path(output_path).resolve())
<<<<<<< HEAD
        
        # Ensure output directory exists
        Path(output_abs).parent.mkdir(parents=True, exist_ok=True)
        
        # Determine quality setting
        qual = quality or self.config.default_quality
        
=======

        # Ensure output directory exists
        Path(output_abs).parent.mkdir(parents=True, exist_ok=True)

        # Determine quality setting
        quality or self.config.default_quality

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        script = f"""
(let* ((image (car (gimp-file-load RUN-NONINTERACTIVE "{input_abs}" "{input_abs}")))
       (drawable (car (gimp-image-get-active-layer image))))
  (gimp-file-save RUN-NONINTERACTIVE image drawable "{output_abs}" "{output_abs}")
  (gimp-image-delete image)
  (gimp-message "CONVERSION:SUCCESS"))
"""
<<<<<<< HEAD
        
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        try:
            output = await self.execute_script_fu(script)
            return "CONVERSION:SUCCESS" in output
        except Exception as e:
            self.logger.error(f"Image conversion failed: {e}")
            return False
<<<<<<< HEAD
    
    async def resize_image(self,
                          input_path: str,
                          output_path: str,
                          width: int,
                          height: int,
                          maintain_aspect: bool = True) -> bool:
        """
        Resize image using GIMP.
        
=======

    async def resize_image(
        self, input_path: str, output_path: str, width: int, height: int, maintain_aspect: bool = True
    ) -> bool:
        """
        Resize image using GIMP.

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Args:
            input_path: Source image path
            output_path: Destination image path
            width: Target width in pixels
            height: Target height in pixels
            maintain_aspect: Whether to maintain aspect ratio
<<<<<<< HEAD
            
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            bool: True if resize succeeded
        """
        input_abs = str(Path(input_path).resolve())
        output_abs = str(Path(output_path).resolve())
<<<<<<< HEAD
        
        # Ensure output directory exists
        Path(output_abs).parent.mkdir(parents=True, exist_ok=True)
        
=======

        # Ensure output directory exists
        Path(output_abs).parent.mkdir(parents=True, exist_ok=True)

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        # Build resize script
        if maintain_aspect:
            resize_func = "gimp-image-scale"
        else:
            resize_func = "gimp-image-scale"
<<<<<<< HEAD
        
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        script = f"""
(let* ((image (car (gimp-file-load RUN-NONINTERACTIVE "{input_abs}" "{input_abs}")))
       (drawable (car (gimp-image-get-active-layer image))))
  ({resize_func} image {width} {height})
  (gimp-file-save RUN-NONINTERACTIVE image drawable "{output_abs}" "{output_abs}")
  (gimp-image-delete image)
  (gimp-message "RESIZE:SUCCESS"))
"""
<<<<<<< HEAD
        
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        try:
            output = await self.execute_script_fu(script)
            return "RESIZE:SUCCESS" in output
        except Exception as e:
            self.logger.error(f"Image resize failed: {e}")
            return False
<<<<<<< HEAD
    
    async def _execute_command(self, cmd_args: List[str], timeout: int) -> str:
        """
        Execute GIMP command with proper error handling.
        
        Args:
            cmd_args: Command arguments list
            timeout: Timeout in seconds
            
        Returns:
            str: Command output
            
=======

    async def _execute_command(self, cmd_args: list[str], timeout: int) -> str:
        """
        Execute GIMP command with proper error handling.

        Args:
            cmd_args: Command arguments list
            timeout: Timeout in seconds

        Returns:
            str: Command output

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Raises:
            GimpExecutionError: If execution fails
            GimpTimeoutError: If operation times out
        """
        try:
            self.logger.debug(f"Executing GIMP command: {' '.join(cmd_args[:3])}...")
<<<<<<< HEAD
            
=======

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
            # Create subprocess with proper error capture
            process = await asyncio.create_subprocess_exec(
                *cmd_args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=self.config.temp_directory,
<<<<<<< HEAD
                env=self._get_environment()
            )
            
            # Wait for completion with timeout
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
=======
                env=self._get_environment(),
            )

            # Wait for completion with timeout
            try:
                stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout)
            except TimeoutError:
>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
                # Kill the process and raise timeout error
                try:
                    process.kill()
                    await process.wait()
                except Exception:
                    pass
                raise GimpTimeoutError(f"GIMP operation timed out after {timeout} seconds")
<<<<<<< HEAD
            
            # Check return code
            if process.returncode != 0:
                error_msg = stderr.decode('utf-8', errors='replace') if stderr else "Unknown error"
                raise GimpExecutionError(f"GIMP execution failed (code {process.returncode}): {error_msg}")
            
            # Return stdout
            output = stdout.decode('utf-8', errors='replace') if stdout else ""
            self.logger.debug(f"GIMP command completed successfully")
            return output
            
=======

            # Check return code
            if process.returncode != 0:
                error_msg = stderr.decode("utf-8", errors="replace") if stderr else "Unknown error"
                raise GimpExecutionError(f"GIMP execution failed (code {process.returncode}): {error_msg}")

            # Return stdout
            output = stdout.decode("utf-8", errors="replace") if stdout else ""
            self.logger.debug("GIMP command completed successfully")
            return output

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        except (GimpTimeoutError, GimpExecutionError):
            raise
        except Exception as e:
            raise GimpExecutionError(f"Failed to execute GIMP command: {e}")
<<<<<<< HEAD
    
    def _get_environment(self) -> Dict[str, str]:
        """
        Get environment variables for GIMP execution.
        
=======

    def _get_environment(self) -> dict[str, str]:
        """
        Get environment variables for GIMP execution.

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            Dict[str, str]: Environment variables
        """
        env = os.environ.copy()
<<<<<<< HEAD
        
        # Set GIMP-specific environment variables
        env['GIMP_CONSOLE_MODE'] = '1'
        
        # Disable GIMP splash screen and user interface
        if 'DISPLAY' in env and self.system == "linux":
            # For headless Linux operation
            env['DISPLAY'] = ''
        
        return env
    
    def _parse_image_info(self, gimp_output: str) -> Dict:
        """
        Parse image information from GIMP output.
        
        Args:
            gimp_output: Raw GIMP output
            
=======

        # Set GIMP-specific environment variables
        env["GIMP_CONSOLE_MODE"] = "1"

        # Disable GIMP splash screen and user interface
        if "DISPLAY" in env and self.system == "linux":
            # For headless Linux operation
            env["DISPLAY"] = ""

        return env

    def _parse_image_info(self, gimp_output: str) -> dict:
        """
        Parse image information from GIMP output.

        Args:
            gimp_output: Raw GIMP output

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            Dict: Parsed image information
        """
        try:
            # Look for our custom message format
<<<<<<< HEAD
            lines = gimp_output.split('\n')
            for line in lines:
                if 'WIDTH:' in line and 'HEIGHT:' in line:
                    # Parse format: WIDTH:1920|HEIGHT:1080|TYPE:0|PRECISION:100
                    parts = line.split('|')
                    info = {}
                    
                    for part in parts:
                        if ':' in part:
                            key, value = part.split(':', 1)
                            if key in ['WIDTH', 'HEIGHT', 'TYPE', 'PRECISION']:
                                info[key.lower()] = int(value)
                    
                    # Convert GIMP type codes to readable names
                    type_map = {0: 'RGB', 1: 'GRAYSCALE', 2: 'INDEXED'}
                    if 'type' in info:
                        info['color_mode'] = type_map.get(info['type'], 'UNKNOWN')
                    
                    return info
            
            # Fallback: return empty info if parsing fails
            return {}
            
        except Exception as e:
            self.logger.warning(f"Failed to parse GIMP output: {e}")
            return {}
    
    def validate_image_file(self, file_path: str) -> bool:
        """
        Validate if file is a supported image format.
        
        Args:
            file_path: Path to image file
            
=======
            lines = gimp_output.split("\n")
            for line in lines:
                if "WIDTH:" in line and "HEIGHT:" in line:
                    # Parse format: WIDTH:1920|HEIGHT:1080|TYPE:0|PRECISION:100
                    parts = line.split("|")
                    info = {}

                    for part in parts:
                        if ":" in part:
                            key, value = part.split(":", 1)
                            if key in ["WIDTH", "HEIGHT", "TYPE", "PRECISION"]:
                                info[key.lower()] = int(value)

                    # Convert GIMP type codes to readable names
                    type_map = {0: "RGB", 1: "GRAYSCALE", 2: "INDEXED"}
                    if "type" in info:
                        info["color_mode"] = type_map.get(info["type"], "UNKNOWN")

                    return info

            # Fallback: return empty info if parsing fails
            return {}

        except Exception as e:
            self.logger.warning(f"Failed to parse GIMP output: {e}")
            return {}

    def validate_image_file(self, file_path: str) -> bool:
        """
        Validate if file is a supported image format.

        Args:
            file_path: Path to image file

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        Returns:
            bool: True if file is valid
        """
        try:
            path = Path(file_path)
<<<<<<< HEAD
            
            # Check if file exists
            if not path.exists():
                return False
            
            # Check file size
            if not self.config.validate_file_size(path):
                return False
            
            # Check file extension
            extension = path.suffix.lower().lstrip('.')
            if not self.config.is_format_supported(extension):
                return False
            
            return True
            
=======

            # Check if file exists
            if not path.exists():
                return False

            # Check file size
            if not self.config.validate_file_size(path):
                return False

            # Check file extension
            extension = path.suffix.lower().lstrip(".")
            if not self.config.is_format_supported(extension):
                return False

            return True

>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
        except Exception as e:
            self.logger.debug(f"File validation failed for {file_path}: {e}")
            return False
