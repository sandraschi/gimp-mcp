"""Portrait retouching pipeline: soften, sharpen, vignette, export.

Works on image files and needs no running GIMP. Softening and sharpening apply
to the whole picture; there is no skin or eye detection.
"""

STEPS = [
    ("quality_before", "Measure quality before", "gimp_analysis_tool", {"operation": "quality", "input_path": "{input}"}),
    (
        "soften",
        "Soften skin (light Gaussian blur)",
        "gimp_filter_tool",
        {"operation": "blur", "input_path": "{input}", "output_path": "{out}/1_soft.png", "method": "gaussian", "radius": 1.5},
    ),
    (
        "sharpen",
        "Sharpen overall image",
        "gimp_filter_tool",
        {"operation": "sharpen", "input_path": "{out}/1_soft.png", "output_path": "{out}/2_sharp.png", "amount": 0.8},
    ),
    (
        "vignette",
        "Add subtle vignette",
        "gimp_filter_tool",
        {"operation": "light_shadow", "input_path": "{out}/2_sharp.png", "output_path": "{out}/3_vignette.png", "effect": "vignette", "amount": 0.3},
    ),
    (
        "export",
        "Export JPEG",
        "gimp_file_tool",
        {"operation": "convert", "input_path": "{out}/3_vignette.png", "output_path": "{out}/portrait.jpg", "format": "jpg", "quality": 92},
    ),
    ("quality_after", "Measure quality after", "gimp_analysis_tool", {"operation": "quality", "input_path": "{out}/portrait.jpg"}),
]
DESCRIPTION = "Portrait retouch: soften, sharpen, add vignette, with quality measured before and after."
