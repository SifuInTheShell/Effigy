"""The 2D exports' files (research 15 §5.8, M53): a sprite sheet + its Aseprite json-array data → Godot 4's
`SpriteFrames` resource and an `AnimatedSprite2D` scene, Unreal Paper2D's sprite-sheet json, and the 2D checklist;
the collision outline traced from the frames (research 21's 2D-2). Text writers only: no engine is called here (the
engine checks are in docs/bench/engine-import.md)."""

import json
import re
from collections import Counter

import numpy as np
from PIL import Image


def _tags(data: dict) -> list[tuple[str, int, int, bool]]:
    """(name, first, last, loops) per animation: the sheet's tags, or one "default" over every frame. A tag
    marked to play once (Aseprite's `repeat` "1") does not loop."""
    n = len(data["frames"])
    tags = [t for t in data["meta"].get("frameTags", []) if 0 <= t["from"] <= t["to"] < n]
    if not tags:
        return [("default", 0, n - 1, True)]
    return [(t["name"], t["from"], t["to"], str(t.get("repeat", "0")) != "1") for t in tags]


def feet_row(sheet: Image.Image, data: dict) -> int:
    """The lowest opaque row over every frame, from the cell's top: where the figure stands (a jump's frames are
    higher, never lower)."""
    a = np.asarray(sheet.convert("RGBA"))[..., 3]
    low = 0
    for f in data["frames"]:
        r = f["frame"]
        cell = a[r["y"] : r["y"] + r["h"], r["x"] : r["x"] + r["w"]]
        rows = np.flatnonzero(cell.max(1) > 0)
        if len(rows):
            low = max(low, int(rows[-1]))
    return low


def godot_sprite_frames(data: dict, sheet_file: str | list[str]) -> str:
    """A Godot 4 `SpriteFrames` .tres: one AtlasTexture per frame on the sheet (a path beside the .tres), one
    animation per tag. Its speed is the most common frame's fps; a longer frame keeps its time as a relative
    `duration` (Aseprite's per-frame milliseconds, as Godot's own Aseprite importers map them). Research 21's
    2D-3, an atlas of a set: `sheet_file` its pages, a frame's `page` the one it is on, and a trimmed frame's
    `margin` [x, y, w, h] (where its region sat in the full frame, the size it lost) puts it back in place."""
    frames = data["frames"]
    pages = [sheet_file] if isinstance(sheet_file, str) else sheet_file
    texture = '[ext_resource type="Texture2D" path="{}" id="{}_sheet"]'
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={len(frames) + len(pages) + 1} format=3]',
        "",
        *(texture.format(f, k + 1) for k, f in enumerate(pages)),
        "",
    ]
    for i, f in enumerate(frames):
        r = f["frame"]
        lines += [
            f'[sub_resource type="AtlasTexture" id="AtlasTexture_{i}"]',
            f'atlas = ExtResource("{f.get("page", 0) + 1}_sheet")',
            f"region = Rect2({r['x']}, {r['y']}, {r['w']}, {r['h']})",
            *([f"margin = Rect2({', '.join(map(str, f['margin']))})"] if "margin" in f else []),
            "",
        ]
    anims = []
    for name, a, b, loops in _tags(data):
        ms = [max(1, int(frames[k]["duration"])) for k in range(a, b + 1)]
        base = Counter(ms).most_common(1)[0][0]
        fps = 1000 / base
        fps = round(fps) if abs(fps - round(fps)) < 0.1 else fps  # 83 ms is 12 fps, not 12.05
        entries = ",\n".join(
            f'{{\n"duration": {ms[k - a] / base:.4g},\n"texture": SubResource("AtlasTexture_{k}")\n}}'
            for k in range(a, b + 1)
        )
        anims.append(
            f'{{\n"frames": [{entries}],\n"loop": {"true" if loops else "false"},\n'
            f'"name": &"{_gd(name)}",\n"speed": {fps:.4g}\n}}'
        )
    lines += ["[resource]", f"animations = [{', '.join(anims)}]", ""]
    return "\n".join(lines)


def collision_polygon(sheet: Image.Image, data: dict, tolerance: float = 1.0) -> list[tuple]:
    """Research 21's 2D-2: the outline of what any frame covers (alpha over half: every pose inside it), in the
    cell's pixels from its top left through the boundary pixels' middles, simplified to `tolerance` pixels
    (Douglas-Peucker). The largest island only; [] when nothing is opaque. ponytail: one shape for the sprite,
    per-frame hitboxes when a game needs them."""
    import cv2

    a = np.asarray(sheet.convert("RGBA"))[..., 3] > 127
    frames = [f["frame"] for f in data["frames"]]
    union = np.zeros((max(r["h"] for r in frames), max(r["w"] for r in frames)), np.uint8)
    for r in frames:
        union[: r["h"], : r["w"]] |= a[r["y"] : r["y"] + r["h"], r["x"] : r["x"] + r["w"]]
    contours, _ = cv2.findContours(union, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if not contours:
        return []
    poly = cv2.approxPolyDP(max(contours, key=cv2.contourArea), tolerance, True)[:, 0]
    return [(x + 0.5, y + 0.5) for x, y in poly.tolist()] if len(poly) >= 3 else []


def godot_scene(node: str, frames_file: str, data: dict, feet: int, polygon=()) -> str:
    """An `AnimatedSprite2D` scene: nearest filtering, the first animation playing, and the figure standing on the
    node's origin (its feet at y 0, its middle at x 0), so placing it in a level puts it on the ground. With a
    `polygon` (`collision_polygon`) the root is a `StaticBody2D` holding the sprite and a `CollisionPolygon2D` of
    that outline in the same frame: the game changes the body's type (Area2D, CharacterBody2D) as it needs."""
    first = _tags(data)[0][0]
    w = data["frames"][0]["frame"]["w"]
    ox, oy = -(w // 2), -(feet + 1)
    head = [
        "[gd_scene load_steps=2 format=3]",
        "",
        f'[ext_resource type="SpriteFrames" path="{frames_file}" id="1_frames"]',
        "",
    ]
    sprite = [
        "texture_filter = 1",
        'sprite_frames = ExtResource("1_frames")',
        f'animation = &"{_gd(first)}"',
        f'autoplay = "{_gd(first)}"',
        "centered = false",
        f"offset = Vector2({ox}, {oy})",
        "",
    ]
    if not polygon:
        return "\n".join([*head, f'[node name="{_node(node)}" type="AnimatedSprite2D"]', *sprite])
    points = ", ".join(f"{x + ox:g}, {y + oy:g}" for x, y in polygon)
    return "\n".join(
        [
            *head,
            f'[node name="{_node(node)}" type="StaticBody2D"]',
            "",
            '[node name="Sprite" type="AnimatedSprite2D" parent="."]',
            *sprite,
            '[node name="Collision" type="CollisionPolygon2D" parent="."]',
            f"polygon = PackedVector2Array({points})",
            "",
        ]
    )


def paper2d(data: dict, sheet_file: str) -> str:
    """Unreal Paper2D's sprite sheet (TexturePacker's json-hash, `.paper2dsprites`): one sprite per frame, named
    `<animation>_<NN>` so Paper2D's Create Flipbooks groups them, the pivot at the feet (bottom centre)."""
    names = {}
    for name, a, b, _ in _tags(data):
        for k in range(a, b + 1):
            names.setdefault(k, f"{re.sub(r'[^A-Za-z0-9_]+', '_', name)}_{k - a:02d}")
    out = {}
    for k, f in enumerate(data["frames"]):
        r = f["frame"]
        out[names.get(k, f"frame_{k:03d}")] = {
            "frame": {"x": r["x"], "y": r["y"], "w": r["w"], "h": r["h"]},
            "rotated": False,
            "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": r["w"], "h": r["h"]},
            "sourceSize": {"w": r["w"], "h": r["h"]},
            "pivot": {"x": 0.5, "y": 1.0},
        }
    meta = data["meta"]
    return json.dumps(
        {
            "frames": out,
            "meta": {
                "app": "https://github.com/SifuInTheShell/Effigy",
                "version": "1.0",
                "image": sheet_file,
                "format": "RGBA8888",
                "size": meta.get("size", {}),
                "scale": "1",
            },
        },
        indent=1,
    )


def godot_tileset(tile_file: str, w: int, h: int) -> str:
    """A Godot 4 `TileSet` .tres holding a seamless tile (M54) as its one atlas tile: a TileMapLayer paints with
    it. ponytail: one tile per TileSet; several tiles in one atlas when a stage needs them."""
    return "\n".join(
        [
            '[gd_resource type="TileSet" load_steps=3 format=3]',
            "",
            f'[ext_resource type="Texture2D" path="{tile_file}" id="1_tile"]',
            "",
            '[sub_resource type="TileSetAtlasSource" id="TileSetAtlasSource_0"]',
            'texture = ExtResource("1_tile")',
            f"texture_region_size = Vector2i({w}, {h})",
            "0:0/0 = 0",
            "",
            "[resource]",
            f"tile_size = Vector2i({w}, {h})",
            'sources/0 = SubResource("TileSetAtlasSource_0")',
            "",
        ]
    )


TERRAIN_COLOURS = (
    "Color(0.25, 0.6, 0.25, 1)",
    "Color(0.6, 0.4, 0.2, 1)",
)  # how Godot's editor marks them
CORNER_BITS = ("top_left_corner", "top_right_corner", "bottom_left_corner", "bottom_right_corner")


def godot_terrain_tileset(
    file: str, size: int, names: list[str], tiles: list[dict], empty: bool
) -> str:
    """Research 21's 2D-5: a Godot 4 `TileSet` .tres whose terrain set 0 is in Match Corners mode (1) with two
    terrains, every tile of the 4 x 4 atlas `file` carrying its four corner bits (0 the first terrain, 1 the
    second) and as its own terrain the one most of its corners have. `empty`: the second terrain is nothing (an edge
    against the background): its corners are left unset (-1), as Godot leaves an empty side."""
    lines = [
        '[gd_resource type="TileSet" load_steps=3 format=3]',
        "",
        f'[ext_resource type="Texture2D" path="{file}" id="1_tiles"]',
        "",
        '[sub_resource type="TileSetAtlasSource" id="TileSetAtlasSource_0"]',
        'texture = ExtResource("1_tiles")',
        f"texture_region_size = Vector2i({size}, {size})",
    ]
    for t in tiles:
        at, corners = f"{t['x']}:{t['y']}/0", t["corners"]
        own = int(sum(corners) > 2) if not empty else 0
        lines += [f"{at} = 0", f"{at}/terrain_set = 0", f"{at}/terrain = {own}"]
        for name, bit in zip(CORNER_BITS, corners, strict=True):
            lines.append(f"{at}/terrains_peering_bit/{name} = {-1 if empty and bit else bit}")
    lines += ["", "[resource]", f"tile_size = Vector2i({size}, {size})", "terrain_set_0/mode = 1"]
    for k, name in enumerate(names[:1] if empty else names):
        lines += [
            f'terrain_set_0/terrain_{k}/name = "{_gd(name)}"',
            f"terrain_set_0/terrain_{k}/color = {TERRAIN_COLOURS[k]}",
        ]
    return "\n".join([*lines, 'sources/0 = SubResource("TileSetAtlasSource_0")', ""])


GODOT_TERRAIN_README = """{name}: a terrain tileset for Godot 4 (Effigy's godot-2d export)

Copy this folder into your project and drop {name}_terrain.tscn into a scene. Select its Map layer and paint with
two tiles of {name}.tres: the top-left one is {first}, the bottom-right one {second}. The Tiles layer, half a tile up
and left, draws every tile from the four Map cells around its corner (a dual grid,
{name}_dual_grid.gd; an unpainted cell counts as {second}), so wherever {first} meets {second} the matching one of the 16 transition tiles appears. It
redraws as you paint, in the editor and when your game changes Map's cells; Map hides itself when the game runs.

{name}.tres also carries terrain set 0 (Match Corners) for Godot's own terrain painter, but that painter fills cell
by cell and can leave a corner that doesn't match its neighbour: the dual grid can't.
{name}.png is the 4 x 4 atlas of {size} px tiles; tileset.json lists each tile's corners for other tools.
"""

# Research 21's 2D-5, as the laptop's check asked (2026-12-06): Godot's terrain painter fills cell by cell and
# leaves mismatched corners with a 16-tile corner set; a dual grid can't. Tile i's corners are bits 1, 2, 4, 8
# (top left, top right, bottom left, bottom right), its place (i % 4, i // 4); the second terrain or nothing is 1.
GODOT_DUAL_GRID = """@tool
extends TileMapLayer
## Effigy's dual grid: paint the map layer with the top-left tile (the first terrain) and the bottom-right one
## (the second); this layer, half a tile up and left, draws each tile from the four map cells around its corner.

@export var map: TileMapLayer:
\tset(value):
\t\tif map and map.changed.is_connected(_queue):
\t\t\tmap.changed.disconnect(_queue)
\t\tmap = value
\t\tif map:
\t\t\tmap.changed.connect(_queue)
\t\t_queue()

var _queued := false


func _ready() -> void:
\tif map and not Engine.is_editor_hint():
\t\tmap.hide()
\t_queue()


func _queue() -> void:
\tif not _queued:
\t\t_queued = true
\t\t_draw_tiles.call_deferred()


func _draw_tiles() -> void:
\t_queued = false
\tif not map or not map.tile_set:
\t\treturn
\ttile_set = map.tile_set
\tposition = map.position - Vector2(tile_set.tile_size) / 2
\tclear()
\tvar corners := {}
\tfor cell in map.get_used_cells():
\t\tfor step in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(0, 1), Vector2i(1, 1)]:
\t\t\tcorners[cell + step] = true
\tfor at: Vector2i in corners:
\t\tvar i := 0
\t\tfor k in 4:
\t\t\tif map.get_cell_atlas_coords(at + Vector2i((k & 1) - 1, (k >> 1) - 1)) != Vector2i.ZERO:
\t\t\t\ti |= 1 << k
\t\tset_cell(at, 0, Vector2i(i & 3, i >> 2))
"""


def godot_dual_grid_scene(name: str) -> str:
    """The dual grid's scene: a Map layer to paint on and a Tiles layer running GODOT_DUAL_GRID over it."""
    return "\n".join(
        [
            "[gd_scene load_steps=3 format=3]",
            "",
            f'[ext_resource type="TileSet" path="{name}.tres" id="1_set"]',
            f'[ext_resource type="Script" path="{name}_dual_grid.gd" id="2_grid"]',
            "",
            f'[node name="{_gd(name)}" type="Node2D"]',
            "",
            '[node name="Map" type="TileMapLayer" parent="."]',
            'tile_set = ExtResource("1_set")',
            "",
            '[node name="Tiles" type="TileMapLayer" parent="." node_paths=PackedStringArray("map")]',
            'script = ExtResource("2_grid")',
            'map = NodePath("../Map")',
            "",
        ]
    )


AXIS_STRETCH = {
    "stretch": 0,
    "tile": 1,
    "tile_fit": 2,
}  # NinePatchRect's and StyleBoxTexture's AxisStretchMode
SIDES = ("left", "top", "right", "bottom")


def godot_nine_patch(node: str, file: str, data: dict) -> str:
    """Research 21's 2D-7: a Godot 4 scene whose root is a `NinePatchRect` drawing `file` (steps/nineslice.py's
    panel) by its margins at the panel's own size; pixel art filters by Nearest."""
    w, h = data["size"]
    mode = AXIS_STRETCH[data["stretch"]]
    lines = [
        "[gd_scene load_steps=2 format=3]",
        "",
        f'[ext_resource type="Texture2D" path="{file}" id="1_panel"]',
        "",
        f'[node name="{_node(node)}" type="NinePatchRect"]',
        f"offset_right = {w}.0",
        f"offset_bottom = {h}.0",
        *(["texture_filter = 1"] if data.get("pixel_art") else []),
        'texture = ExtResource("1_panel")',
        *(f"patch_margin_{s} = {data['margins'][s]}" for s in SIDES),
        f"axis_stretch_horizontal = {mode}",
        f"axis_stretch_vertical = {mode}",
        "",
    ]
    return "\n".join(lines)


def godot_style_box(file: str, data: dict) -> str:
    """Research 21's 2D-7: a Godot 4 `StyleBoxTexture` .tres of the panel `file` by its margins: a Button's,
    a PanelContainer's or a Theme's style (its content sits inside the margins)."""
    mode = AXIS_STRETCH[data["stretch"]]
    lines = [
        '[gd_resource type="StyleBoxTexture" load_steps=2 format=3]',
        "",
        f'[ext_resource type="Texture2D" path="{file}" id="1_panel"]',
        "",
        "[resource]",
        'texture = ExtResource("1_panel")',
        *(f"texture_margin_{s} = {data['margins'][s]}.0" for s in SIDES),
        f"axis_stretch_horizontal = {mode}",
        f"axis_stretch_vertical = {mode}",
        "",
    ]
    return "\n".join(lines)


GODOT_NINESLICE_README = """{name}: a nine-slice UI panel for Godot 4 (Effigy's godot-2d export)

Copy this folder into your project. {name}.tscn is a NinePatchRect: instance it and resize it, the corners stay as
they are and the edges and middle {fill}. For a Button, a PanelContainer or a Theme, use {name}_style.tres as the
style (a Button's theme override Styles > normal, hover, pressed; a PanelContainer's Styles > panel): its content
sits inside the margins. Margins (px): left {left}, top {top}, right {right}, bottom {bottom}; the panel is never
drawn smaller than {least_w} x {least_h}. {name}.png is the {w} x {h} panel on its own.
"""

UNREAL_NINESLICE_README = """{name}: a nine-slice UI panel for Unreal's UMG (Effigy's unreal-2d export)

Import {name}.png (Texture Group UI, Compression UserInterface2D; Filter Nearest for pixel art). In a widget's Image
or Border, set the brush's Image to it, Draw As to Box, and Margin to left {u_left}, top {u_top}, right {u_right},
bottom {u_bottom} (UMG's margins are fractions of the texture). The corners stay as they are and the edges and
middle stretch. {name}.nineslice.json holds the margins in pixels and as fractions for other tools.
"""


def godot_parallax(node: str, layers: list[dict]) -> str:
    """A Godot 4.3+ scene of parallax layers (M55): one `Parallax2D` per layer, far to near, each moving at its
    `scroll_scale` of the camera across and with it up and down (a jump never opens a gap under a far layer), holding a
    `Sprite2D` with the layer's picture from its top left."""
    lines = [f"[gd_scene load_steps={len(layers) + 1} format=3]", ""]
    for k, d in enumerate(layers):
        lines.append(f'[ext_resource type="Texture2D" path="{d["file"]}" id="{k + 1}_layer"]')
    lines += ["", f'[node name="{_node(node)}" type="Node2D"]', ""]
    for k, d in enumerate(layers):
        lines += [
            f'[node name="Layer{k}" type="Parallax2D" parent="."]',
            f"scroll_scale = Vector2({d['scroll_scale']:g}, 1)",
            "",
            f'[node name="Sprite2D" type="Sprite2D" parent="Layer{k}"]',
            f'texture = ExtResource("{k + 1}_layer")',
            "centered = false",
            "",
        ]
    return "\n".join(lines)


GODOT_LAYERS_README = """{name}: parallax layers for Godot 4.3+ (Effigy's godot-2d export)

Copy this folder into your project and add parallax.tscn to your level, behind everything else. Each layer is a
Parallax2D that follows the active Camera2D at its own speed, far to near: {speeds}. The pictures are {w} x {h} px:
scale the scene's root to your game's view (a 360 px high view: {fit}).
"""

UNREAL_LAYERS_README = """{name}: parallax layers for Unreal's Paper2D (Effigy's unreal-2d export)

Import the layer pictures, far to near: {files}. Make a sprite of each, place them one behind the other, and move
each with the camera at its speed: {speeds} (1 moves with the camera's view, 0.05 stays nearly still).
"""


PIXEL_SETTINGS = """For crisp pixels, set in Project Settings (or project.godot):

[display]
window/size/viewport_width=640
window/size/viewport_height=360
window/size/window_width_override=1280
window/size/window_height_override=720
window/stretch/mode="viewport"
window/stretch/aspect="keep"
window/stretch/scale_mode="integer"

[rendering]
textures/canvas_textures/default_texture_filter=0
2d/snap/snap_2d_transforms_to_pixel=true
"""

GODOT_README = (
    """{name}: a sprite sheet for Godot 4 (Effigy's godot-2d export)

Copy this folder into your project. {name}.tscn is an AnimatedSprite2D standing on its origin (its feet at y 0):
drop it into a scene, or use {name}.tres (SpriteFrames) on your own AnimatedSprite2D. The animations: {anims}.

"""
    + PIXEL_SETTINGS
    + """
The scene already filters its texture by Nearest; the settings above do it for everything and scale the game by
whole numbers. sheet.json is the same sheet in Aseprite's json-array form, for other tools.
"""
)

GODOT_TILE_README = """{name}: a seamless {w} x {h} tile for Godot 4 (Effigy's godot-2d export)

Copy this folder into your project. Add a TileMapLayer, set its Tile Set to {name}.tres, pick the tile in the
TileMap panel and paint: the tile repeats with no visible edge. {name}.png is the tile on its own.
"""

# a pixel-art tile's README goes on with the pixel-perfect settings; a smooth one's does not need them
GODOT_PIXEL_TILE = (
    "\n"
    + PIXEL_SETTINGS
    + """
They filter every texture by Nearest (the tile's too) and scale the game by whole numbers.
"""
)

UNREAL_TILE_README = """{name}: a seamless {w} x {h} tile for Unreal's Paper2D (Effigy's unreal-2d export)

Enable the Paper2D plugin and import {name}.png. For crisp pixels set its Texture Group to 2D Pixels (unfiltered)
and Compression to UserInterface2D. Right-click it, Sprite Actions, Create Tile Set (tile size {w} x {h}), then
Create Tile Map from the tile set and paint: the tile repeats with no visible edge.
"""

# research 20 SP1: a rig's exports
SPINE_README = """{name}: a skeletal 2D asset for Spine 4.2 (Effigy's spine export)

{name}.json is the skeleton in Spine's JSON format (4.2), {name}.atlas and its page(s) the packed parts (straight
alpha, not premultiplied: set your runtime's premultipliedAlpha off, or tick "Premultiply alpha" when you pack
again in Spine). Your game's Spine runtime loads the two. In the Spine editor: Spine, Import Data, choose
{name}.json (the images/ folder beside it holds the parts), then tune the clips and export as you do. The clips:
{clips}. Spine keeps no loop flag in the data: play idle looping, the others once.
"""

GODOT_SKELETON_README = """{name}: a skeletal 2D asset for Godot 4 (Effigy's godot-skeleton2d export)

Copy this folder into your project and add {name}.tscn to a scene: a Skeleton2D whose Bone2Ds carry the parts
(Sprite2Ds on the atlas page), and an AnimationPlayer with the clips: {clips} (the looping one plays on its own).
Each clip is baked at 30 frames a second from Effigy's own sampler, so it moves as the preview and the Spine export
do. Godot has no screen blend: a screen slot draws additive.
"""

# research 20 SP4: what a rig's README adds when its clips carry events (sound cues), or a clip made to play beside
# another (rays, pulse)
SPINE_EVENTS = """
Events (sound cues): {events}. Each is a Spine event in the skeleton and on its clip's event timeline: listen with
your runtime's AnimationState listener (event(...)) and play the sound named after it.
"""

GODOT_EVENTS = """
Events (sound cues): {events}. The root's script declares a signal rig_event(name); each clip's method track
emits it at the cue's time: connect {name}'s rig_event to your sound player and play the sound named after it.
"""

SPINE_BESIDE = """
To play {beside} beside another clip, set it on track 1 while win or idle plays on track 0.
"""

GODOT_BESIDE = """
To play {beside} beside another clip: an AnimationPlayer plays one clip at a time, and each clip sets everything
the clips move (so switching clips never leaves a part lit). Make the effect on its own (New asset, A win effect)
and place its scene behind or over the symbol, with its own AnimationPlayer.
"""

# research 21's 2D-2: what a README adds when the export traced a collision outline
GODOT_COLLISION = """
{name}.tscn's root is a StaticBody2D holding the sprite and a CollisionPolygon2D traced from it ({n} points): it
collides as placed. Change the body's type (Area2D, CharacterBody2D) as your game needs, or delete the Collision
node. Export again with collision off for a sprite without it.
"""

UNREAL_COLLISION = """
{name}.collision.json is the sprite's outline as a polygon ({n} points, pixels from the pivot at the bottom centre,
y down) for your own collision; Paper2D can also make one from the texture's alpha in the sprite's collision
settings.
"""

UNREAL_README = """{name}: a sprite sheet for Unreal's Paper2D (Effigy's unreal-2d export)

Enable the Paper2D plugin, then import {name}.paper2dsprites (with {name}.png beside it): Unreal makes a Sprite
Sheet, the texture and one sprite per frame, named <animation>_<frame>, pivot at the feet. Select the sprites of
one animation and choose Create Flipbook. The animations: {anims}; play them at {fps} frames per second.
For crisp pixels set the texture's Texture Group to 2D Pixels (unfiltered) and Compression to UserInterface2D.
"""


def readme(template: str, name: str, data: dict) -> str:
    tags = _tags(data)
    fps = round(1000 / max(1, int(data["frames"][0]["duration"])))
    return template.format(name=name, anims=", ".join(t[0] for t in tags), fps=fps)


def _gd(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _node(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]+", "_", s).strip("_") or "Sprite"


def checklist(sheet: Image.Image, data: dict, palette_max: int = 32) -> dict:
    """The 2D checklist (§3.2): uniform cells, a hard alpha, the colours, stray pixels, the sheet's size, the
    animations. pass | warn | fail with its number, as the mesh checklist."""
    a = np.asarray(sheet.convert("RGBA"))
    frames = data["frames"]
    sizes = {(f["frame"]["w"], f["frame"]["h"]) for f in frames}
    alpha = a[..., 3]
    soft = int(((alpha > 0) & (alpha < 255)).sum())
    opaque = a[alpha > 0][:, :3]
    colors = len(np.unique(opaque, axis=0)) if len(opaque) else 0
    stray = 0
    for f in frames:  # an opaque pixel with no opaque neighbour (4-connected): a speck
        r = f["frame"]
        m = alpha[r["y"] : r["y"] + r["h"], r["x"] : r["x"] + r["w"]] > 0
        p = np.pad(m, 1)
        alone = m & ~(p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:])
        stray += int(alone.sum())
    h, w = alpha.shape
    bad_tags = [
        t.get("name")
        for t in data["meta"].get("frameTags", [])
        if not 0 <= t["from"] <= t["to"] < len(frames)
    ]
    items = {
        "uniform_cells": ("pass" if len(sizes) == 1 else "fail", len(sizes)),
        "hard_alpha": ("pass" if soft == 0 else "warn", soft),
        "palette": ("pass" if colors <= palette_max else "warn", colors),
        "stray_pixels": ("pass" if stray == 0 else "warn", stray),
        "sheet_size": ("pass" if max(w, h) <= 4096 else "warn", f"{w} × {h}"),
        "animations": ("pass" if not bad_tags else "fail", len(_tags(data))),
    }
    return {name: {"status": s, "value": v} for name, (s, v) in items.items()}
