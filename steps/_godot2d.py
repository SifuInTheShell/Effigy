"""Research 20's Godot export (SP1): a `rig2d.json` as a Godot 4 scene, a `Skeleton2D` of `Bone2D`s, a `Sprite2D`
per slot on its bone (an `AtlasTexture` on the atlas page), an `AnimationPlayer` with every clip. Godot is y down:
a place (x, y) is (x, -y), a rotation r degrees is -r radians, a scale the same. Every clip is baked at FPS from the
reference sampler (`_rig2d`), so the scene moves as the sampler, the preview and the Spine export do (Godot's
Bezier tracks set handles per key, Spine's per segment: baking keeps the targets alike; research 20 §6.2). Draw
order: each slot's `z_index` is its place in the slot list. Blend: additive and multiply by a CanvasItemMaterial;
Godot has no screen mode, so screen draws additive (the README says so). A clipping slot (SP2's shine) is a
`Polygon2D` masking its children (`clip_children` 1: only clip); the slots it clips are drawn under it, each
placed from its own bone by a `RemoteTransform2D` (Godot clips by the node tree, Spine by the draw order). Events
(SP4): a method track per clip calling the root's `emit_signal("rig_event", name)`; the root carries a built-in
script declaring that signal, so a game connects to it for its sounds. A sequence (SP4's part 2): the Sprite2D's
`texture` on a discrete track in every clip, keyed where the frame changes (every 1 / fps s), each frame an
AtlasTexture."""

import math

from steps import _rig2d

FPS = 30
BLEND_MODE = {
    "additive": 1,
    "screen": 1,
    "multiply": 3,
}  # CanvasItemMaterial.BlendMode: ADD 1, MUL 3
EVENTS_SCRIPT = "extends Node2D\\n\\n## Effigy: the clips' events (sound cues)\\nsignal rig_event(name: StringName)\\n"


def _n(v: float) -> str:
    """A float as Godot's text resources take it: fixed point, no exponent."""
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _f(v: float) -> str:
    """A float that stays one: a rotation track's keys take the first key's type, and `0` would make every key an
    int (whole radians; found by the Godot harness, SP4)."""
    s = _n(v)
    return s if "." in s else f"{s}.0"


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


def _clipped(rig: dict) -> dict[str, str]:
    """Every slot a clipping slot masks (the slots after it through its end) → that clipping slot."""
    out, clip, end = {}, None, None
    for s in rig["slots"]:
        if clip:
            out[s["name"]] = clip
            clip = None if s["name"] == end else clip
            continue
        a = rig.get("attachments", {}).get(s["name"], {}).get(s.get("attachment") or "", {})
        if a.get("type") == "clipping":
            clip, end = s["name"], a["end"]
    return out


def _slot_path(rig: dict, slot: str, clipped: dict[str, str]) -> str:
    """A slot's node path: under its bone, or under the clipping slot that masks it."""
    bone = {s["name"]: s["bone"] for s in rig["slots"]}
    host = clipped.get(slot)
    return f"{_path(rig, bone[host])}/{host}/{slot}" if host else f"{_path(rig, bone[slot])}/{slot}"


def _relative(src: str, dst: str) -> str:
    """The NodePath from the node at `src` to the node at `dst` (both from the scene's root)."""
    a, b = src.split("/"), dst.split("/")
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return "/".join([".."] * (len(a) - k) + b[k:])


def _rest(x: float, y: float, r: float, sx: float, sy: float) -> str:
    """Bone2D's rest pose, Transform2D(x axis, y axis, origin), in Godot's y-down frame."""
    a = -math.radians(r)
    return f"Transform2D({', '.join(_n(v) for v in (math.cos(a) * sx, math.sin(a) * sx, -math.sin(a) * sy, math.cos(a) * sy, x, -y))})"


def _track(i: int, path: str, times: list[float], values: list[str], update: int = 0) -> list[str]:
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
        f'"update": {update},',
        f'"values": [{", ".join(values)}]',
        "}",
    ]


def scene(
    rig: dict, name: str, pages: list[str], rects: dict[str, tuple[int, int, int, int, int]]
) -> str:
    """The `.tscn` of `rig`, its pictures on the atlas `pages` at `rects` (image path → page, x, y, w, h)."""
    images = _rig2d.images(rig)
    blends = sorted({s.get("blend", "normal") for s in rig["slots"]} & BLEND_MODE.keys())
    animations = list(rig.get("animations", {}))
    events = any(rig["animations"][a].get("events") for a in animations)
    steps = 1 + len(pages) + len(images) + len(blends) + len(animations) + bool(animations) + events
    lines = [f"[gd_scene load_steps={steps} format=3]", ""]
    lines += [
        f'[ext_resource type="Texture2D" path="{f}" id="{k + 1}_page"]' for k, f in enumerate(pages)
    ] + [""]
    if events:
        lines += [
            '[sub_resource type="GDScript" id="GDScript_events"]',
            f'script/source = "{EVENTS_SCRIPT}"',
            "",
        ]
    tex = {}
    for k, image in enumerate(images):
        tex[image] = f"AtlasTexture_{k}"
        page, x, y, w, h = rects[image]
        lines += [
            f'[sub_resource type="AtlasTexture" id="{tex[image]}"]',
            f'atlas = ExtResource("{page + 1}_page")',
        ]
        lines += [f"region = Rect2({x}, {y}, {w}, {h})", ""]
    for blend in blends:
        lines += [
            f'[sub_resource type="CanvasItemMaterial" id="Material_{blend}"]',
            f"blend_mode = {BLEND_MODE[blend]}",
            "",
        ]
    for clip in animations:
        lines += _animation(rig, clip, tex)
    if animations:
        lines += ['[sub_resource type="AnimationLibrary" id="AnimationLibrary_1"]', "_data = {"]
        lines += [",\n".join(f'&"{a}": SubResource("Animation_{a}")' for a in animations), "}", ""]
    lines += [f'[node name="{name}" type="Node2D"]'] + (
        ['script = SubResource("GDScript_events")'] if events else []
    )
    lines += ["", '[node name="Skeleton2D" type="Skeleton2D" parent="."]', ""]
    for b in rig["bones"]:
        x, y, r = b.get("x", 0.0), b.get("y", 0.0), b.get("rotation", 0.0)
        sx, sy = b.get("scale_x", 1.0), b.get("scale_y", 1.0)
        parent = _path(rig, b["parent"]) if b.get("parent") else "Skeleton2D"
        lines += [
            f'[node name="{b["name"]}" type="Bone2D" parent="{parent}"]',
            f"position = {_v2(x, -y)}",
        ]
        lines += [
            f"rotation = {_n(-math.radians(r))}",
            f"scale = {_v2(sx, sy)}",
            f"rest = {_rest(x, y, r, sx, sy)}",
            "",
        ]
    clipped = _clipped(rig)
    for z, s in enumerate(rig["slots"]):
        a = rig.get("attachments", {}).get(s["name"], {}).get(s.get("attachment") or "")
        bone = _path(rig, s["bone"])
        if a and a.get("type") == "clipping":
            corners = ", ".join(f"{_n(x)}, {_n(-y)}" for x, y in a["vertices"])
            lines += [
                f'[node name="{s["name"]}" type="Polygon2D" parent="{bone}"]',
                f"z_index = {z}",
                "clip_children = 1",
            ]
            lines += [f"polygon = PackedVector2Array({corners})", ""]
            continue
        here = _slot_path(rig, s["name"], clipped)
        lines.append(f'[node name="{s["name"]}" type="Sprite2D" parent="{here.rsplit("/", 1)[0]}"]')
        if s["name"] not in clipped:  # a clipped one draws at its mask's z
            lines.append(f"z_index = {z}")
        if s.get("blend", "normal") in BLEND_MODE:
            lines.append(f'material = SubResource("Material_{s["blend"]}")')
        if (color := s.get("color", [1.0, 1.0, 1.0, 1.0])) != [1.0, 1.0, 1.0, 1.0]:
            lines.append(f"modulate = {_color(color)}")
        place = [f"position = {_v2(a.get('x', 0), -a.get('y', 0))}"] if a else []
        place += (
            [f"rotation = {_n(-math.radians(a['rotation']))}"] if a and a.get("rotation") else []
        )
        if a:
            lines.append(f'texture = SubResource("{tex[a["image"]]}")')
        if s["name"] in clipped:  # its bone places it from where it is in the tree
            lines += [
                "",
                f'[node name="{s["name"]}_place" type="RemoteTransform2D" parent="{bone}"]',
                *place,
            ]
            lines.append(
                f'remote_path = NodePath("{_relative(f"{bone}/{s['name']}_place", here)}")'
            )
        else:
            lines += place
        lines.append("")
    if animations:
        first = next((a for a in animations if rig["animations"][a].get("loop")), animations[0])
        lines += [
            '[node name="AnimationPlayer" type="AnimationPlayer" parent="."]',
            "libraries = {",
        ]
        lines += ['&"": SubResource("AnimationLibrary_1")', "}", f'autoplay = &"{first}"', ""]
    return "\n".join(lines)


def _animation(rig: dict, name: str, tex: dict[str, str]) -> list[str]:
    """One clip as an Animation sub-resource: per animated bone property and slot colour a value track, the
    sampler's value every 1/FPS s from 0 to the duration; per sequence a discrete `texture` track (`tex`: image →
    its AtlasTexture's id)."""
    an = rig["animations"][name]
    n = max(1, round(an["duration"] * FPS))
    times = [min(an["duration"], k / FPS) for k in range(n + 1)]
    poses = [_rig2d.local_pose(rig, name, t) for t in times]
    lines = [f'[sub_resource type="Animation" id="Animation_{name}"]', f'resource_name = "{name}"']
    lines += [f"length = {_n(an['duration'])}", f"loop_mode = {1 if an.get('loop') else 0}"]
    # every property any clip animates, so a clip sets what the one before moved (Godot keeps it, Spine resets it to
    # the setup pose): baked where this clip moves it, one key of the setup value where it does not
    every = rig["animations"].values()
    i = 0
    for bone in dict.fromkeys(b for a in every for b in a.get("bones", {})):
        mine = an.get("bones", {}).get(bone, {})
        path = _path(rig, bone)
        for timeline in [
            t
            for t in ("translate", "rotate", "scale")
            if any(t in a.get("bones", {}).get(bone, {}) for a in every)
        ]:
            at, ps = (times, poses) if timeline in mine else ([0.0], poses[:1])
            if timeline == "translate":
                lines += _track(
                    i, f"{path}:position", at, [_v2(p[bone][0], -p[bone][1]) for p in ps]
                )
            elif timeline == "rotate":
                lines += _track(
                    i, f"{path}:rotation", at, [_f(-math.radians(p[bone][2])) for p in ps]
                )
            else:
                lines += _track(i, f"{path}:scale", at, [_v2(p[bone][3], p[bone][4]) for p in ps])
            i += 1
    slots, clipped = {s["name"]: s for s in rig["slots"]}, _clipped(rig)
    for slot in dict.fromkeys(s for a in every for s in a.get("slots", {})):
        at = times if slot in an.get("slots", {}) else [0.0]
        colours = [_color(_rig2d.slot_color(rig, name, slots[slot], t)) for t in at]
        lines += _track(i, f"{_slot_path(rig, slot, clipped)}:modulate", at, colours)
        i += 1
    for slot in rig[
        "slots"
    ]:  # a sequence: its frame from each change on (every 1 / fps s), held (discrete)
        a = rig.get("attachments", {}).get(slot["name"], {}).get(slot.get("attachment") or "", {})
        if seq := a.get("sequence"):
            steps = [k / seq["fps"] for k in range(int(an["duration"] * seq["fps"] + 0.0001) + 1)]
            values = [f'SubResource("{tex[_rig2d.image_at(a, name, t)]}")' for t in steps]
            lines += _track(
                i, f"{_slot_path(rig, slot['name'], clipped)}:texture", steps, values, update=1
            )
            i += 1
    if events := an.get("events"):  # the root's signal, called at each event's time
        calls = [
            f'{{\n"args": [&"rig_event", &"{e["name"]}"],\n"method": &"emit_signal"\n}}'
            for e in events
        ]
        lines += [
            f'tracks/{i}/type = "method"',
            f"tracks/{i}/imported = false",
            f"tracks/{i}/enabled = true",
            f'tracks/{i}/path = NodePath(".")',
            f"tracks/{i}/interp = 1",
            f"tracks/{i}/loop_wrap = true",
            f"tracks/{i}/keys = {{",
            f'"times": PackedFloat32Array({", ".join(_n(e["time"]) for e in events)}),',
            f'"transitions": PackedFloat32Array({", ".join(["1"] * len(events))}),',
            f'"values": [{", ".join(calls)}]',
            "}",
        ]
    return [*lines, ""]
