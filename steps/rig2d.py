"""A 2D skeletal rig with its clips from a picture (research 20 SP1; research 21's Animate stage, 2026-12-03).

op run on a version with a picture (`image`, or `key` one of its `image_<k>`: a cut-out, pixel art, an upload) →
rig2d.json (`steps/_rig2d.py`'s model), parts/body.png (and parts/shine.png with the `shine` clip), preview.webp
(every clip once, 15 fps), report.json.
params: {kind: "symbol", parts: "whole", size: 256 (px, the longer side; 0 keeps the picture's; pixel art scales by
whole numbers, nearest), template: single | pivot-bottom | pendulum | stack (SP2: the anchor at the symbol's
middle, its bottom (it stands and squashes there) or its top (it hangs and sways); a stack's pieces, the parts
between fully clear columns (the letters of a word, a row of cards), each stand on their own bone at their bottom
and play every clip one after another), clips: ["idle", "land", "win"] (names
from `_clips2d.BUILDERS`, or {"name", "intensity", "duration", "loop"}), intensity: 0.5 (0-1, the default of every
clip), key, tag, seed, particle}. A symbol: one root bone at its anchor, a slot `body` with the picture trimmed to what is opaque, and
an additive slot `glow` with the same picture, clear in the setup pose, that the wins' flashes light. The `shine`
clip (SP2) adds a slot `clip` (a clipping polygon: the picture's outline, the largest island) and, on a bone
`shine`, an additive slot `shine` (a soft upright band leaning `_clips2d.SHINE_TILT` degrees, clear in the setup
pose) that sweeps across inside it.

kind background (SP3), on a `layers` version (M55's parallax layers): the root at the picture's bottom left, a
bone and slot `layer_<i>` per layer far to near, each over-scaled by its largest `ambient` drift so a sway never
shows its edge; `meta.scroll_scales` keeps the layers' scroll scales for an engine's own parallax. Clips:
`ambient` (8 s, a looping camera sway); the size and template are the picture's own (params ignored). ponytail:
`sway` (meshes and weights) and `flicker` (a light layer) are SP3's next part; the layers are not trimmed.

Win effects (SP4): the `rays` clip adds a bone and additive slot `rays` behind everything (a procedural picture of
`_clips2d.RAYS` soft rays, clear in the setup pose); `burst` adds `_clips2d.PARTICLES` bones and slots
`particle_<i>` in front (one picture: `particle` coin or star, drawn here; their flights from `seed`). kind effect
(no input, or any): an effect on its own, a root and the `rays` and `burst` parts (and `sparkle`'s), `size` its
box. Every clip's events (sound cues) are in the report.

Sequences (SP4's part 2): `sparkle` adds `_clips2d.SPARKLES` bones and additive slots `sparkle_<i>` at seeded places
on the body (an effect's: round its middle), each a sequence of one twinkle's frames (parts/sparkle_<NN>.png, drawn
here) starting at its own frame. On a version with a sprite sheet of frames (pixelize's, sprites', the pixel
editor's), the body and its glow are a sequence of `tag`'s frames (param `tag`; default the first tag, or every
frame; parts/body_<NN>.png, at most 100), at the sheet's speed, looping (pingpong when the tag says so): a flame
or a spinning coin drawn as frames, the clips moving it. The report's `budget` counts bones, slots, pictures,
clipping corners and atlas pages against the kind's `BUDGET`. ponytail: the pictures are smooth, also on pixel art;
a sequence's shine outline is its first frame's; the frames of a tag share one fps (the first frame's).

The exports: `export` profiles `spine` and `godot-skeleton2d`; `clips2d` changes the clips of a rig without
making it again.
"""

import json
import math
import re
from pathlib import Path

from PIL import Image

from steps import _clips2d, _rig2d
from steps._common import StepError, main, progress

KINDS, PARTS = ("symbol", "background", "effect"), ("whole",)
PARTICLE_KINDS = ("coin", "star")
PIXEL_STEPS = ("pixelize", "sprites")
PREVIEW_FPS, PREVIEW_MOST = 15, 150  # frames: a preview of every clip once, at most 10 s


def _params(params: dict) -> dict:
    kind = params.get("kind", "symbol")
    first = {"background": ["ambient"], "effect": ["rays", "burst"]}.get(
        kind, ["idle", "land", "win"]
    )
    p = {
        "kind": "symbol",
        "parts": "whole",
        "size": 256,
        "intensity": 0.5,
        "template": "single",
        "seed": 0,
    }
    p = p | {"clips": first, "particle": "coin"} | params
    names = {"background": _clips2d.BACKGROUND, "effect": _clips2d.EFFECT}.get(
        kind, _clips2d.BUILDERS
    )
    clips = [c if isinstance(c, dict) else {"name": c} for c in p["clips"]]
    ok = (
        p["kind"] in KINDS
        and p["parts"] in PARTS
        and p["template"] in _clips2d.TEMPLATES
        and isinstance(p["size"], int)
        and (p["size"] == 0 or 16 <= p["size"] <= 2048)
        and 0 <= float(p["intensity"]) <= 1
        and isinstance(p["seed"], int)
        and p["particle"] in PARTICLE_KINDS
        and (p.get("tag") is None or isinstance(p["tag"], str))
        and clips
        and all(c.get("name") in names for c in clips)
        and len({c["name"] for c in clips}) == len(clips)
        and all(
            0 <= float(c.get("intensity", 0)) <= 1 and 0 <= float(c.get("duration") or 0) <= 30
            for c in clips
        )
    )
    if not ok:
        raise StepError("bad_params", f"bad rig2d params: {params} (clips from {sorted(names)})")
    return p | {"clips": clips}


def _picture(in_dir: Path, key: str | None) -> tuple[Image.Image, bool, str]:
    """(the picture, whether it is pixel art, the input version's name)."""
    meta = json.loads((in_dir / "meta.json").read_text(encoding="utf-8"))
    outs = meta.get("outputs", {})
    key = key or "image"
    if not re.fullmatch(r"image(_\d+)?", key) or key not in outs:
        raise StepError(
            "missing_input",
            f"{meta['version']} has no picture {key!r} (a sheet of frames: pick one)",
        )
    return (
        Image.open(in_dir / outs[key]).convert("RGBA"),
        meta.get("step") in PIXEL_STEPS,
        meta["version"],
    )


def _frames(
    in_dir: Path, tag: str | None
) -> tuple[list[Image.Image], float, str, bool, str] | None:
    """A frame animation's (frames, fps, mode, pixel art, version): `tag`'s frames (or the first tag's, or all) of a
    version's sprite sheet; fps from the first frame's duration, mode pingpong when the tag says so, else loop.
    None when the version has no sheet of two frames or more (a picture, then)."""
    from steps import _sheet

    meta = json.loads((in_dir / "meta.json").read_text(encoding="utf-8"))
    outs = meta.get("outputs", {})
    if not ("sheet" in outs and "data" in outs):
        return None
    data = json.loads((in_dir / outs["data"]).read_text(encoding="utf-8"))
    tags = data["meta"].get("frameTags", [])
    found = (
        next((t for t in tags if t["name"] == tag), None) if tag else (tags[0] if tags else None)
    )
    if tag and not found:
        raise StepError("bad_params", f"tag: one of {[t['name'] for t in tags]}")
    lo, hi = (found["from"], found["to"]) if found else (0, len(data["frames"]) - 1)
    if hi <= lo:
        return None
    if hi - lo >= 100:
        raise StepError("bad_params", "at most 100 frames in a sequence: pick a tag")
    frames = _sheet.unpack(Image.open(in_dir / outs["sheet"]).convert("RGBA"), data)[lo : hi + 1]
    fps = round(1000 / max(1, data["frames"][lo]["duration"]), 3)
    mode = "pingpong" if found and found.get("direction") == "pingpong" else "loop"
    return [im for _, im in frames], fps, mode, meta.get("step") in PIXEL_STEPS, meta["version"]


def build(
    picture, pixel: bool, p: dict, source: str, fps: float = 12, mode: str = "loop"
) -> tuple[dict, dict[str, Image.Image]]:
    """(the rig, its parts' pictures by path): research 20 SP1's symbol; `picture` one, or a frame animation's
    frames (SP4's part 2: the body and its glow a sequence of them at `fps`, `mode`), cut to what any is opaque in."""
    frames = picture if isinstance(picture, list) else [picture]
    boxes = [f.getchannel("A").getbbox() or (0, 0, f.width, f.height) for f in frames]
    box = (
        min(b[0] for b in boxes),
        min(b[1] for b in boxes),
        max(b[2] for b in boxes),
        max(b[3] for b in boxes),
    )
    parts = [f.crop(box) for f in frames]
    if p["size"]:
        part = parts[0]
        if pixel:  # whole numbers only: a pixel stays square
            f = max(1, p["size"] // max(part.size))
            size, how = (part.width * f, part.height * f), Image.Resampling.NEAREST
        else:
            f = p["size"] / max(part.size)
            size, how = (
                (max(1, round(part.width * f)), max(1, round(part.height * f))),
                Image.Resampling.LANCZOS,
            )
        parts = [part.resize(size, how) for part in parts]
    part = parts[0]
    w, h = part.size
    if p["template"] == "stack":
        if len(parts) > 1:
            raise StepError("bad_params", "a stack is made from one picture, not frames")
        return _stack(part, pixel, p, source)
    # the picture's middle from the anchor: at it, above it (stands on it), below it (hangs from it)
    y = {"single": 0, "pivot-bottom": h / 2, "pendulum": -h / 2}[p["template"]]
    names = (
        ["parts/body.png"]
        if len(parts) == 1
        else [f"parts/body_{i:02d}.png" for i in range(len(parts))]
    )
    region = {"type": "region", "image": names[0], "width": w, "height": h, "x": 0, "y": y}
    if len(parts) > 1:
        region["sequence"] = {"frames": names, "fps": fps, "mode": mode, "start": 0}
    rig = {
        "rig2d": 1,
        "size": [w, h],
        "bones": [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}],
        "slots": [
            {
                "name": "body",
                "bone": "root",
                "attachment": "body",
                "blend": "normal",
                "color": [1.0, 1.0, 1.0, 1.0],
            },
            {
                "name": "glow",
                "bone": "root",
                "attachment": "glow",
                "blend": "additive",
                "color": [1.0, 1.0, 1.0, 0.0],
            },
        ],
        "attachments": {"body": {"body": dict(region)}, "glow": {"glow": dict(region)}},
        "animations": {},
        "meta": {
            "kind": p["kind"],
            "template": p["template"],
            "source": source,
            "pixel_art": pixel,
        },
    }
    pictures = dict(zip(names, parts, strict=True))
    return animate(rig, p, pictures), pictures


def pieces(part: Image.Image) -> list[tuple[int, int, int, int]]:
    """A stack's pieces: the boxes (left, top, right, bottom) of the runs of columns between fully clear ones, a
    run narrower than a fiftieth of the picture joined to the one before (a speck, a serif's tip)."""
    import numpy as np

    a = np.asarray(part.getchannel("A")) > 8
    filled = a.any(0)
    runs, start = [], None
    for x, on in enumerate([*filled, False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            if runs and x - start < max(2, part.width / 50):
                runs[-1] = (runs[-1][0], x)
            else:
                runs.append((start, x))
            start = None
    boxes = []
    for x0, x1 in runs or [(0, part.width)]:
        rows = np.flatnonzero(a[:, x0:x1].any(1))
        boxes.append(
            (
                x0,
                int(rows[0]) if len(rows) else 0,
                x1,
                int(rows[-1]) + 1 if len(rows) else part.height,
            )
        )
    return boxes


def _stack(
    part: Image.Image, pixel: bool, p: dict, source: str
) -> tuple[dict, dict[str, Image.Image]]:
    """A stack's rig: the root at the picture's bottom middle, each piece on a bone `piece_<i>` at its own bottom
    middle with its slots `body_<i>` and (additive, clear) `glow_<i>`."""
    w, h = part.size
    bones = [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}]
    bodies, glows, attachments, pictures = [], [], {}, {}
    for i, (x0, y0, x1, y1) in enumerate(pieces(part)):
        image = f"parts/body_{i}.png"
        pictures[image] = part.crop((x0, y0, x1, y1))
        x, y = (
            round((x0 + x1) / 2 - w / 2, 2),
            h - y1,
        )  # its bottom middle, y up from the picture's bottom
        bones.append(
            {"name": f"piece_{i}", "parent": "root", "length": 0, "x": x, "y": y, "rotation": 0}
        )
        region = {
            "type": "region",
            "image": image,
            "width": x1 - x0,
            "height": y1 - y0,
            "x": 0,
            "y": (y1 - y0) / 2,
        }
        white, clear = [1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 0.0]
        bodies.append(
            {
                "name": f"body_{i}",
                "bone": f"piece_{i}",
                "attachment": "body",
                "blend": "normal",
                "color": white,
            }
        )
        glows.append(
            {
                "name": f"glow_{i}",
                "bone": f"piece_{i}",
                "attachment": "glow",
                "blend": "additive",
                "color": clear,
            }
        )
        attachments[f"body_{i}"], attachments[f"glow_{i}"] = (
            {"body": dict(region)},
            {"glow": dict(region)},
        )
    rig = {
        "rig2d": 1,
        "size": [w, h],
        "bones": bones,
        "slots": bodies + glows,
        "attachments": attachments,
        "animations": {},
        "meta": {
            "kind": p["kind"],
            "template": "stack",
            "source": source,
            "pixel_art": pixel,
            "pieces": len(bodies),
        },
    }
    return animate(rig, p, pictures), pictures


def _layers(in_dir: Path) -> tuple[list[dict], dict[str, Image.Image], str]:
    """A layers version's layers (layers.json: far to near), their pictures, the version's name."""
    meta = json.loads((in_dir / "meta.json").read_text(encoding="utf-8"))
    if "layers" not in meta.get("outputs", {}):
        raise StepError(
            "missing_input", f"{meta['version']}: a background rig takes a layers version (M55)"
        )
    layers = json.loads((in_dir / meta["outputs"]["layers"]).read_text(encoding="utf-8"))
    pictures = {d["file"]: Image.open(in_dir / d["file"]).convert("RGBA") for d in layers}
    return layers, pictures, meta["version"]


def background(
    layers: list[dict], pictures: dict[str, Image.Image], p: dict, source: str
) -> tuple[dict, dict]:
    """SP3's background rig (the module's docstring) and its parts' pictures by path."""
    w, h = pictures[layers[0]["file"]].size
    bones = [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}]
    slots, attachments, parts = [], {}, {}
    for i, d in enumerate(layers):
        image = f"parts/layer_{i}.png"
        parts[image] = pictures[d["file"]]
        grow = round(
            1 + 2 * _clips2d.drift(w, d["scroll_scale"]) / w, 4
        )  # a full drift either way stays covered
        bones.append(
            {
                "name": f"layer_{i}",
                "parent": "root",
                "length": 0,
                "x": w / 2,
                "y": h / 2,
                "rotation": 0,
            }
        )
        bones[-1] |= {"scale_x": grow, "scale_y": grow}
        slots.append(
            {
                "name": f"layer_{i}",
                "bone": f"layer_{i}",
                "attachment": "layer",
                "blend": "normal",
                "color": [1.0] * 4,
            }
        )
        attachments[f"layer_{i}"] = {
            "layer": {"type": "region", "image": image, "width": w, "height": h, "x": 0, "y": 0}
        }
    rig = {
        "rig2d": 1,
        "size": [w, h],
        "bones": bones,
        "slots": slots,
        "attachments": attachments,
        "animations": {},
        "meta": {"kind": "background", "template": "single", "source": source, "pixel_art": False},
    }
    rig["meta"]["scroll_scales"] = [d["scroll_scale"] for d in layers]
    return animate(rig, p, parts), parts


def add_shine(rig: dict, pictures: dict[str, Image.Image]) -> None:
    """The `shine` clip's parts, once: the clipping slot round the body and the band's bone and slot inside it."""
    import numpy as np

    from steps import _engine2d

    if any(b["name"] == "shine" for b in rig["bones"]):
        return
    body = rig["attachments"]["body"]["body"]
    part, (w, h) = pictures[body["image"]], rig["size"]
    frame = {"frames": [{"frame": {"x": 0, "y": 0, "w": part.width, "h": part.height}}]}
    tolerance, outline = max(1.0, max(w, h) / 100), []
    while (
        not outline or len(outline) > 64
    ):  # a clipping polygon costs Spine per corner: keep it short
        outline = _engine2d.collision_polygon(part, frame, tolerance) or [
            (0, 0),
            (w, 0),
            (w, h),
            (0, h),
        ]
        tolerance *= 2
    sx, sy = (
        w / part.width,
        h / part.height,
    )  # the part's pixels to the rig's (the same unless scaled)
    vertices = [
        [round(x * sx - w / 2, 2), round(h / 2 - y * sy + body["y"], 2)] for x, y in outline
    ]
    band, tall, start = _clips2d.shine_band(w, h)
    across = np.exp(-((((np.arange(band) + 0.5) / band - 0.5) / 0.22) ** 2))  # soft at both sides
    if rig["meta"].get("pixel_art"):
        across = (across > 0.5) * 0.8  # hard, as the pixels are
    alpha = np.round(255 * np.tile(across, (tall, 1))).astype(np.uint8)
    pictures["parts/shine.png"] = Image.fromarray(
        np.dstack([np.full_like(alpha, 255)] * 3 + [alpha]), "RGBA"
    )
    rig["bones"].append(
        {
            "name": "shine",
            "parent": "root",
            "length": 0,
            "x": round(start, 2),
            "y": body["y"],
            "rotation": 0,
        }
    )
    glow = next(k for k, s in enumerate(rig["slots"]) if s["name"] == "glow")
    rig["slots"][glow:glow] = [
        {
            "name": "clip",
            "bone": "root",
            "attachment": "clip",
            "blend": "normal",
            "color": [1.0, 1.0, 1.0, 1.0],
        },
        {
            "name": "shine",
            "bone": "shine",
            "attachment": "shine",
            "blend": "additive",
            "color": [1.0, 1.0, 1.0, 0.0],
        },
    ]
    rig["attachments"]["clip"] = {
        "clip": {"type": "clipping", "vertices": vertices, "end": "shine"}
    }
    region = {
        "type": "region",
        "image": "parts/shine.png",
        "width": band,
        "height": tall,
        "x": 0,
        "y": 0,
    }
    rig["attachments"]["shine"] = {"shine": region | {"rotation": -_clips2d.SHINE_TILT}}


def effect(p: dict, source: str) -> tuple[dict, dict[str, Image.Image]]:
    """SP4's effect on its own: a root at the middle of a `size` px box, the clips' parts added by them."""
    side = p["size"] or 256
    rig = {
        "rig2d": 1,
        "size": [side, side],
        "bones": [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}],
        "slots": [],
        "attachments": {},
        "animations": {},
        "meta": {"kind": "effect", "template": "single", "source": source, "pixel_art": False},
    }
    pictures: dict[str, Image.Image] = {}
    return animate(rig, p, pictures), pictures


def _rays_picture(side: int) -> Image.Image:
    """`_clips2d.RAYS` soft rays from the middle, pale gold, fading outwards: white where brightest (additive)."""
    import numpy as np

    y, x = (np.mgrid[:side, :side] + 0.5 - side / 2) / (side / 2)
    r, a = np.hypot(x, y), np.arctan2(y, x)
    ray = np.clip(np.cos(_clips2d.RAYS * a), 0, 1) ** 3
    alpha = ray * np.clip(1 - r, 0, 1) ** 1.5 + 0.35 * np.clip(
        1 - 2.5 * r, 0, 1
    )  # the rays and a soft core
    rgb = np.array([255, 236, 170], np.float32) * np.ones((side, side, 1), np.float32)
    return Image.fromarray(
        np.dstack([rgb, 255 * np.clip(alpha, 0, 1)]).round().astype(np.uint8), "RGBA"
    )


def _particle_picture(side: int, kind: str) -> Image.Image:
    """A gold coin (a rim, a lighter face, a shine up left) or a five-pointed star, drawn 4 times larger and
    shrunk, so its edge is smooth."""
    from PIL import ImageDraw

    big = side * 4
    out = Image.new("RGBA", (big, big))
    pen = ImageDraw.Draw(out)
    if kind == "coin":
        pen.ellipse((0, 0, big - 1, big - 1), fill=(196, 136, 24, 255))
        pen.ellipse((big * 0.12, big * 0.12, big * 0.88, big * 0.88), fill=(242, 192, 52, 255))
        pen.ellipse((big * 0.24, big * 0.2, big * 0.5, big * 0.42), fill=(255, 236, 150, 255))
    else:
        corners = []
        for i in range(10):
            a, r = math.pi / 2 + i * math.pi / 5, big / 2 * (1 if i % 2 == 0 else 0.45)
            corners.append((big / 2 + r * math.cos(a), big / 2 - r * math.sin(a)))
        pen.polygon(
            corners, fill=(255, 214, 72, 255), outline=(204, 140, 20, 255), width=max(1, big // 24)
        )
    return out.resize((side, side), Image.Resampling.LANCZOS)


def add_rays(rig: dict, pictures: dict[str, Image.Image]) -> None:
    """The `rays` clip's parts, once: a bone and an additive slot behind everything, round the body's middle."""
    if any(b["name"] == "rays" for b in rig["bones"]):
        return
    side = _clips2d.rays_size(*rig["size"])
    middle = (
        rig["attachments"].get("body", {}).get("body", {}).get("y", 0)
    )  # a symbol's middle from its anchor
    pictures["parts/rays.png"] = _rays_picture(side)
    rig["bones"].append(
        {"name": "rays", "parent": "root", "length": 0, "x": 0, "y": middle, "rotation": 0}
    )
    rig["slots"].insert(
        0,
        {
            "name": "rays",
            "bone": "rays",
            "attachment": "rays",
            "blend": "additive",
            "color": [1.0, 1.0, 1.0, 0.0],
        },
    )
    rig["attachments"]["rays"] = {
        "rays": {
            "type": "region",
            "image": "parts/rays.png",
            "width": side,
            "height": side,
            "x": 0,
            "y": 0,
        }
    }


def add_burst(rig: dict, pictures: dict[str, Image.Image], particle: str) -> None:
    """The `burst` clip's parts, once: `_clips2d.PARTICLES` bones from the body's middle, their slots in front of
    everything, clear in the setup pose, sharing one picture."""
    if any(b["name"] == "particle_0" for b in rig["bones"]):
        return
    side = _clips2d.particle_size(*rig["size"])
    middle = rig["attachments"].get("body", {}).get("body", {}).get("y", 0)
    pictures["parts/particle.png"] = _particle_picture(side, particle)
    region = {
        "type": "region",
        "image": "parts/particle.png",
        "width": side,
        "height": side,
        "x": 0,
        "y": 0,
    }
    for i in range(_clips2d.PARTICLES):
        rig["bones"].append(
            {
                "name": f"particle_{i}",
                "parent": "root",
                "length": 0,
                "x": 0,
                "y": middle,
                "rotation": 0,
            }
        )
        rig["slots"].append(
            {
                "name": f"particle_{i}",
                "bone": f"particle_{i}",
                "attachment": "particle",
                "blend": "normal",
                "color": [1.0, 1.0, 1.0, 0.0],
            }
        )
        rig["attachments"][f"particle_{i}"] = {"particle": dict(region)}
    rig["meta"]["particle"] = particle


def _sparkle_frames(side: int) -> list[Image.Image]:
    """One twinkle in `_clips2d.SPARKLE_FRAMES` frames: a four-pointed star growing and turning, shrinking, then
    two frames of nothing (so sparkles out of step twinkle in turn); drawn 4 times larger and shrunk."""
    from PIL import ImageDraw

    out = []
    for k, f in enumerate([0.3, 0.65, 1.0, 0.8, 0.5, 0.2, 0.0, 0.0]):
        big = side * 4
        im = Image.new("RGBA", (big, big))
        if f:
            corners = []
            for i in range(8):
                a, r = math.radians(90 + 45 * i + 6 * k), big / 2 * f * (1 if i % 2 == 0 else 0.16)
                corners.append((big / 2 + r * math.cos(a), big / 2 - r * math.sin(a)))
            ImageDraw.Draw(im).polygon(corners, fill=(255, 250, 225, 255))
        out.append(im.resize((side, side), Image.Resampling.LANCZOS))
    return out


def _sparkle_spots(
    rig: dict, pictures: dict[str, Image.Image], seed: int
) -> list[tuple[float, float]]:
    """`_clips2d.SPARKLES` places (rig px) for twinkles, seeded: on the body's opaque pixels, apart from each other
    where they can be; an effect's (no body) within a circle round the middle."""
    import random

    import numpy as np

    rng, (w, h) = random.Random(seed), rig["size"]
    body = rig["attachments"].get("body", {}).get("body")
    if body:
        a = np.asarray(pictures[body["image"]].getchannel("A"))
        ys, xs = np.nonzero(a > 128)
        sx, sy = body["width"] / a.shape[1], body["height"] / a.shape[0]  # rig px a picture px
        left, top = body["x"] - body["width"] / 2, body["y"] + body["height"] / 2
        picked = rng.sample(range(len(xs)), min(len(xs), 200))
        found = [(left + (xs[i] + 0.5) * sx, top - (ys[i] + 0.5) * sy) for i in picked] or [
            (0.0, 0.0)
        ]
    else:
        found = []
        for _ in range(200):
            t, r = rng.uniform(0, 2 * math.pi), 0.4 * max(w, h) * rng.random() ** 0.5
            found.append((r * math.cos(t), r * math.sin(t)))
    spots, apart = [], 0.2 * max(w, h)
    for x, y in found:  # the first ones far enough apart, then any
        if all(math.hypot(x - a, y - b) >= apart for a, b in spots):
            spots.append((x, y))
    spots += found[: _clips2d.SPARKLES - len(spots)]
    return [(round(x, 2), round(y, 2)) for x, y in spots[: _clips2d.SPARKLES]]


def add_sparkle(rig: dict, pictures: dict[str, Image.Image], seed: int) -> None:
    """The `sparkle` clip's parts, once: `_clips2d.SPARKLES` bones at `_sparkle_spots`, additive slots in front of
    everything, clear in the setup pose, each a sequence of one twinkle's frames starting at its own frame."""
    if any(b["name"] == "sparkle_0" for b in rig["bones"]):
        return
    side, n = _clips2d.sparkle_size(*rig["size"]), _clips2d.SPARKLE_FRAMES
    frames = [f"parts/sparkle_{i:02d}.png" for i in range(n)]
    pictures |= dict(zip(frames, _sparkle_frames(side), strict=True))
    for i, (x, y) in enumerate(_sparkle_spots(rig, pictures, seed)):
        seq = {"frames": frames, "fps": _clips2d.SPARKLE_FPS, "mode": "loop", "start": i * 3 % n}
        rig["bones"].append(
            {"name": f"sparkle_{i}", "parent": "root", "length": 0, "x": x, "y": y, "rotation": 0}
        )
        rig["slots"].append(
            {
                "name": f"sparkle_{i}",
                "bone": f"sparkle_{i}",
                "attachment": "sparkle",
                "blend": "additive",
                "color": [1.0, 1.0, 1.0, 0.0],
            }
        )
        region = {
            "type": "region",
            "image": frames[0],
            "width": side,
            "height": side,
            "x": 0,
            "y": 0,
        }
        rig["attachments"][f"sparkle_{i}"] = {"sparkle": region | {"sequence": seq}}


# research 20 SP4: what one asset may use (a slot game shows many at once): bones, slots, pictures (every frame),
# clipping corners, atlas pages; the report's `budget` says which counts are over (the rig is made anyway)
BUDGET = {
    "symbol": {"bones": 24, "slots": 32, "pictures": 64, "corners": 64, "pages": 1},
    "effect": {"bones": 24, "slots": 32, "pictures": 64, "corners": 64, "pages": 1},
    "background": {"bones": 16, "slots": 16, "pictures": 16, "corners": 0, "pages": 2},
}


def budget(rig: dict, pictures: dict[str, Image.Image]) -> dict:
    """{"counts", "limits", "over": [the counts past their kind's limit]}; the pages as the export packs them."""
    from steps import _atlas

    pics = list(pictures.values())
    counts = {
        "bones": len(rig["bones"]),
        "slots": len(rig["slots"]),
        "pictures": len(pics),
        "corners": sum(
            len(a.get("vertices", []))
            for atts in rig["attachments"].values()
            for a in atts.values()
        ),
        "pages": len(_atlas.pack(pics, _atlas.page_for(pics), bleed=2, gap=2)[0]) if pics else 0,
    }
    limits = BUDGET[rig["meta"]["kind"]]
    return {
        "counts": counts,
        "limits": limits,
        "over": [k for k, v in counts.items() if v > limits[k]],
    }


def animate(rig: dict, p: dict, pictures: dict[str, Image.Image]) -> dict:
    """`rig` with the clips `p` asks for, made for its size and template (`clips2d` calls it on a made rig); a
    clip with parts of its own (`shine`, `rays`, `burst`, `sparkle`) adds them to the rig and their pictures to `pictures`."""
    (w, h), template = rig["size"], rig["meta"]["template"]
    if rig["meta"]["kind"] == "background":
        for c in p["clips"]:
            k, scales = float(c.get("intensity", p["intensity"])), rig["meta"]["scroll_scales"]
            rig["animations"][c["name"]] = _clips2d.background_clip(
                c["name"], scales, w, k, c.get("duration"), c.get("loop")
            )
        return rig
    seed = rig["meta"].setdefault("seed", p.get("seed", 0))
    for c in p["clips"]:
        if c["name"] in _clips2d.OWN_PARTS and template == "stack":
            raise StepError(
                "bad_params",
                f"{c['name']} has parts of its own: not on a stack (its pieces move apart)",
            )
        if c["name"] == "shine":
            add_shine(rig, pictures)
        if c["name"] == "rays":
            add_rays(rig, pictures)
        if c["name"] == "burst":
            add_burst(rig, pictures, rig["meta"].get("particle", p.get("particle", "coin")))
        if c["name"] == "sparkle":
            add_sparkle(rig, pictures, seed)
        k = float(c.get("intensity", p["intensity"]))
        made = _clips2d.clip(
            c["name"], h, k, c.get("duration"), c.get("loop"), template, width=w, seed=seed
        )
        rig["animations"][c["name"]] = (
            _clips2d.staggered(made, rig["meta"]["pieces"]) if template == "stack" else made
        )
    return rig


def events(rig: dict) -> dict[str, list]:
    """Every clip's events (sound cues): {clip: [[name, time], ...]} for the clips that have any."""
    return {
        n: [[e["name"], e["time"]] for e in a["events"]]
        for n, a in rig["animations"].items()
        if a.get("events")
    }


def outputs(pictures: dict[str, Image.Image]) -> dict:
    """The version's outputs: the rig, every part (`part_<name>`), the preview, the report."""
    parts = {f"part_{Path(k).stem}": k for k in pictures}
    return {"rig": "rig2d.json", **parts, "preview": "preview.webp", "report": "report.json"}


def preview(rig: dict, pictures: dict[str, Image.Image], out: Path) -> int:
    """preview.webp: every clip once, one after another; returns the frames. A symbol with room round it to move
    in; a background as its frame (its root at the bottom left), at most 640 px wide."""
    w, h = rig["size"]
    size, origin, zoom = (2 * w, round(2.5 * h)), (w, round(1.5 * h)), 1.0
    if rig["meta"]["kind"] == "background":
        zoom = min(1.0, 640 / w)
        size, origin = (round(w * zoom), round(h * zoom)), (0, round(h * zoom))
    frames, durations = [], []
    for name, an in rig["animations"].items():
        n = max(1, round(an["duration"] * PREVIEW_FPS))
        for k in range(n):
            if len(frames) >= PREVIEW_MOST:
                break
            nearest = rig["meta"].get("pixel_art", False)
            frames.append(
                _rig2d.render(rig, pictures, name, k / PREVIEW_FPS, size, origin, nearest, zoom)
            )
            durations.append(round(1000 / PREVIEW_FPS))
    frames[0].save(
        out / "preview.webp", save_all=True, append_images=frames[1:], duration=durations, loop=0
    )
    return len(frames)


def run(op, in_dir, out_dir, params):
    if op not in ("run", "generate"):
        raise StepError("bad_params", f"unknown op {op!r} (run)")
    p, out = _params(params), Path(out_dir)
    if not in_dir and p["kind"] != "effect":
        raise StepError(
            "missing_input",
            "rig2d needs a version with a picture (or layers); an effect needs none",
        )
    progress(0.2, f"rig: {p['kind']}, clips {', '.join(c['name'] for c in p['clips'])}")
    if p["kind"] == "background":
        layers, found, source = _layers(Path(in_dir))
        rig, pictures = background(layers, found, p, source)
    elif p["kind"] == "effect":  # nothing of the input's: an effect is drawn here
        source = (
            json.loads((Path(in_dir) / "meta.json").read_text(encoding="utf-8"))["version"]
            if in_dir
            else ""
        )
        rig, pictures = effect(p, source)
    elif not p.get("key") and (
        sheet := _frames(Path(in_dir), p.get("tag"))
    ):  # SP4's part 2: frames, a sequence
        frames, fps, mode, pixel, source = sheet
        rig, pictures = build(frames, pixel, p, source, fps, mode)
    else:
        picture, pixel, source = _picture(Path(in_dir), p.get("key"))
        rig, pictures = build(picture, pixel, p, source)
    if errors := _rig2d.validate(rig):
        raise StepError("failed", f"the rig does not hold: {errors}")
    (out / "parts").mkdir(parents=True, exist_ok=True)
    for path, pic in pictures.items():
        pic.save(out / path)
    (out / "rig2d.json").write_text(json.dumps(rig, indent=1), encoding="utf-8")
    progress(0.5, "preview")
    frames = preview(rig, pictures, out)
    report = {
        "kind": rig["meta"]["kind"],
        "template": rig["meta"]["template"],
        "bones": len(rig["bones"]),
        "slots": len(rig["slots"]),
        "parts": len(pictures),
        "size": rig["size"],
        "clips": {
            n: {"duration": a["duration"], "loop": a["loop"]} for n, a in rig["animations"].items()
        },
        "events": events(rig),
        "budget": budget(rig, pictures),
        "preview_frames": frames,
    }
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return {"outputs": outputs(pictures), "metrics": report}


if __name__ == "__main__":
    main(run)
