"""Art filter pipeline: oil painting effect, stronger color, vignette, export.

Works on image files and needs no running GIMP. It replaces the former G'MIC
version: gimp_gmic_tool only edits an image open in a live GIMP that has the
G'MIC plug-in installed.
"""

STEPS = [
    ("inspect", "Read image info", "gimp_file_tool", {"operation": "info", "input_path": "{input}"}),
    (
        "oilify",
        "Apply oil painting effect",
        "gimp_filter_tool",
        {"operation": "artistic", "input_path": "{input}", "output_path": "{out}/1_oil.png", "effect": "oilify"},
    ),
    (
        "saturate",
        "Boost saturation",
        "gimp_color_tool",
        {"operation": "hue_saturation", "input_path": "{out}/1_oil.png", "output_path": "{out}/2_color.png", "saturation": 0.3},
    ),
    (
        "contrast",
        "Boost contrast",
        "gimp_color_tool",
        {"operation": "brightness_contrast", "input_path": "{out}/2_color.png", "output_path": "{out}/3_contrast.png", "contrast": 0.3},
    ),
    (
        "vignette",
        "Add vignette",
        "gimp_filter_tool",
        {"operation": "light_shadow", "input_path": "{out}/3_contrast.png", "output_path": "{out}/art.png", "effect": "vignette", "amount": 0.4},
    ),
]
DESCRIPTION = "Oil painting effect with stronger color and a vignette, exported as PNG."
