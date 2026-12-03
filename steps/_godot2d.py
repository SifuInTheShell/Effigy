"""Research 20's Godot export (SP1): a `rig2d.json` as a Godot 4 scene, a `Skeleton2D` of `Bone2D`s, a `Sprite2D`
per slot on its bone (an `AtlasTexture` on the atlas page), an `AnimationPlayer` with every clip. Godot is y down:
a place (x, y) is (x, -y), a rotation r degrees is -r radians, a scale the same. Every clip is baked at FPS from the
reference sampler (`_rig2d`), so the scene moves as the sampler, the preview and the Spine export do (Godot's
Bezier tracks set handles per key, Spine's per segment: baking keeps the targets alike; research 20 §6.2). Draw
order: each slot's `z_index` is its place in the slot list. Blend: additive and multiply by a CanvasItemMaterial;
Godot has no screen mode, so screen draws additive (the README says so)."""

import math

from steps import _rig2d

FPS = 30
BLEND_MODE = {"additive": 1, "screen": 1, "multiply": 3}  # CanvasItemMaterial.BlendMode: ADD 1, MUL 3


def _n(v: float) -> str:
    """A float as Godot's text resources take it: fixed point, no exponent."""
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _v2(x: float, y: float) -> str:
    return f"Vector2({_n(x)}, {_n(y)})"


def _color(c: list[float]) -> str:
    return f"Color({', '.join(_n(v) for v in c)})"


def _path(rig: dict, bone: str) -> str:
    """A bone's node path under the scene's root: Skeleton2D/root/.../bone."""
    parent = {b["name"]: b.get("parent") for b in rig["bones"]}
    chain = [bone]
    while parent[chain[-1]]:
        chain.append(parent[chain[-1]])
    return "Skeleton2D/" + "/".join(reversed(chain))


def _rest(x: float, y: float, r: float, sx: float, sy: float) -> str:
    """Bone2D's rest pose, Transform2D(x axis, y axis, origin), in Godot's y-down frame."""
    a = -math.radians(r)
    return f"Transform2D({', '.join(_n(v) for v in (math.cos(a) * sx, math.sin(a) * sx, -math.sin(a) * sy, math.cos(a) * sy, x, -y))})"


def _track(i: int, path: str, times: list[float], values: list[str]) -> list[str]:
    n = len(times)
    return [
        f'tracks/{i}/type = "value"',
        f"tracks/{i}/imported = false",
        f"tracks/{i}/enabled = true",
        f'tracks/{i}/path = NodePath("{path}")',
        f"tracks/{i}/interp = 1",
        f"tracks/{i}/loop_wrap = true",
        f"tracks/{i}/keys = {{",
        f'"times": PackedFloat32Array({", ".join(_n(t) for t in times)}),',
        f'"transitions": PackedFloat32Array({", ".join(["1"] * n)}),',
        '"update": 0,',
        f'"values": [{", ".join(values)}]',
        "}",
    ]


def scene(rig: dict, name: str, page: str, rects: dict[str, tuple[int, int, int, int]]) -> str:
    """The `.tscn` of `rig`, its pictures on the atlas page `page` at `rects` (image path → x, y, w, h)."""
    images = sorted({a["image"] for atts in rig.get("attachments", {}).values() for a in atts.values()})
    blends = sorted({s.get("blend", "normal") for s in rig["slots"]} & BLEND_MODE.keys())
    animations = list(rig.get("animations", {}))
    lines = [f"[gd_scene load_steps={2 + len(images) + len(blends) + len(animations) + bool(animations)} format=3]", ""]
    lines += [f'[ext_resource type="Texture2D" path="{page}" id="1_page"]', ""]
    tex = {}
    for k, image in enumerate(images):
        tex[image] = f"AtlasTexture_{k}"
        x, y, w, h = rects[image]
        lines += [f'[sub_resource type="AtlasTexture" id="{tex[image]}"]', 'atlas = ExtResource("1_page")']
        lines += [f"region = Rect2({x}, {y}, {w}, {h})", ""]
    for blend in blends:
        lines += [f'[sub_resource type="CanvasItemMaterial" id="Material_{blend}"]', f"blend_mode = {BLEND_MODE[blend]}", ""]
    for clip in animations:
        lines += _animation(rig, clip)
    if animations:
        lines += ['[sub_resource type="AnimationLibrary" id="AnimationLibrary_1"]', "_data = {"]
        lines += [",\n".join(f'&"{a}": SubResource("Animation_{a}")' for a in animations), "}", ""]
    lines += [f'[node name="{name}" type="Node2D"]', "", '[node name="Skeleton2D" type="Skeleton2D" parent="."]', ""]
    for b in rig["bones"]:
        x, y, r = b.get("x", 0.0), b.get("y", 0.0), b.get("rotation", 0.0)
        sx, sy = b.get("scale_x", 1.0), b.get("scale_y", 1.0)
        parent = _path(rig, b["parent"]) if b.get("parent") else "Skeleton2D"
        lines += [f'[node name="{b["name"]}" type="Bone2D" parent="{parent}"]', f"position = {_v2(x, -y)}"]
        lines += [f"rotation = {_n(-math.radians(r))}", f"scale = {_v2(sx, sy)}", f"rest = {_rest(x, y, r, sx, sy)}", ""]
    for z, s in enumerate(rig["slots"]):
        a = rig.get("attachments", {}).get(s["name"], {}).get(s.get("attachment") or "")
        lines += [f'[node name="{s["name"]}" type="Sprite2D" parent="{_path(rig, s["bone"])}"]', f"z_index = {z}"]
        if s.get("blend", "normal") in BLEND_MODE:
            lines.append(f'material = SubResource("Material_{s["blend"]}")')
        if (color := s.get("color", [1.0, 1.0, 1.0, 1.0])) != [1.0, 1.0, 1.0, 1.0]:
            lines.append(f"modulate = {_color(color)}")
        if a:
            lines += [f'texture = SubResource("{tex[a["image"]]}")', f"position = {_v2(a.get('x', 0), -a.get('y', 0))}"]
            if a.get("rotation"):
                lines.append(f"rotation = {_n(-math.radians(a['rotation']))}")
        lines.append("")
    if animations:
        first = next((a for a in animations if rig["animations"][a].get("loop")), animations[0])
        lines += ['[node name="AnimationPlayer" type="AnimationPlayer" parent="."]', "libraries = {"]
        lines += ['&"": SubResource("AnimationLibrary_1")', "}", f'autoplay = &"{first}"', ""]
    return "\n".join(lines)


def _animation(rig: dict, name: str) -> list[str]:
    """One clip as an Animation sub-resource: per animated bone property and slot colour a value track, the
    sampler's value every 1/FPS s from 0 to the duration."""
    an = rig["animations"][name]
    n = max(1, round(an["duration"] * FPS))
    times = [min(an["duration"], k / FPS) for k in range(n + 1)]
    poses = [_rig2d.local_pose(rig, name, t) for t in times]
    lines = [f'[sub_resource type="Animation" id="Animation_{name}"]', f'resource_name = "{name}"']
    lines += [f"length = {_n(an['duration'])}", f"loop_mode = {1 if an.get('loop') else 0}"]
    i = 0
    for bone, timelines in an.get("bones", {}).items():
        path = _path(rig, bone)
        if "translate" in timelines:
            lines += _track(i, f"{path}:position", times, [_v2(p[bone][0], -p[bone][1]) for p in poses])
            i += 1
        if "rotate" in timelines:
            lines += _track(i, f"{path}:rotation", times, [_n(-math.radians(p[bone][2])) for p in poses])
            i += 1
        if "scale" in timelines:
            lines += _track(i, f"{path}:scale", times, [_v2(p[bone][3], p[bone][4]) for p in poses])
            i += 1
    slots = {s["name"]: s for s in rig["slots"]}
    for slot in an.get("slots", {}):
        path = f"{_path(rig, slots[slot]['bone'])}/{slot}:modulate"
        colours = [_color(_rig2d.slot_color(rig, name, slots[slot], t)) for t in times]
        lines += _track(i, path, times, colours)
        i += 1
    return [*lines, ""]
