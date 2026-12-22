"""Product photo pipeline: trim, auto levels, sharpen, export with thumbnail.

Works on image files and needs no running GIMP. Background removal and drop
shadow are not included: no gimp-mcp tool implements them yet.
"""

STEPS = [
    (
        "trim",
        "Trim empty border",
        "gimp_transform_tool",
        {"operation": "autocrop", "input_path": "{input}", "output_path": "{out}/1_trim.png"},
    ),
    (
        "levels",
        "Auto levels",
        "gimp_color_tool",
        {"operation": "auto_levels", "input_path": "{out}/1_trim.png", "output_path": "{out}/2_levels.png"},
    ),
    (
        "sharpen",
        "Sharpen details",
        "gimp_filter_tool",
        {"operation": "sharpen", "input_path": "{out}/2_levels.png", "output_path": "{out}/product.png", "amount": 1.0},
    ),
    (
        "thumbnail",
        "Export JPEG thumbnail",
        "gimp_transform_tool",
        {"operation": "resize", "input_path": "{out}/product.png", "output_path": "{out}/product_thumb.jpg", "width": 320, "height": 320},
    ),
    ("check", "Check for image issues", "gimp_analysis_tool", {"operation": "detect_issues", "input_path": "{out}/product.png"}),
]
DESCRIPTION = "E-commerce product photo: trim, auto levels, sharpen, then export PNG and JPEG thumbnail."
