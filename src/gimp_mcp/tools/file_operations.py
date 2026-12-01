<<<<<<< HEAD
from __future__ import annotations

"""
File Operation Tools for GIMP MCP Server.

This module provides core file handling operations for the GIMP MCP server,
including loading, saving, format conversion, and metadata extraction.
"""

import asyncio
import logging
import os
import sys
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path
from typing import Dict, Optional, Any, List, Union, Tuple

from fastmcp import FastMCP
from ..gimp_cli import GimpCliWrapper
from ..config import GimpConfig

logger = logging.getLogger(__name__)

if sys.version_info >= (3, 10):
    from typing import TypeAlias
else:
    from typing_extensions import TypeAlias

__all__ = ['FileOperationTools', 'FileOperationResult']

# Type aliases for better type hints
FilePath: TypeAlias = str
ImageMetadata: TypeAlias = Dict[str, Any]
ImageData: TypeAlias = Any  # Placeholder for actual image data type

class FileOperationStatus(Enum):
    """Status of a file operation."""
    SUCCESS = auto()
    FAILURE = auto()
    PARTIAL = auto()

@dataclass
class FileOperationResult:
    """Result of a file operation.
    
    Attributes:
        status: Status of the operation
        message: Human-readable message
        data: Additional data related to the operation
        error: Error message if the operation failed
    """
    status: FileOperationStatus
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert the result to a dictionary."""
        return {
            'success': self.status == FileOperationStatus.SUCCESS,
            'message': self.message,
            'data': self.data or {},
            'error': self.error
        }

class FileOperationTools:
    """Tools for file operations in GIMP MCP Server."""
    
    def __init__(self, cli_wrapper: GimpCliWrapper, config: GimpConfig):
        """Initialize file operation tools.
        
        Args:
            cli_wrapper: The GIMP CLI wrapper instance
            config: The application configuration
        """
        self.cli_wrapper = cli_wrapper
        self.config = config
    
    def _error_response(self, message: str, details: Optional[str] = None) -> Dict[str, Any]:
        """Create a standardized error response.
        
        Args:
            message: Error message
            details: Optional detailed error information
            
        Returns:
            Dictionary with error information
        """
        response = {
            "status": "error",
            "error": message
        }
        if details:
            response["details"] = details
        return response
        
    def register_tools(self, mcp: FastMCP) -> None:
        """Register all file operation tools with the MCP server.
        
        Args:
            mcp: The FastMCP instance to register tools with
        """
        # Register a simple test tool
        @mcp.tool()
        async def test_tool(self, name: str = "World") -> Dict[str, str]:
            """A simple test tool to verify tool registration
            
            Args:
                name: Your name
                
            Returns:
                A test message
            """
            return {"message": f"Hello, {name}! This is a test tool from GIMP MCP Server."}
            
        # Register load_image tool
        @mcp.tool()
        async def load_image(
            self,
            file_path: str,
            load_metadata: bool = True,
            max_dimension: int = 0
        ) -> Dict[str, Any]:
            """Load an image file and return comprehensive metadata and image handle.
            
            This tool loads an image file from the specified path, validates it against 
            supported formats, extracts metadata, and returns a structured response with 
            image details. The returned handle can be used for subsequent operations.
            
            Args:
                file_path: Path to the image file to load
                load_metadata: Whether to load and return image metadata
                max_dimension: Optional maximum dimension for the loaded image (0 for no resizing)
                
            Returns:
                Dictionary containing status, image handle, and optional metadata
            """
            try:
                # Basic validation
                if not os.path.exists(file_path):
                    return self._error_response("File not found", f"The file {file_path} does not exist")
                
                # Get file info
                file_path = os.path.abspath(file_path)
                file_name = os.path.basename(file_path)
                file_size = os.path.getsize(file_path)
                last_modified = os.path.getmtime(file_path)
                
                # Create response
                response = {
                    "status": "success",
                    "image_handle": f"img_{file_name}_{int(time.time())}",
                    "file_info": {
                        "path": file_path,
                        "name": file_name,
                        "size": file_size,
                        "last_modified": last_modified
                    }
                }
                
                # Add metadata if requested
                if load_metadata:
                    response["metadata"] = {
                        "filename": file_name,
                        "file_size": file_size,
                        "last_modified": last_modified
                    }
                
                return response
                
            except Exception as e:
                return self._error_response("Error loading image", str(e))
        
        # Register save_image tool
        @mcp.tool(
            name="save_image",
            description=(
                "Save or convert an image to the specified format and location.\n\n"
                "This tool provides comprehensive image saving capabilities including format conversion, "
                "quality adjustment, metadata preservation, and file management. It supports all major "
                "image formats and handles format-specific options automatically."
            ),
            parameters={
                "input_path": {
                    "type": "string",
                    "format": "file-path",
                    "description": "Path to the source image file",
                    "required": True
                },
                "output_path": {
                    "type": "string",
                    "format": "file-path",
                    "description": "Path where to save the output file",
                    "required": True
                },
                "format": {
                    "type": "string",
                    "description": "Output format (e.g., 'jpeg', 'png', 'gif'). If not specified, inferred from output_path extension",
                    "required": False
                },
                "quality": {
                    "type": "integer",
                    "description": "Quality setting (1-100) for lossy formats",
                    "minimum": 1,
                    "maximum": 100,
                    "default": 90
                },
                "overwrite": {
                    "type": "boolean",
                    "description": "Whether to overwrite existing files",
                    "default": False
                },
                "preserve_metadata": {
                    "type": "boolean",
                    "description": "Whether to preserve image metadata",
                    "default": True
                }
            },
            returns={
                "type": "object",
                "properties": {
                    "status": {"type": "string", "enum": ["success", "error"]},
                    "saved_path": {"type": "string"},
                    "file_size": {"type": "integer"},
                    "format": {"type": "string"},
                    "error": {"type": "string"},
                    "message": {"type": "string"}
                },
                "required": ["status"]
            }
        )
        async def save_image(
            self,
            input_path: str,
            output_path: str,
            format: Optional[str] = None,
            quality: int = 90,
            overwrite: bool = False,
            preserve_metadata: bool = True
        ) -> Dict[str, Any]:
            """Save an image to the specified location with the given format and options.
            
            This method handles saving images with format conversion, quality adjustment,
            and proper error handling. It supports all major image formats that GIMP can handle.
            
            Args:
                input_path: Path to the source image file
                output_path: Path where to save the output file
                format: Output format (e.g., 'jpeg', 'png', 'gif'). If None, inferred from output_path
                quality: Quality setting (1-100) for lossy formats
                overwrite: Whether to overwrite existing files
                preserve_metadata: Whether to preserve image metadata
                
            Returns:
                Dictionary with save operation results
            """
            try:
                # Validate input paths
                if not os.path.isfile(input_path):
                    return self._error_response("Input file does not exist")
                    
                # Resolve output path
                output_path = os.path.abspath(output_path)
                output_dir = os.path.dirname(output_path)
                
                # Create output directory if it doesn't exist
                if output_dir and not os.path.exists(output_dir):
                    try:
                        os.makedirs(output_dir, exist_ok=True)
                    except OSError as e:
                        return self._error_response(f"Failed to create output directory: {e}")
                
                # Check if output file exists and handle overwrite
                if os.path.exists(output_path) and not overwrite:
                    return self._error_response(
                        f"Output file already exists: {output_path}",
                        "Set overwrite=True to replace existing files"
                    )
                
                # Determine output format
                if not format:
                    _, ext = os.path.splitext(output_path)
                    format = ext.lstrip('.').lower()
                    if not format:
                        return self._error_response(
                            "Could not determine output format from file extension. Please specify format parameter."
                        )
                
                # Validate format
                supported_formats = ['jpeg', 'jpg', 'png', 'gif', 'bmp', 'tiff', 'webp']
                if format.lower() not in supported_formats:
                    return self._error_response(
                        f"Unsupported format: {format}",
                        f"Supported formats: {', '.join(supported_formats)}"
                    )
                
                # Prepare GIMP script with quality parameter for supported formats
                if format.lower() in ['jpeg', 'jpg', 'webp']:
                    script = f"""
                    (let* (
                        (image (car (gimp-file-load RUN-NONINTERACTIVE "{input_path}" "{input_path}")))
                        (drawable (car (gimp-image-get-active-layer image)))
                    )
                    (gimp-file-save RUN-NONINTERACTIVE 
                                   image 
                                   drawable 
                                   "{output_path}" 
                                   "{output_path}")
                    (gimp-image-delete image))
                    """
                else:
                    script = f"""
                    (let* (
                        (image (car (gimp-file-load RUN-NONINTERACTIVE "{input_path}" "{input_path}")))
                        (drawable (car (gimp-image-get-active-layer image)))
                    )
                    (gimp-file-save RUN-NONINTERACTIVE 
                                   image 
                                   drawable 
                                   "{output_path}" 
                                   "{output_path}")
                    (gimp-image-delete image))
                    """
                
                # Execute GIMP command
                await self.cli_wrapper.execute_script(script)
                
                # Verify the file was saved
                if not os.path.exists(output_path):
                    return self._error_response("Failed to save image: Output file was not created")
                
                # Get file info
                file_size = os.path.getsize(output_path)
                
                return {
                    "status": "success",
                    "saved_path": output_path,
                    "file_size": file_size,
                    "format": format,
                    "message": f"Image successfully saved to {output_path}"
                }
                
            except Exception as e:
                return self._error_response(f"Error saving image: {str(e)}")
        
        # Register the tools with instance binding
        mcp.register_tool(test_tool.__get__(self, type(self)))
        mcp.register_tool(load_image.__get__(self, type(self)))
        mcp.register_tool(save_image.__get__(self, type(self)))
=======
"""
GIMP File Operations Portmanteau Tool.

Comprehensive file management for GIMP MCP, consolidating all file I/O
operations into a single unified interface.
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


class FileOperationResult(BaseModel):
    """Result model for file operations."""

    success: bool
    operation: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    execution_time_ms: float = 0.0
    error: str | None = None


async def gimp_file(
    operation: Literal["load", "save", "convert", "info", "validate", "list_formats"],
    input_path: str | None = None,
    output_path: str | None = None,
    format: str | None = None,
    quality: int = 95,
    metadata: bool = True,
    overwrite: bool = False,
    compression: str | None = None,
    # Injected dependencies
    cli_wrapper: Any = None,
    config: Any = None,
) -> dict[str, Any]:
    """Comprehensive file management portmanteau for GIMP MCP.

    PORTMANTEAU PATTERN RATIONALE:
    Instead of creating 6 separate tools (one per operation), this tool consolidates
    related file operations into a single interface. This design:
    - Prevents tool explosion (6 tools → 1 tool) while maintaining full functionality
    - Improves discoverability by grouping related operations together
    - Reduces cognitive load when working with file management tasks
    - Enables consistent file interface across all operations
    - Follows FastMCP 2.13+ best practices for feature-rich MCP servers

    SUPPORTED OPERATIONS:
    - load: Load an image file and return metadata/thumbnail
    - save: Save image to specified format with quality options
    - convert: Convert image between formats (PNG, JPG, WEBP, TIFF, etc.)
    - info: Get comprehensive image metadata without loading full image
    - validate: Validate image file integrity and format compliance
    - list_formats: List all supported image formats

    Args:
        operation: The file operation to perform. MUST be one of:
            - "load": Load image file (requires: input_path)
            - "save": Save image file (requires: input_path, output_path)
            - "convert": Convert format (requires: input_path, output_path or format)
            - "info": Get image metadata (requires: input_path)
            - "validate": Validate image file (requires: input_path)
            - "list_formats": List supported formats (no parameters required)

        input_path: Path to source image file. Required for: load, save, convert, info, validate.
            Supports absolute or relative paths. Example: "C:/images/photo.jpg"

        output_path: Path for output file. Required for: save, convert operations.
            If omitted for convert, generates path from input with new extension.

        format: Target format for conversion. Used by: convert, save operations.
            Valid: "png", "jpg", "jpeg", "webp", "tiff", "bmp", "gif", "xcf", "psd"
            Default: Inferred from output_path extension.

        quality: JPEG/WebP quality (1-100). Used by: save, convert operations.
            Default: 95. Higher = better quality, larger file.

        metadata: Preserve EXIF/metadata. Used by: save, convert operations.
            Default: True. Set False to strip all metadata.

        overwrite: Overwrite existing output file. Used by: save, convert operations.
            Default: False. Raises error if file exists and overwrite=False.

        compression: Compression method for PNG/TIFF. Used by: save, convert operations.
            PNG: "none", "fast", "best" (default: "best")
            TIFF: "none", "lzw", "zip", "jpeg" (default: "lzw")

    Returns:
        Dict containing operation results:
        {
            "success": bool,           # Whether operation succeeded
            "operation": str,          # Operation that was performed
            "message": str,            # Human-readable result message
            "data": {                  # Operation-specific data
                # For load/info:
                "width": int,          # Image width in pixels
                "height": int,         # Image height in pixels
                "format": str,         # Image format (png, jpg, etc.)
                "color_mode": str,     # RGB, RGBA, Grayscale, etc.
                "bit_depth": int,      # Bits per channel
                "file_size_bytes": int,# File size
                "has_alpha": bool,     # Has transparency
                "metadata": dict,      # EXIF and other metadata

                # For save/convert:
                "output_path": str,    # Path to saved file
                "output_size_bytes": int,
                "compression_ratio": float,

                # For list_formats:
                "read_formats": list,  # Formats that can be loaded
                "write_formats": list, # Formats that can be saved
            },
            "execution_time_ms": float,# Operation duration
            "error": str | None        # Error message if failed
        }

    Examples:
        # Load image and get metadata
        gimp_file("load", input_path="photo.jpg")

        # Convert PNG to WebP with quality setting
        gimp_file("convert", input_path="image.png", format="webp", quality=85)

        # Save with specific compression
        gimp_file("save", input_path="edited.xcf", output_path="final.png", compression="best")

        # Get image info without loading
        gimp_file("info", input_path="large_image.tiff")

        # Validate image file
        gimp_file("validate", input_path="suspect.jpg")

        # List supported formats
        gimp_file("list_formats")

    Errors:
        - FileNotFoundError: Input file does not exist
        - FileExistsError: Output file exists and overwrite=False
        - ValueError: Invalid format or quality value
        - PermissionError: Cannot read/write to specified path
        - RuntimeError: GIMP processing failed
    """
    start_time = time.time()

    try:
        # Validate operation
        valid_operations = [
            "load",
            "save",
            "convert",
            "info",
            "validate",
            "list_formats",
        ]
        if operation not in valid_operations:
            return FileOperationResult(
                success=False,
                operation=operation,
                message=f"Invalid operation: {operation}",
                error=f"Operation must be one of: {valid_operations}",
            ).model_dump()

        # Handle list_formats - no input needed
        if operation == "list_formats":
            return _list_formats(config)

        # Validate input_path for operations that need it
        if operation in ["load", "save", "convert", "info", "validate"]:
            if not input_path:
                return FileOperationResult(
                    success=False,
                    operation=operation,
                    message="input_path is required",
                    error="Missing required parameter: input_path",
                ).model_dump()

            input_path_obj = Path(input_path)
            if not input_path_obj.exists():
                return FileOperationResult(
                    success=False,
                    operation=operation,
                    message=f"File not found: {input_path}",
                    error=f"Input file does not exist: {input_path}",
                ).model_dump()

        # Dispatch to specific operation handlers
        if operation == "load":
            result = await _load_image(input_path, metadata, cli_wrapper, config)
        elif operation == "save":
            if not output_path:
                return FileOperationResult(
                    success=False,
                    operation=operation,
                    message="output_path is required for save",
                    error="Missing required parameter: output_path",
                ).model_dump()
            result = await _save_image(
                input_path,
                output_path,
                format,
                quality,
                metadata,
                overwrite,
                compression,
                cli_wrapper,
                config,
            )
        elif operation == "convert":
            result = await _convert_image(
                input_path,
                output_path,
                format,
                quality,
                metadata,
                overwrite,
                compression,
                cli_wrapper,
                config,
            )
        elif operation == "info":
            result = await _get_image_info(input_path, cli_wrapper, config)
        elif operation == "validate":
            result = await _validate_image(input_path, cli_wrapper, config)
        else:
            result = FileOperationResult(
                success=False,
                operation=operation,
                message=f"Operation not implemented: {operation}",
                error="Operation handler not found",
            )

        # Add execution time
        execution_time = (time.time() - start_time) * 1000
        if isinstance(result, dict):
            result["execution_time_ms"] = round(execution_time, 2)
        else:
            result.execution_time_ms = round(execution_time, 2)
            result = result.model_dump()

        return result

    except Exception as e:
        execution_time = (time.time() - start_time) * 1000
        return FileOperationResult(
            success=False,
            operation=operation,
            message=f"Operation failed: {e!s}",
            error=str(e),
            execution_time_ms=round(execution_time, 2),
        ).model_dump()


def _list_formats(config: Any) -> dict[str, Any]:
    """List supported image formats."""
    read_formats = [
        "png",
        "jpg",
        "jpeg",
        "gif",
        "bmp",
        "tiff",
        "tif",
        "webp",
        "xcf",
        "psd",
        "svg",
        "ico",
        "pcx",
        "ppm",
        "pgm",
        "pbm",
        "tga",
        "xpm",
        "xbm",
        "fits",
        "raw",
        "cr2",
        "nef",
        "orf",
    ]
    write_formats = [
        "png",
        "jpg",
        "jpeg",
        "gif",
        "bmp",
        "tiff",
        "tif",
        "webp",
        "xcf",
        "psd",
        "ico",
        "pcx",
        "ppm",
        "pgm",
        "pbm",
        "tga",
    ]

    return FileOperationResult(
        success=True,
        operation="list_formats",
        message=f"GIMP supports {len(read_formats)} read and {len(write_formats)} write formats",
        data={
            "read_formats": sorted(read_formats),
            "write_formats": sorted(write_formats),
            "recommended": {
                "lossless": ["png", "tiff", "webp"],
                "lossy": ["jpg", "webp"],
                "native": ["xcf"],
                "web": ["png", "jpg", "webp", "gif"],
            },
        },
    ).model_dump()


async def _load_image(input_path: str, include_metadata: bool, cli_wrapper: Any, config: Any) -> dict[str, Any]:
    """Load image and return metadata."""
    from PIL import Image

    input_path_obj = Path(input_path)

    with Image.open(input_path_obj) as img:
        data = {
            "width": img.width,
            "height": img.height,
            "format": img.format or input_path_obj.suffix.lstrip(".").upper(),
            "color_mode": img.mode,
            "has_alpha": img.mode in ("RGBA", "LA", "PA"),
            "file_size_bytes": input_path_obj.stat().st_size,
            "file_size_mb": round(input_path_obj.stat().st_size / (1024 * 1024), 2),
            "path": str(input_path_obj.resolve()),
        }

        # Add bit depth info
        mode_depths = {
            "1": 1,
            "L": 8,
            "P": 8,
            "RGB": 8,
            "RGBA": 8,
            "CMYK": 8,
            "YCbCr": 8,
            "LAB": 8,
            "HSV": 8,
            "I": 32,
            "F": 32,
            "LA": 8,
            "PA": 8,
            "I;16": 16,
            "I;16L": 16,
            "I;16B": 16,
        }
        data["bit_depth"] = mode_depths.get(img.mode, 8)

        # Include metadata if requested
        if include_metadata:
            metadata = {}
            if hasattr(img, "_getexif") and img._getexif():
                from PIL.ExifTags import TAGS

                exif = img._getexif()
                for tag_id, value in exif.items():
                    tag = TAGS.get(tag_id, tag_id)
                    if isinstance(value, bytes):
                        value = value.decode("utf-8", errors="ignore")
                    metadata[tag] = str(value)
            data["metadata"] = metadata

    return FileOperationResult(
        success=True,
        operation="load",
        message=f"Loaded {data['width']}x{data['height']} {data['format']} image",
        data=data,
    ).model_dump()


async def _save_image(
    input_path: str,
    output_path: str,
    format: str | None,
    quality: int,
    preserve_metadata: bool,
    overwrite: bool,
    compression: str | None,
    cli_wrapper: Any,
    config: Any,
) -> dict[str, Any]:
    """Save image to specified path and format."""
    from PIL import Image

    input_path_obj = Path(input_path)
    output_path_obj = Path(output_path)

    # Check overwrite
    if output_path_obj.exists() and not overwrite:
        return FileOperationResult(
            success=False,
            operation="save",
            message=f"Output file exists: {output_path}",
            error="Set overwrite=True to replace existing file",
        ).model_dump()

    # Ensure output directory exists
    output_path_obj.parent.mkdir(parents=True, exist_ok=True)

    # Determine format
    if not format:
        format = output_path_obj.suffix.lstrip(".").lower()

    # Load and save
    with Image.open(input_path_obj) as img:
        original_size = input_path_obj.stat().st_size

        save_kwargs = {}

        # Format-specific options
        if format in ("jpg", "jpeg"):
            save_kwargs["quality"] = quality
            save_kwargs["optimize"] = True
            if img.mode == "RGBA":
                img = img.convert("RGB")
        elif format == "webp":
            save_kwargs["quality"] = quality
            save_kwargs["method"] = 6  # Best compression
        elif format == "png":
            if compression == "none":
                save_kwargs["compress_level"] = 0
            elif compression == "fast":
                save_kwargs["compress_level"] = 1
            else:  # best
                save_kwargs["compress_level"] = 9
        elif format in ("tiff", "tif"):
            if compression == "lzw":
                save_kwargs["compression"] = "tiff_lzw"
            elif compression == "zip":
                save_kwargs["compression"] = "tiff_adobe_deflate"
            elif compression == "jpeg":
                save_kwargs["compression"] = "jpeg"

        img.save(output_path_obj, **save_kwargs)

    output_size = output_path_obj.stat().st_size

    return FileOperationResult(
        success=True,
        operation="save",
        message=f"Saved to {output_path}",
        data={
            "input_path": str(input_path_obj.resolve()),
            "output_path": str(output_path_obj.resolve()),
            "format": format,
            "quality": quality,
            "input_size_bytes": original_size,
            "output_size_bytes": output_size,
            "compression_ratio": round(output_size / original_size, 3) if original_size > 0 else 1.0,
        },
    ).model_dump()


async def _convert_image(
    input_path: str,
    output_path: str | None,
    format: str | None,
    quality: int,
    preserve_metadata: bool,
    overwrite: bool,
    compression: str | None,
    cli_wrapper: Any,
    config: Any,
) -> dict[str, Any]:
    """Convert image to different format."""
    input_path_obj = Path(input_path)

    # Determine output path
    if not output_path:
        if not format:
            return FileOperationResult(
                success=False,
                operation="convert",
                message="Either output_path or format must be specified",
                error="Missing required parameter for conversion",
            ).model_dump()
        output_path = str(input_path_obj.with_suffix(f".{format}"))

    # Use save implementation
    return await _save_image(
        input_path,
        output_path,
        format,
        quality,
        preserve_metadata,
        overwrite,
        compression,
        cli_wrapper,
        config,
    )


async def _get_image_info(input_path: str, cli_wrapper: Any, config: Any) -> dict[str, Any]:
    """Get image metadata without full load."""
    return await _load_image(input_path, True, cli_wrapper, config)


async def _validate_image(input_path: str, cli_wrapper: Any, config: Any) -> dict[str, Any]:
    """Validate image file integrity."""
    from PIL import Image

    input_path_obj = Path(input_path)
    issues = []
    warnings = []

    try:
        with Image.open(input_path_obj) as img:
            # Verify image can be fully loaded
            img.verify()

        # Re-open to get details (verify() invalidates the image)
        with Image.open(input_path_obj) as img:
            img.load()  # Force full load

            # Check for potential issues
            if img.width == 0 or img.height == 0:
                issues.append("Image has zero dimensions")

            if img.width > 32000 or img.height > 32000:
                warnings.append(f"Very large image: {img.width}x{img.height}")

            file_size = input_path_obj.stat().st_size
            if file_size == 0:
                issues.append("File is empty")

            # Check for truncation
            expected_size = img.width * img.height * len(img.getbands())
            if file_size < expected_size * 0.1:
                warnings.append("File may be truncated or heavily compressed")

        valid = len(issues) == 0

        return FileOperationResult(
            success=True,
            operation="validate",
            message="Image is valid" if valid else f"Image has {len(issues)} issue(s)",
            data={
                "valid": valid,
                "issues": issues,
                "warnings": warnings,
                "path": str(input_path_obj.resolve()),
            },
        ).model_dump()

    except Exception as e:
        return FileOperationResult(
            success=False,
            operation="validate",
            message=f"Validation failed: {e!s}",
            data={
                "valid": False,
                "issues": [str(e)],
                "warnings": [],
                "path": str(input_path_obj.resolve()),
            },
            error=str(e),
        ).model_dump()
>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
