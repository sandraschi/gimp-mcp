<<<<<<< HEAD
from __future__ import annotations

"""
GIMP MCP Tools Package.

This package contains all the tool categories for the GIMP MCP server,
providing comprehensive image editing capabilities through GIMP integration.
"""

import sys
import logging
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Type, TypeVar, Union

# Set up logging
logger = logging.getLogger(__name__)

# Define base class first
class BaseToolCategory:
    """Base class for all tool categories."""
    pass

# Create type variable for tool categories
ToolCategoryT = TypeVar('ToolCategoryT', bound=BaseToolCategory)

# Import tool categories
try:
    # Import all tool categories
    from .file_operations_tools import FileOperationTools
    from .transforms import TransformTools
    from .color_adjustments import ColorAdjustmentTools
    from .filters import FilterTools
    from .batch_processing import BatchProcessingTools
    from .help_tools import HelpTools
    from .layer_management import LayerManagementTools
    from .image_analysis import ImageAnalysisTools
    from .performance_tools import PerformanceTools
    
    # Define all tool categories
    ALL_TOOL_CATEGORIES = [
        FileOperationTools,
        TransformTools,
        ColorAdjustmentTools,
        FilterTools,
        BatchProcessingTools,
        HelpTools,
        LayerManagementTools,
        ImageAnalysisTools,
        PerformanceTools
    ]
    
    MISSING_IMPLEMENTATIONS = False
    
except ImportError as e:
    logger.error(f"Failed to import tool categories: {e}")
    MISSING_IMPLEMENTATIONS = True
    ALL_TOOL_CATEGORIES: List[Type[BaseToolCategory]] = []

# Version information
__version__ = "0.1.0"

# Define tool categories mapping
TOOL_CATEGORIES = {
    "file_operations": FileOperationTools if 'FileOperationTools' in globals() else None,
    "transforms": TransformTools if 'TransformTools' in globals() else None,
    "color_adjustments": ColorAdjustmentTools if 'ColorAdjustmentTools' in globals() else None,
    "filters": FilterTools if 'FilterTools' in globals() else None,
    "batch_processing": BatchProcessingTools if 'BatchProcessingTools' in globals() else None,
    "help_tools": HelpTools if 'HelpTools' in globals() else None,
    "layer_management": LayerManagementTools if 'LayerManagementTools' in globals() else None,
    "image_analysis": ImageAnalysisTools if 'ImageAnalysisTools' in globals() else None,
    "performance_tools": PerformanceTools if 'PerformanceTools' in globals() else None
}

def get_tool_category(category_name: str) -> Type[BaseToolCategory]:
    """Get a tool category by name."""
    if MISSING_IMPLEMENTATIONS:
        raise RuntimeError("Some tool categories failed to import. Check logs for details.")
    
    category = TOOL_CATEGORIES.get(category_name.lower())
    if category is None:
        valid_categories = ", ".join(f'"{name}"' for name in TOOL_CATEGORIES if TOOL_CATEGORIES[name] is not None)
        raise ValueError(
            f"Unknown tool category: '{category_name}'. "
            f"Valid categories are: {valid_categories}"
        )
    return category

def list_tool_categories(include_experimental: bool = False) -> List[str]:
    """List all available tool categories."""
    if MISSING_IMPLEMENTATIONS:
        raise RuntimeError("Some tool categories failed to import. Check logs for details.")
    
    return [name for name, cls in TOOL_CATEGORIES.items() 
           if cls is not None and (include_experimental or not getattr(cls, 'EXPERIMENTAL', False))]

def get_tool_category_info(category_name: str) -> Dict[str, Any]:
    """Get information about a specific tool category."""
    category = get_tool_category(category_name)
    return {
        'name': category_name,
        'display_name': getattr(category, 'DISPLAY_NAME', category_name.replace('_', ' ').title()),
        'description': getattr(category, 'DESCRIPTION', ''),
        'version': getattr(category, 'VERSION', '0.1.0'),
        'experimental': getattr(category, 'EXPERIMENTAL', False),
        'requires_gpu': getattr(category, 'REQUIRES_GPU', False)
    }

__all__ = [
    'BaseToolCategory',
    'FileOperationResult',
    'FileOperationTools',
    'TransformTools',
    'ColorAdjustmentTools',
    'FilterTools',
    'BatchProcessingTools',
    'HelpTools',
    'LayerManagementTools',
    'ImageAnalysisTools',
    'PerformanceTools',
    'get_tool_category',
    'list_tool_categories',
    'get_tool_category_info'
]

# Additional metadata for tool categories
@dataclass
class ToolCategoryInfo:
    """Metadata and information about a tool category."""
    name: str
    display_name: str
    description: str
    version: str
    category: str = "general"
    experimental: bool = False
    requires_gpu: bool = False

def get_tool_category(category_name: str) -> Type[BaseToolCategory]:
    """
    Get a tool category class by name.
    
    Args:
        category_name: Name of the tool category (case-insensitive)
        
    Returns:
        The tool category class
        
    Raises:
        ValueError: If the category name is invalid
        RuntimeError: If there are missing implementations
    """
    if MISSING_IMPLEMENTATIONS:
        raise RuntimeError("Some tool categories failed to import. Check logs for details.")
        
    category_name = category_name.lower().strip()
    if category_name not in TOOL_CATEGORIES:
        valid_categories = ", ".join(f'"{name}"' for name in TOOL_CATEGORIES)
        raise ValueError(
            f"Unknown tool category: '{category_name}'. "
            f"Valid categories are: {valid_categories}"
        )
    return TOOL_CATEGORIES[category_name]

def list_tool_categories(include_experimental: bool = False) -> List[str]:
    """
    Get a list of all available tool category names.
    
    Args:
        include_experimental: Whether to include experimental tool categories
        
    Returns:
        List of tool category names, optionally filtered by experimental status
    """
    if include_experimental:
        return list(TOOL_CATEGORIES.keys())
        
    # Filter out experimental tools
    return [
        name for name, cls in TOOL_CATEGORIES.items()
        if not getattr(cls, 'EXPERIMENTAL', False)
    ]

def get_tool_category_info(category_name: str) -> Dict[str, Any]:
    """
    Get detailed information about a specific tool category.
    
    Args:
        category_name: Name of the tool category
        
    Returns:
        Dictionary containing category information including:
        - name: Internal name of the category
        - display_name: Human-readable name
        - description: Detailed description
        - version: Version string
        - experimental: Whether this is an experimental feature
        - requires_gpu: Whether GPU acceleration is required
        - tools: List of available tools in this category
    
    Raises:
        ValueError: If the category name is invalid
    """
    category = get_tool_category(category_name)
    
    # Get basic metadata from the class
    info: Dict[str, Any] = {
        "name": category_name,
        "display_name": getattr(category, "DISPLAY_NAME", category_name.replace("_", " ").title()),
        "description": (getattr(category, "__doc__", "") or "No description available").strip(),
        "version": getattr(category, "VERSION", "0.1.0"),
        "experimental": getattr(category, "EXPERIMENTAL", False),
        "requires_gpu": getattr(category, "REQUIRES_GPU", False),
        "tools": []
    }
    
    # Find all public methods that are marked as tools
    for name in dir(category):
        if name.startswith("_"):
            continue
            
        method = getattr(category, name)
        if callable(method) and hasattr(method, "_tool_metadata"):
            tool_info = {
                "name": name,
                "description": method._tool_metadata.get("description", ""),
                "parameters": method._tool_metadata.get("parameters", {})
            }
            info["tools"].append(tool_info)
    
    return info
=======
"""
GIMP MCP Tools - FastMCP 2.13+ Portmanteau Architecture.

Consolidated tools for reduced cognitive load and better discoverability.

Instead of 50+ individual tools, GIMP MCP consolidates related operations into 17
master tools. Each tool handles a specific domain with multiple operations.

TOOLS:
- gimp_file: File operations (load, save, convert, info)
- gimp_transform: Geometric transforms (resize, crop, rotate, flip)
- gimp_color: Color adjustments (brightness, levels, curves, HSL)
- gimp_filter: Filters (blur, sharpen, noise, artistic)
- gimp_layer: Layer management (create, merge, flatten)
- gimp_analysis: Image analysis (quality, statistics, compare)
- gimp_batch: Batch processing (resize, convert, watermark)
- gimp_system: System operations (status, help, cache)
- gimp_workspace: Workspace state (list images, undo/redo, metadata, resolution)
- gimp_channel: Channel management (create, delete, list, color, opacity)
- gimp_gmic: G'MIC filter integration (list_categories, apply, apply_named)
- gimp_gegl: GEGL operation wrapper (list_ops, apply)
- gimp_color_management: ICC color management (profile_info, assign, convert, proofing)
"""

from .analysis import gimp_analysis
from .animation import gimp_animation
from .batch import gimp_batch
from .channel import gimp_channel
from .color import gimp_color
from .color_mgmt import gimp_color_management
from .file_operations import gimp_file
from .filter import gimp_filter
from .gegl import gimp_gegl
from .gmic import gimp_gmic
from .layer import gimp_layer
from .parasites import gimp_parasites
from .paths import gimp_paths
from .pdb_proxy import gimp_pdb
from .system import gimp_system
from .transform import gimp_transform
from .workspace import gimp_workspace

__all__ = [
    "gimp_analysis",
    "gimp_animation",
    "gimp_batch",
    "gimp_channel",
    "gimp_color",
    "gimp_color_management",
    "gimp_file",
    "gimp_filter",
    "gimp_gegl",
    "gimp_gmic",
    "gimp_layer",
    "gimp_parasites",
    "gimp_paths",
    "gimp_pdb",
    "gimp_system",
    "gimp_transform",
    "gimp_workspace",
]

# Tool metadata for discovery
PORTMANTEAU_TOOLS = [
    {
        "name": "gimp_file",
        "function": gimp_file,
        "category": "file_operations",
        "operations": ["load", "save", "convert", "info", "validate", "list_formats"],
    },
    {
        "name": "gimp_transform",
        "function": gimp_transform,
        "category": "transforms",
        "operations": [
            "resize",
            "crop",
            "rotate",
            "flip",
            "scale",
            "perspective",
            "autocrop",
        ],
    },
    {
        "name": "gimp_color",
        "function": gimp_color,
        "category": "color_adjustments",
        "operations": [
            "brightness_contrast",
            "levels",
            "curves",
            "color_balance",
            "hue_saturation",
            "colorize",
            "threshold",
            "posterize",
            "desaturate",
            "invert",
            "auto_levels",
            "auto_color",
        ],
    },
    {
        "name": "gimp_filter",
        "function": gimp_filter,
        "category": "filters",
        "operations": [
            "blur",
            "sharpen",
            "noise",
            "edge_detect",
            "artistic",
            "enhance",
            "distort",
            "light_shadow",
        ],
    },
    {
        "name": "gimp_layer",
        "function": gimp_layer,
        "category": "layer_management",
        "operations": [
            "create",
            "duplicate",
            "delete",
            "merge",
            "flatten",
            "reorder",
            "properties",
            "info",
        ],
    },
    {
        "name": "gimp_analysis",
        "function": gimp_analysis,
        "category": "image_analysis",
        "operations": [
            "quality",
            "statistics",
            "histogram",
            "compare",
            "detect_issues",
            "report",
            "color_profile",
            "metadata",
        ],
    },
    {
        "name": "gimp_batch",
        "function": gimp_batch,
        "category": "batch_processing",
        "operations": [
            "resize",
            "convert",
            "process",
            "watermark",
            "rename",
            "optimize",
        ],
    },
    {
        "name": "gimp_system",
        "function": gimp_system,
        "category": "system",
        "operations": [
            "status",
            "help",
            "diagnostics",
            "cache",
            "config",
            "performance",
            "tools",
            "version",
        ],
    },
    {
        "name": "gimp_pdb",
        "function": gimp_pdb,
        "category": "pdb_proxy",
        "operations": ["pdb_call"],
        "description": "Generic GIMP PDB proxy — calls any procedure by name. Universal escape hatch to the full ~1000-procedure PDB.",
    },
    {
        "name": "gimp_workspace",
        "function": gimp_workspace,
        "category": "workspace",
        "operations": [
            "list_images",
            "current_image",
            "undo_count",
            "undo",
            "redo",
            "undo_group_start",
            "undo_group_end",
            "get_metadata",
            "set_resolution",
            "set_unit",
        ],
    },
    {
        "name": "gimp_channel",
        "function": gimp_channel,
        "category": "channel_management",
        "operations": [
            "create",
            "delete",
            "list",
            "set_color",
            "set_opacity",
            "set_show_masked",
            "duplicate",
            "info",
        ],
    },
    {
        "name": "gimp_animation",
        "function": gimp_animation,
        "category": "animation",
        "operations": [
            "list_frames",
            "set_frame_delay",
            "optimize_for_gif",
            "export_gif",
            "frame_count",
        ],
    },
    {
        "name": "gimp_paths",
        "function": gimp_paths,
        "category": "vector_paths",
        "operations": [
            "create",
            "delete",
            "list",
            "stroke",
            "import_svg",
            "export_svg",
            "set_name",
            "get_points",
        ],
    },
    {
        "name": "gimp_parasites",
        "function": gimp_parasites,
        "category": "xcf_parasites",
        "operations": [
            "list_image",
            "list_drawable",
            "attach_image",
            "attach_drawable",
            "detach_image",
            "detach_drawable",
            "get_image",
            "get_drawable",
            "get_animation_delay",
        ],
    },
    {
        "name": "gimp_gmic",
        "function": gimp_gmic,
        "category": "gmic_filters",
        "operations": ["list_categories", "apply", "apply_named", "list_filters"],
        "description": "G'MIC filter integration — 500+ filters via plug-in-gmic PDB procedure.",
    },
    {
        "name": "gimp_gegl",
        "function": gimp_gegl,
        "category": "gegl_operations",
        "operations": ["list_ops", "apply"],
        "description": "GEGL operation wrapper — GIMP 3 non-destructive editing engine.",
    },
    {
        "name": "gimp_color_management",
        "function": gimp_color_management,
        "category": "color_management",
        "operations": [
            "profile_info",
            "assign_profile",
            "convert_profile",
            "get_effective_profile",
            "soft_proofing",
            "simulation_profile",
            "list_profiles",
        ],
        "description": "ICC color management — profile info, assignment, conversion, soft proofing.",
    },
]


def get_all_tools():
    """Return all portmanteau tool functions for registration."""
    return [tool["function"] for tool in PORTMANTEAU_TOOLS]


def get_tool_metadata():
    """Return metadata for all portmanteau tools."""
    return PORTMANTEAU_TOOLS
>>>>>>> 49274ab (add Playwright e2e: backend health + frontend load smoke tests)
