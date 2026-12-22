"""Operations that run INSIDE GIMP 3.2. Never import this file from the server.

gimp_exec.build_code() sends the text of this file to GIMP, followed by a call of
run(). It must stay ASCII and may only import what GIMP's own Python provides.

Every operation takes (image, params) and returns a JSON-serializable dict.
"""

import base64
import difflib
import json
import os
import re
import traceback

import gi

gi.require_version("Gimp", "3.0")
gi.require_version("Gegl", "0.4")
gi.require_version("Babl", "0.1")
from gi.repository import Babl, Gegl, Gimp, Gio, GLib, GObject

RESULT_MARKER = "GIMP_RESULT:"
OPS = {}
# File types whose export procedure can embed the color profile.
PROFILE_EXPORTS = {".jpeg": "jpeg", ".jpg": "jpeg", ".png": "png", ".tif": "tiff", ".tiff": "tiff", ".webp": "webp"}


class OpError(Exception):
    """An expected failure: reported as a message, without a traceback."""


def op(image=True, writes=False):
    """Register an operation. image: needs an image. writes: changes it."""

    def register(func):
        OPS[func.__name__] = (func, image, writes)
        return func

    return register


# --- Images -----------------------------------------------------------------


def open_image(p):
    """Return (image, loaded): a file loaded for this call, or an open image."""
    if p.get("input_path"):
        image = Gimp.file_load(Gimp.RunMode.NONINTERACTIVE, Gio.File.new_for_path(p["input_path"]))
        if image is None:
            raise OpError(f"GIMP could not load {p['input_path']}: {Gimp.get_pdb().get_last_error()}")
        return image, True
    if p.get("image_id") is not None:
        if not Gimp.Image.id_is_valid(p["image_id"]):
            raise OpError(f"No open image has ID {p['image_id']}. Pass an image file path, or list the open images first.")
        return Gimp.Image.get_by_id(p["image_id"]), False
    images = Gimp.get_images()
    if not images:
        raise OpError("No image is open in GIMP. Pass an image file path, or open an image in GIMP and start the MCP Bridge.")
    if len(images) > 1:
        raise OpError(f"Several images are open, pass one of these image IDs: {[i.get_id() for i in images]}")
    return images[0], False


def write_file(image, path):
    """Gimp.file_save drops the color profile of these formats, so ask for it."""
    file = Gio.File.new_for_path(path)
    kind = PROFILE_EXPORTS.get(os.path.splitext(path)[1].lower())
    if kind is None or image.get_color_profile() is None:
        return Gimp.file_save(Gimp.RunMode.NONINTERACTIVE, image, file, None)
    procedure = Gimp.get_pdb().lookup_procedure(f"file-{kind}-export")
    config = procedure.create_config()
    for name, value in (("run-mode", Gimp.RunMode.NONINTERACTIVE), ("image", image), ("file", file), ("include-color-profile", True)):
        config.set_property(name, value)
    return procedure.run(config).index(0) == Gimp.PDBStatusType.SUCCESS


def save_image(image, path, loaded):
    """Save to path. An image the user has open is saved through a copy."""
    target = image if loaded else image.duplicate()
    try:
        if not path.lower().endswith(".xcf"):
            # Only XCF stores filters as editable effects.
            for layer in target.get_layers():
                if layer.get_filters():
                    layer.merge_filters()
        if not write_file(target, path):
            raise OpError(f"GIMP could not save {path}: {Gimp.get_pdb().get_last_error()}")
    finally:
        if target is not image:
            target.delete()


def check(done, what):
    """GIMP setters return False on failure instead of raising."""
    if not done:
        raise OpError(f"{what} failed: {Gimp.get_pdb().get_last_error()}")


def pick_layer(image, p):
    layers = image.get_layers()
    index = p.get("layer_index")
    if index is None:
        selected = image.get_selected_layers()
        if selected:
            return selected[0]
        index = 0
    if not 0 <= index < len(layers):
        raise OpError(f"Layer index {index} is out of range: the image has {len(layers)} layer(s)")
    return layers[index]


def parse_color(text):
    color = Gegl.Color.new(text)
    rgba = color.get_rgba()
    # GEGL answers unknown names with this translucent cyan instead of an error.
    if (rgba.red, rgba.green, rgba.blue) == (0.0, 1.0, 1.0) and abs(rgba.alpha - 0.67) < 0.001:
        raise OpError(f"Unknown color: {text}. Use #rrggbb.")
    return color


def color_hex(color):
    # get_rgba() returns linear values, #rrggbb is not linear.
    return "#" + bytes(color.get_bytes(Babl.format("R'G'B' u8")).get_data()).hex()


# --- Values -----------------------------------------------------------------


def to_json(value):
    if isinstance(value, GObject.GEnum):
        return value.value_nick
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    if isinstance(value, Gio.File):
        return value.get_path() or value.get_uri()
    if isinstance(value, Gegl.Color):
        return color_hex(value)
    if isinstance(value, Gimp.Parasite):
        return parasite_json(value)
    if isinstance(value, GLib.Bytes):
        return base64.b64encode(value.get_data()).decode("ascii")
    if isinstance(value, (Gimp.Unit, Gimp.Resource)):
        return value.get_name()
    if hasattr(value, "get_id"):
        name = value.get_name() if hasattr(value, "get_name") else None
        return {"type": value.__gtype__.name, "id": value.get_id(), "name": name}
    return str(value)


def parasite_json(parasite):
    data = bytes(b & 0xFF for b in parasite.get_data())
    try:
        text, encoding = data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        text, encoding = base64.b64encode(data).decode("ascii"), "base64"
    return {"name": parasite.get_name(), "data": text, "encoding": encoding, "size_bytes": len(data), "persistent": parasite.is_persistent()}


def by_id(cls, value):
    if isinstance(value, bool) or not isinstance(value, int) or not cls.id_is_valid(value):
        raise OpError(f"No {cls.__name__.lower()} has ID {value!r}")
    return cls.get_by_id(value)


def to_gimp(gtype, value):
    """Convert a JSON value to what a GObject property of this type expects."""
    if gtype.is_a(Gimp.Image.__gtype__):
        return by_id(Gimp.Image, value)
    if gtype.is_a(Gimp.Item.__gtype__):
        return by_id(Gimp.Item, value)
    if gtype.is_a(Gimp.DrawableFilter.__gtype__):
        return by_id(Gimp.DrawableFilter, value)
    if gtype.is_a(Gio.File.__gtype__):
        return Gio.File.new_for_path(value)
    if gtype.is_a(Gegl.Color.__gtype__):
        return parse_color(value)
    if gtype.is_a(Gimp.Unit.__gtype__):
        return find_unit(value)
    if gtype.is_a(Gimp.Resource.__gtype__):
        resource = gtype.pytype.get_by_name(value)
        if resource is None:
            raise OpError(f"No {gtype.name} named {value!r} (headless GIMP starts without fonts, brushes, gradients and palettes)")
        return resource
    if gtype.is_a(GObject.TYPE_ENUM) and isinstance(value, str):
        member = getattr(gtype.pytype, value.upper().replace("-", "_"), None)
        if member is None:
            raise OpError(f"{value!r} is not a {gtype.name} value")
        return member
    basic = (GObject.TYPE_BOOLEAN, GObject.TYPE_INT, GObject.TYPE_UINT, GObject.TYPE_DOUBLE, GObject.TYPE_STRING, GObject.TYPE_STRV)
    if gtype in basic or gtype.is_a(GObject.TYPE_ENUM):
        return value
    raise OpError(f"not_implemented: arguments of type {gtype.name} cannot be passed")


def find_unit(value):
    if isinstance(value, int):
        unit = Gimp.Unit.get_by_id(value)
        if unit is not None:
            return unit
    index = 0
    names = []
    while Gimp.Unit.get_by_id(index) is not None:
        unit = Gimp.Unit.get_by_id(index)
        if unit.get_name() == value:
            return unit
        names.append(f"{index}={unit.get_name()}")
        index += 1
    raise OpError(f"Unknown unit {value!r}. Units: {', '.join(names)}")


# --- PDB --------------------------------------------------------------------


@op(image=None, writes=True)
def pdb_call(image, p):
    pdb = Gimp.get_pdb()
    name = p["procedure"].replace("_", "-")
    if not pdb.procedure_exists(name):
        close = difflib.get_close_matches(name, pdb.query_procedures(*[""] * 8), 5)
        raise OpError(f"GIMP has no PDB procedure {name!r}. Similar names: {', '.join(close) or 'none'}")
    proc = pdb.lookup_procedure(name)
    config = proc.create_config()
    specs = [s for s in proc.get_arguments() if s.value_type.name != "GimpRunMode"]
    signature = ", ".join(f"{s.name} ({s.value_type.name})" for s in specs) or "none"
    if len(p["args"]) > len(specs):
        raise OpError(f"{name} takes {len(specs)} argument(s), got {len(p['args'])}. Arguments: {signature}")
    for spec, value in zip(specs, p["args"], strict=False):
        if isinstance(value, str) and value in ("$image", "$layer", "$layers"):
            if image is None:
                raise OpError(f"{value} needs an input file")
            value = {"$image": image.get_id(), "$layer": pick_layer(image, {}).get_id(), "$layers": [i.get_id() for i in image.get_layers()]}[value]
        if value is None:
            continue
        try:
            if spec.value_type.name == "GimpCoreObjectArray":
                config.set_core_object_array(spec.name, [by_id(Gimp.Item, v) for v in value])
            else:
                config.set_property(spec.name, to_gimp(spec.value_type, value))
        except (OpError, TypeError, ValueError) as exc:
            raise OpError(f"{name}, argument {spec.name}: {exc}. Arguments: {signature}") from exc
    values = proc.run(config)
    status = values.index(0)
    if status != Gimp.PDBStatusType.SUCCESS:
        detail = values.index(1) if values.length() > 1 else None
        raise OpError(f"{name}: {detail if isinstance(detail, str) else pdb.get_last_error()}. Arguments: {signature}")
    named = {}
    for i, spec in enumerate(proc.get_return_values(), start=1):
        if i < values.length():
            array = spec.value_type.name == "GimpCoreObjectArray"
            named[spec.name] = to_json(list(values.get_core_object_array(i)) if array else values.index(i))
    results = list(named.values())
    return {"procedure": name, "result": results[0] if len(results) == 1 else (results or None), "values": named}


# --- GEGL -------------------------------------------------------------------


@op(image=False)
def gegl_list(image, p):
    names = sorted(Gimp.DrawableFilter.operation_get_available())
    return {"operations": names, "count": len(names)}


@op(writes=True)
def gegl_apply(image, p):
    name = p["operation_name"]
    if ":" not in name:
        name = "gegl:" + name
    available = Gimp.DrawableFilter.operation_get_available()
    if name not in available:
        close = difflib.get_close_matches(name, available, 5)
        raise OpError(f"{name} is not available as a layer filter. Similar names: {', '.join(close) or 'none'}")
    layer = pick_layer(image, p)
    if name == "gegl:color-to-alpha" and not layer.has_alpha():
        check(layer.add_alpha(), "Adding an alpha channel")
    effect = Gimp.DrawableFilter.new(layer, name, name)
    config = effect.get_config()
    specs = {s.name: s for s in config.list_properties()}
    for key, value in p["settings"].items():
        spec = specs.get(key.replace("_", "-"))
        if spec is None:
            raise OpError(f"{name} has no setting {key!r}. Settings: {', '.join(specs) or 'none'}")
        try:
            config.set_property(spec.name, to_gimp(spec.value_type, value))
        except (TypeError, ValueError) as exc:
            raise OpError(f"{name}, setting {key}: {exc}") from exc
        # GIMP drops an invalid value with a warning and keeps the old one.
        now = config.get_property(spec.name)
        accepted = abs(now - value) < 1e-6 if isinstance(value, float) and isinstance(now, float) else now == value
        if isinstance(value, (bool, int, float, str)) and isinstance(now, (bool, int, float, str)) and not accepted:
            raise OpError(f"{name} does not accept {value!r} for {key}")
    layer.append_filter(effect)
    merge = p["merge"]
    if merge:
        layer.merge_filters()
    shown = {}
    if not merge:
        shown = {s: to_json(config.get_property(s)) for s in specs}
    return {"operation_name": name, "layer": layer.get_name(), "merged": merge, "settings": shown or p["settings"]}


# --- Color management -------------------------------------------------------


def profile_json(profile):
    if profile is None:
        return None
    return {"label": profile.get_label(), "description": profile.get_description(), "icc_size_bytes": len(profile.get_icc_profile())}


@op()
def profile_info(image, p):
    return {"profile": profile_json(image.get_color_profile()), "effective_profile": profile_json(image.get_effective_color_profile())}


@op(writes=True)
def assign_profile(image, p):
    check(image.set_color_profile_from_file(Gio.File.new_for_path(p["profile_path"])), "Assigning the profile")
    return {"profile": profile_json(image.get_color_profile())}


@op(writes=True)
def convert_profile(image, p):
    file = Gio.File.new_for_path(p["profile_path"])
    check(image.convert_color_profile_from_file(file, Gimp.ColorRenderingIntent.RELATIVE_COLORIMETRIC, True), "Converting to the profile")
    return {"profile": profile_json(image.get_color_profile())}


@op()
def get_simulation_profile(image, p):
    return {"simulation_profile": profile_json(image.get_simulation_profile())}


@op(writes=True)
def set_simulation_profile(image, p):
    check(image.set_simulation_profile_from_file(Gio.File.new_for_path(p["profile_path"])), "Setting the simulation profile")
    return {"simulation_profile": profile_json(image.get_simulation_profile())}


# --- Workspace --------------------------------------------------------------


def image_json(image):
    file = image.get_file()
    return {
        "id": image.get_id(),
        "name": image.get_name(),
        "path": file.get_path() if file else None,
        "width": image.get_width(),
        "height": image.get_height(),
        "layer_count": len(image.get_layers()),
    }


@op(image=False)
def list_images(image, p):
    items = [image_json(i) for i in Gimp.get_images()]
    return {"items": items, "count": len(items)}


@op()
def image_metadata(image, p):
    _ok, xres, yres = image.get_resolution()
    unit = image.get_unit()
    return {
        **image_json(image),
        "resolution_x": xres,
        "resolution_y": yres,
        "unit": unit.get_id(),
        "unit_name": unit.get_name(),
        "base_type": image.get_base_type().value_nick,
        "precision": image.get_precision().value_nick,
    }


@op(writes=True)
def set_resolution(image, p):
    check(image.set_resolution(p["xresolution"], p["yresolution"]), "Setting the resolution")
    _ok, xres, yres = image.get_resolution()
    return {"resolution_x": xres, "resolution_y": yres}


@op(writes=True)
def set_unit(image, p):
    check(image.set_unit(find_unit(p["unit"])), "Setting the unit")
    return {"unit": image.get_unit().get_id(), "unit_name": image.get_unit().get_name()}


@op()
def undo_group_start(image, p):
    check(image.undo_group_start(), "Starting the undo group")
    return {"image_id": image.get_id()}


@op()
def undo_group_end(image, p):
    check(image.undo_group_end(), "Ending the undo group")
    return {"image_id": image.get_id()}


@op()
def snapshot(image, p):
    """Write a flat PNG of the image, cropped and scaled, without touching it."""
    copy = image.duplicate()
    try:
        region = p.get("region")
        if region:
            x, y = max(region.get("x", 0), 0), max(region.get("y", 0), 0)
            width = min(region.get("width", 100), copy.get_width() - x)
            height = min(region.get("height", 100), copy.get_height() - y)
            if width <= 0 or height <= 0:
                raise OpError("The region is outside the image")
            check(copy.crop(width, height, x, y), "Cropping")
        limit = p.get("max_size")
        largest = max(copy.get_width(), copy.get_height())
        if limit and largest > limit:
            size = [max(1, round(side * limit / largest)) for side in (copy.get_width(), copy.get_height())]
            check(copy.scale(*size), "Scaling")
        save_image(copy, p["png_path"], True)
        return {"width": copy.get_width(), "height": copy.get_height()}
    finally:
        copy.delete()


# --- Channels ---------------------------------------------------------------


def channel_json(channel):
    return {
        "id": channel.get_id(),
        "name": channel.get_name(),
        "width": channel.get_width(),
        "height": channel.get_height(),
        "opacity": channel.get_opacity(),
        "visible": channel.get_visible(),
        "show_masked": channel.get_show_masked(),
        "color": color_hex(channel.get_color()),
    }


def pick_channel(image, p):
    channels = image.get_channels()
    for channel in channels:
        if p.get("channel_id") is not None:
            if channel.get_id() == p["channel_id"]:
                return channel
        elif channel.get_name() == p.get("channel_name"):
            return channel
    wanted = p["channel_id"] if p.get("channel_id") is not None else p.get("channel_name")
    raise OpError(f"Channel {wanted!r} not found. Channels: {[(c.get_id(), c.get_name()) for c in channels]}")


@op()
def channel_list(image, p):
    items = [channel_json(c) for c in image.get_channels()]
    return {"items": items, "count": len(items)}


@op()
def channel_info(image, p):
    return channel_json(pick_channel(image, p))


@op(writes=True)
def channel_create(image, p):
    size = (p["width"] or image.get_width(), p["height"] or image.get_height())
    channel = Gimp.Channel.new(image, p["channel_name"], *size, p["opacity"], parse_color(p["color"]))
    check(image.insert_channel(channel, None, 0), "Inserting the channel")
    return channel_json(channel)


@op(writes=True)
def channel_delete(image, p):
    channel = pick_channel(image, p)
    removed = {"id": channel.get_id(), "name": channel.get_name()}
    check(image.remove_channel(channel), "Removing the channel")
    return removed


@op(writes=True)
def channel_set_color(image, p):
    channel = pick_channel(image, p)
    check(channel.set_color(parse_color(p["color"])), "Setting the color")
    return channel_json(channel)


@op(writes=True)
def channel_set_opacity(image, p):
    channel = pick_channel(image, p)
    check(channel.set_opacity(p["opacity"]), "Setting the opacity")
    return channel_json(channel)


@op(writes=True)
def channel_set_show_masked(image, p):
    channel = pick_channel(image, p)
    check(channel.set_show_masked(p["show_masked"]), "Setting show_masked")
    return channel_json(channel)


@op(writes=True)
def channel_duplicate(image, p):
    channel = pick_channel(image, p).copy()
    check(image.insert_channel(channel, None, 0), "Inserting the channel")
    return channel_json(channel)


# --- Layers -----------------------------------------------------------------


def layer_json(layer, index):
    _ok, x, y = layer.get_offsets()
    return {
        "index": index,
        "name": layer.get_name(),
        "size": [layer.get_width(), layer.get_height()],
        "offset": [x, y],
        "opacity": layer.get_opacity(),
        "blend_mode": layer.get_mode().value_nick,
        "visible": layer.get_visible(),
        "locked": layer.get_lock_content(),
        "has_mask": layer.get_mask() is not None,
        "is_group": layer.is_group(),
        "filters": [f.get_operation_name() for f in layer.get_filters()],
    }


def layers_json(image):
    layers = [layer_json(layer, i) for i, layer in enumerate(image.get_layers())]
    return {"layer_count": len(layers), "layers": layers}


def layer_mode(name):
    member = getattr(Gimp.LayerMode, name.upper().replace("-", "_").replace(" ", "_"), None)
    if member is None:
        raise OpError(f"Unknown blend mode: {name}")
    return member


@op()
def layer_info(image, p):
    return layers_json(image)


@op(writes=True)
def layer_flatten(image, p):
    image.flatten()
    return layers_json(image)


@op(writes=True)
def layer_create(image, p):
    kind = {Gimp.ImageBaseType.RGB: "RGBA_IMAGE", Gimp.ImageBaseType.GRAY: "GRAYA_IMAGE"}.get(image.get_base_type(), "INDEXEDA_IMAGE")
    size = (p["width"] or image.get_width(), p["height"] or image.get_height())
    layer = Gimp.Layer.new(image, p["layer_name"] or "New Layer", *size, getattr(Gimp.ImageType, kind), p["opacity"], layer_mode(p["blend_mode"]))
    if p["fill_color"] in ("transparent", "foreground", "background"):
        layer.fill(getattr(Gimp.FillType, p["fill_color"].upper()))
    else:
        color = parse_color(p["fill_color"])
        Gimp.context_push()
        try:
            Gimp.context_set_foreground(color)
            layer.fill(Gimp.FillType.FOREGROUND)
        finally:
            Gimp.context_pop()
    check(image.insert_layer(layer, None, p["layer_index"]), "Inserting the layer")
    return layers_json(image)


@op(writes=True)
def layer_mask(image, p):
    layer = pick_layer(image, p)
    if not layer.has_alpha():
        layer.add_alpha()
    check(layer.add_mask(layer.create_mask(Gimp.AddMaskType.WHITE)), "Adding the mask")
    return layers_json(image)


@op(writes=True)
def layer_duplicate(image, p):
    layer = pick_layer(image, p)
    copy = layer.copy()
    check(image.insert_layer(copy, None, image.get_item_position(layer)), "Inserting the layer")
    if p.get("layer_name"):
        copy.set_name(p["layer_name"])
    return layers_json(image)


@op(writes=True)
def layer_delete(image, p):
    layer = pick_layer(image, p)
    if len(image.get_layers()) == 1:
        raise OpError("The image has only this layer")
    check(image.remove_layer(layer), "Removing the layer")
    return layers_json(image)


@op(writes=True)
def layer_merge_down(image, p):
    layer = pick_layer(image, p)
    if image.get_item_position(layer) == len(image.get_layers()) - 1:
        raise OpError("The bottom layer has nothing below it to merge with")
    if image.merge_down(layer, Gimp.MergeType.EXPAND_AS_NECESSARY) is None:
        raise OpError(f"Merging down failed: {Gimp.get_pdb().get_last_error()}")
    return layers_json(image)


@op(writes=True)
def layer_merge_visible(image, p):
    if image.merge_visible_layers(Gimp.MergeType.EXPAND_AS_NECESSARY) is None:
        raise OpError(f"Merging the visible layers failed: {Gimp.get_pdb().get_last_error()}")
    return layers_json(image)


@op(writes=True)
def layer_reorder(image, p):
    layer = pick_layer(image, p)
    if not 0 <= p["new_position"] < len(image.get_layers()):
        raise OpError(f"Position {p['new_position']} is out of range")
    check(image.reorder_item(layer, None, p["new_position"]), "Moving the layer")
    return layers_json(image)


@op(writes=True)
def layer_set(image, p):
    """Change the given properties and leave the others alone."""
    layer = pick_layer(image, p)
    if p.get("layer_name"):
        check(layer.set_name(p["layer_name"]), "Renaming the layer")
    if p.get("opacity") is not None:
        check(layer.set_opacity(p["opacity"]), "Setting the opacity")
    if p.get("blend_mode"):
        check(layer.set_mode(layer_mode(p["blend_mode"])), "Setting the blend mode")
    if p.get("visible") is not None:
        check(layer.set_visible(p["visible"]), "Setting the visibility")
    if p.get("locked") is not None:
        check(layer.set_lock_content(p["locked"]), "Locking the layer")
    return layers_json(image)


def find_font(name):
    if not Gimp.fonts_get_list(""):
        # The headless GIMP starts without fonts to save time.
        Gimp.fonts_refresh()
    exact = Gimp.Font.get_by_name(name)
    if exact is not None:
        return exact
    matches = Gimp.fonts_get_list("(?i)^" + re.escape(name))
    if not matches:
        raise OpError(f"GIMP has no font named {name!r}")
    return matches[0]


@op(writes=True)
def layer_add_text(image, p):
    """Add a text layer on top, shrunk when needed so that it fits the image width."""
    margin = p["margin"] if p.get("margin") is not None else round(image.get_height() * 0.03)
    room = image.get_width() - 2 * margin
    if room <= 0:
        raise OpError("The margin leaves no room for the text")
    size = p.get("font_size") or image.get_height() / 7
    pixels = Gimp.Unit.pixel()
    layer = Gimp.TextLayer.new(image, p["text"], find_font(p["font"]), size, pixels)
    if layer is None:
        raise OpError(f"GIMP could not create the text: {Gimp.get_pdb().get_last_error()}")
    check(image.insert_layer(layer, None, 0), "Inserting the text layer")
    if layer.get_width() > room:
        size = size * room / layer.get_width()
        check(layer.set_font_size(size, pixels), "Setting the font size")
    check(layer.set_color(parse_color(p["color"])), "Setting the text color")
    check(layer.set_justification(Gimp.TextJustification.CENTER), "Centering the text")
    if p.get("outline_width"):
        if not hasattr(layer, "set_outline"):
            raise OpError("Text outlines need GIMP 3.2")
        check(layer.set_outline(Gimp.TextOutline.STROKE_FILL), "Setting the outline")
        check(layer.set_outline_color(parse_color(p["outline_color"])), "Setting the outline color")
        check(layer.set_outline_width(p["outline_width"], pixels), "Setting the outline width")
    free = image.get_height() - layer.get_height()
    y = {"top": margin, "center": free // 2, "bottom": free - margin}[p["position"]]
    check(layer.set_offsets((image.get_width() - layer.get_width()) // 2, y), "Placing the text")
    return {**layers_json(image), "font": layer.get_font().get_name(), "font_size": round(size, 1)}


@op(writes=True)
def layer_remove_background(image, p):
    """Clear the area around the subject: what matches the color at the four corners and touches them."""
    layer = pick_layer(image, p)
    if not layer.has_alpha():
        check(layer.add_alpha(), "Adding an alpha channel")
    width, height = layer.get_width(), layer.get_height()
    _ok, left, top = layer.get_offsets()
    Gimp.context_push()
    try:
        Gimp.context_set_antialias(True)
        Gimp.context_set_feather(False)
        Gimp.context_set_sample_merged(False)
        Gimp.context_set_sample_transparent(True)
        Gimp.context_set_sample_threshold(p["threshold"] / 100)
        Gimp.Selection.none(image)
        for x, y in ((0, 0), (width - 1, 0), (0, height - 1), (width - 1, height - 1)):
            image.select_contiguous_color(Gimp.ChannelOps.ADD, layer, left + x, top + y)
        # Growing the selection eats the rim of background color around the subject.
        if p["shrink"]:
            Gimp.Selection.grow(image, p["shrink"])
        if p["feather"]:
            Gimp.Selection.feather(image, p["feather"])
        layer.edit_clear()
        Gimp.Selection.none(image)
    finally:
        Gimp.context_pop()
    _ok, mean, *_rest = layer.histogram(Gimp.HistogramChannel.ALPHA, 0.0, 1.0)
    return {**layers_json(image), "transparent_percent": round(100 - mean / 2.55, 1)}


# --- Paths ------------------------------------------------------------------


def path_json(path):
    return {"id": path.get_id(), "name": path.get_name(), "stroke_count": len(path.get_strokes()), "visible": path.get_visible()}


def paths_json(image):
    paths = [path_json(path) for path in image.get_paths()]
    return {"paths": paths, "path_count": len(paths)}


def pick_path(image, p):
    paths = image.get_paths()
    if p.get("path_name") is None and len(paths) == 1:
        return paths[0]
    for path in paths:
        if path.get_name() == p.get("path_name"):
            return path
    raise OpError(f"Path {p.get('path_name')!r} not found. Paths: {[path.get_name() for path in paths]}")


@op()
def path_list(image, p):
    return paths_json(image)


@op(writes=True)
def path_delete(image, p):
    check(image.remove_path(pick_path(image, p)), "Removing the path")
    return paths_json(image)


@op(writes=True)
def path_set_name(image, p):
    check(pick_path(image, p).set_name(p["new_name"]), "Renaming the path")
    return paths_json(image)


@op()
def path_points(image, p):
    path = pick_path(image, p)
    strokes = []
    for stroke_id in path.get_strokes():
        kind, points, closed = path.stroke_get_points(stroke_id)
        strokes.append({"type": kind.value_nick, "closed": closed, "control_points": [list(points[i : i + 2]) for i in range(0, len(points), 2)]})
    return {"path_name": path.get_name(), "strokes": strokes, "point_count": sum(len(s["control_points"]) for s in strokes)}


@op(writes=True)
def path_stroke(image, p):
    path = pick_path(image, p)
    if not path.get_strokes():
        raise OpError(f"Path {path.get_name()!r} is empty")
    layer = pick_layer(image, p)
    Gimp.context_push()
    try:
        # A line needs no brush, and headless GIMP starts without brushes.
        Gimp.context_set_stroke_method(Gimp.StrokeMethod.LINE)
        Gimp.context_set_line_width_unit(Gimp.Unit.pixel())
        Gimp.context_set_line_width(p["line_width"])
        Gimp.context_set_opacity(100.0)
        Gimp.context_set_paint_mode(Gimp.LayerMode.NORMAL)
        Gimp.context_set_foreground(parse_color(p["color"]))
        check(layer.edit_stroke_item(path), "Stroking the path")
    finally:
        Gimp.context_pop()
    return {"path_name": path.get_name(), "layer": layer.get_name()}


@op(writes=True)
def path_import_svg(image, p):
    done, paths = image.import_paths_from_file(Gio.File.new_for_path(p["svg_path"]), False, False)
    check(done, "Importing the SVG")
    return {"imported": [path.get_name() for path in paths], **paths_json(image)}


@op()
def path_export_svg(image, p):
    # Without a name, all paths are exported.
    path = pick_path(image, p) if p.get("path_name") is not None else None
    if not image.get_paths():
        raise OpError("The image has no paths")
    check(image.export_path_to_file(Gio.File.new_for_path(p["svg_path"]), path), "Exporting the SVG")
    return {"svg_path": p["svg_path"], "output_size_bytes": os.path.getsize(p["svg_path"])}


# --- Parasites --------------------------------------------------------------


def parasite_owner(image, p):
    return pick_layer(image, p) if p["on_drawable"] else image


def find_parasite(owner, name):
    parasite = owner.get_parasite(name)
    if parasite is None:
        raise OpError(f"Parasite {name!r} not found. Parasites: {list(owner.get_parasite_list())}")
    return parasite


@op()
def parasite_list(image, p):
    owner = parasite_owner(image, p)
    items = [parasite_json(owner.get_parasite(name)) for name in owner.get_parasite_list()]
    return {"parasites": [{k: v for k, v in i.items() if k in ("name", "size_bytes", "persistent")} for i in items], "parasite_count": len(items)}


@op()
def parasite_get(image, p):
    return parasite_json(find_parasite(parasite_owner(image, p), p["parasite_name"]))


@op(writes=True)
def parasite_attach(image, p):
    owner = parasite_owner(image, p)
    # The binding takes signed bytes.
    signed = [b - 256 if b > 127 else b for b in p["parasite_data"].encode("utf-8")]
    # Only persistent parasites are written to the XCF file.
    parasite = Gimp.Parasite.new(p["parasite_name"], Gimp.PARASITE_PERSISTENT, signed)
    check(owner.attach_parasite(parasite), "Attaching the parasite")
    return parasite_json(find_parasite(owner, p["parasite_name"]))


@op(writes=True)
def parasite_detach(image, p):
    owner = parasite_owner(image, p)
    find_parasite(owner, p["parasite_name"])
    check(owner.detach_parasite(p["parasite_name"]), "Detaching the parasite")
    return {"name": p["parasite_name"]}


# --- Animation --------------------------------------------------------------

# GIMP keeps animation delays in the layer names, such as "Frame 1 (100ms)".
DELAY = re.compile(r"\((\d+)\s*ms\)", re.I)


def frame_layers(image):
    """The first frame is the bottom layer."""
    return list(reversed(image.get_layers()))


def frame_delay(layer):
    found = DELAY.search(layer.get_name())
    return int(found.group(1)) if found else None


def set_layer_delay(layer, delay_ms):
    name, tag = layer.get_name(), f"({delay_ms}ms)"
    check(layer.set_name(DELAY.sub(tag, name, count=1) if DELAY.search(name) else f"{name} {tag}"), "Renaming the layer")


@op()
def layer_delays(image, p):
    return {"delays_ms": [frame_delay(layer) for layer in frame_layers(image)]}


@op()
def frame_list(image, p):
    frames = [{**layer_json(layer, i), "delay_ms": frame_delay(layer)} for i, layer in enumerate(frame_layers(image))]
    return {"frame_count": len(frames), "frames": frames}


@op(writes=True)
def frame_set_delay(image, p):
    layers, index = frame_layers(image), p.get("frame_index")
    if index is not None and not 0 <= index < len(layers):
        raise OpError(f"Frame index {index} is out of range: the animation has {len(layers)} frame(s)")
    for layer in layers if index is None else [layers[index]]:
        set_layer_delay(layer, p["delay_ms"])
    return {"frame_count": len(layers), **layer_delays(image, p)}


@op()
def frame_export_gif(image, p):
    """Export the layers as frames. The image is a loaded file, so it may be changed."""
    for layer in image.get_layers():
        # An indexed image cannot contain groups.
        if layer.is_group():
            layer.merge()
    layers = frame_layers(image)
    given = p.get("delays_ms") or []
    for i, layer in enumerate(layers):
        if frame_delay(layer) is None:
            known = given[i] if len(given) == len(layers) else None
            set_layer_delay(layer, p["default_delay_ms"] if known is None else round(known))
        if layer.get_filters():
            layer.merge_filters()
    if image.get_base_type() != Gimp.ImageBaseType.INDEXED:
        dither = Gimp.ConvertDitherType.FS if p["dither"] else Gimp.ConvertDitherType.NONE
        # One color is left for transparency.
        check(image.convert_indexed(dither, Gimp.ConvertPaletteType.GENERATE, 255, False, False, ""), "Reducing the colors")
    procedure = Gimp.get_pdb().lookup_procedure("file-gif-export")
    config = procedure.create_config()
    settings = {"run-mode": Gimp.RunMode.NONINTERACTIVE, "image": image, "file": Gio.File.new_for_path(p["output_path"])}
    settings |= {"as-animation": True, "loop": p["loop"], "number-of-repeats": p["repeats"]}
    for name, value in settings.items():
        config.set_property(name, value)
    if procedure.run(config).index(0) != Gimp.PDBStatusType.SUCCESS:
        raise OpError(f"GIMP could not save {p['output_path']}: {Gimp.get_pdb().get_last_error()}")
    size = os.path.getsize(p["output_path"])
    return {"frame_count": len(layers), **layer_delays(image, p), "output_path": p["output_path"], "output_size_bytes": size}


# --- Entry point ------------------------------------------------------------


def execute(name, p):
    func, needs_image, writes = OPS[name]
    image, loaded = None, False
    if needs_image or (needs_image is None and p.get("input_path")):
        image, loaded = open_image(p)
    grouped = writes and image is not None and not loaded
    try:
        if grouped:
            image.undo_group_start()
        try:
            result = func(image, p)
        finally:
            if grouped:
                image.undo_group_end()
        if writes and image is not None and p.get("output_path"):
            save_image(image, p["output_path"], loaded)
            result["output_path"] = p["output_path"]
            result["output_size_bytes"] = os.path.getsize(p["output_path"])
        if writes and not loaded:
            Gimp.displays_flush()
        return result
    finally:
        if loaded and image.is_valid():
            image.delete()


def run(name, p):
    try:
        payload = {"success": True, "result": execute(name, p)}
    except OpError as exc:
        payload = {"success": False, "error": str(exc)}
    except Exception:
        payload = {"success": False, "error": traceback.format_exc()}
    print(RESULT_MARKER + json.dumps(payload), flush=True)
