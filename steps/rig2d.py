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
clip), key}. A symbol: one root bone at its anchor, a slot `body` with the picture trimmed to what is opaque, and
an additive slot `glow` with the same picture, clear in the setup pose, that the wins' flashes light. The `shine`
clip (SP2) adds a slot `clip` (a clipping polygon: the picture's outline, the largest island) and, on a bone
`shine`, an additive slot `shine` (a soft upright band leaning `_clips2d.SHINE_TILT` degrees, clear in the setup
pose) that sweeps across inside it.

kind background (SP3), on a `layers` version (M55's parallax layers): the root at the picture's bottom left, a
bone and slot `layer_<i>` per layer far to near, each over-scaled by its largest `ambient` drift so a sway never
shows its edge; `meta.scroll_scales` keeps the layers' scroll scales for an engine's own parallax. Clips:
`ambient` (8 s, a looping camera sway); the size and template are the picture's own (params ignored). ponytail:
`sway` (meshes and weights) and `flicker` (a light layer) are SP3's next part; the layers are not trimmed.

The exports: `export` profiles `spine` and `godot-skeleton2d`; `clips2d` changes the clips of a rig without
making it again.
"""

import json
import re
from pathlib import Path

from PIL import Image

from steps import _clips2d, _rig2d
from steps._common import StepError, main, progress

KINDS, PARTS = ("symbol", "background"), ("whole",)
PIXEL_STEPS = ("pixelize", "sprites")
PREVIEW_FPS, PREVIEW_MOST = 15, 150  # frames: a preview of every clip once, at most 10 s


def _params(params: dict) -> dict:
    background = params.get("kind") == "background"
    p = {"kind": "symbol", "parts": "whole", "size": 256, "intensity": 0.5, "template": "single"}
    p = p | {"clips": ["ambient"] if background else ["idle", "land", "win"]} | params
    names = _clips2d.BACKGROUND if background else _clips2d.BUILDERS
    clips = [c if isinstance(c, dict) else {"name": c} for c in p["clips"]]
    ok = (
        p["kind"] in KINDS
        and p["parts"] in PARTS
        and p["template"] in _clips2d.TEMPLATES
        and isinstance(p["size"], int)
        and (p["size"] == 0 or 16 <= p["size"] <= 2048)
        and 0 <= float(p["intensity"]) <= 1
        and clips
        and all(c.get("name") in names for c in clips)
        and len({c["name"] for c in clips}) == len(clips)
        and all(0 <= float(c.get("intensity", 0)) <= 1 and 0 <= float(c.get("duration") or 0) <= 30 for c in clips)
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
        raise StepError("missing_input", f"{meta['version']} has no picture {key!r} (a sheet of frames: pick one)")
    return Image.open(in_dir / outs[key]).convert("RGBA"), meta.get("step") in PIXEL_STEPS, meta["version"]


def build(picture: Image.Image, pixel: bool, p: dict, source: str) -> tuple[dict, dict[str, Image.Image]]:
    """(the rig, its parts' pictures by path): research 20 SP1's symbol."""
    box = picture.getchannel("A").getbbox() or (0, 0, picture.width, picture.height)
    part = picture.crop(box)
    if p["size"]:
        if pixel:  # whole numbers only: a pixel stays square
            f = max(1, p["size"] // max(part.size))
            part = part.resize((part.width * f, part.height * f), Image.Resampling.NEAREST)
        else:
            f = p["size"] / max(part.size)
            size = (max(1, round(part.width * f)), max(1, round(part.height * f)))
            part = part.resize(size, Image.Resampling.LANCZOS)
    w, h = part.size
    if p["template"] == "stack":
        return _stack(part, pixel, p, source)
    # the picture's middle from the anchor: at it, above it (stands on it), below it (hangs from it)
    y = {"single": 0, "pivot-bottom": h / 2, "pendulum": -h / 2}[p["template"]]
    region = {"type": "region", "image": "parts/body.png", "width": w, "height": h, "x": 0, "y": y}
    rig = {
        "rig2d": 1,
        "size": [w, h],
        "bones": [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}],
        "slots": [
            {"name": "body", "bone": "root", "attachment": "body", "blend": "normal", "color": [1.0, 1.0, 1.0, 1.0]},
            {"name": "glow", "bone": "root", "attachment": "glow", "blend": "additive", "color": [1.0, 1.0, 1.0, 0.0]},
        ],
        "attachments": {"body": {"body": dict(region)}, "glow": {"glow": dict(region)}},
        "animations": {},
        "meta": {"kind": p["kind"], "template": p["template"], "source": source, "pixel_art": pixel},
    }
    pictures = {"parts/body.png": part}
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
        boxes.append((x0, int(rows[0]) if len(rows) else 0, x1, int(rows[-1]) + 1 if len(rows) else part.height))
    return boxes


def _stack(part: Image.Image, pixel: bool, p: dict, source: str) -> tuple[dict, dict[str, Image.Image]]:
    """A stack's rig: the root at the picture's bottom middle, each piece on a bone `piece_<i>` at its own bottom
    middle with its slots `body_<i>` and (additive, clear) `glow_<i>`."""
    w, h = part.size
    bones = [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}]
    bodies, glows, attachments, pictures = [], [], {}, {}
    for i, (x0, y0, x1, y1) in enumerate(pieces(part)):
        image = f"parts/body_{i}.png"
        pictures[image] = part.crop((x0, y0, x1, y1))
        x, y = round((x0 + x1) / 2 - w / 2, 2), h - y1  # its bottom middle, y up from the picture's bottom
        bones.append({"name": f"piece_{i}", "parent": "root", "length": 0, "x": x, "y": y, "rotation": 0})
        region = {"type": "region", "image": image, "width": x1 - x0, "height": y1 - y0, "x": 0, "y": (y1 - y0) / 2}
        white, clear = [1.0, 1.0, 1.0, 1.0], [1.0, 1.0, 1.0, 0.0]
        bodies.append({"name": f"body_{i}", "bone": f"piece_{i}", "attachment": "body", "blend": "normal", "color": white})
        glows.append({"name": f"glow_{i}", "bone": f"piece_{i}", "attachment": "glow", "blend": "additive", "color": clear})
        attachments[f"body_{i}"], attachments[f"glow_{i}"] = {"body": dict(region)}, {"glow": dict(region)}
    rig = {
        "rig2d": 1,
        "size": [w, h],
        "bones": bones,
        "slots": bodies + glows,
        "attachments": attachments,
        "animations": {},
        "meta": {"kind": p["kind"], "template": "stack", "source": source, "pixel_art": pixel, "pieces": len(bodies)},
    }
    return animate(rig, p, pictures), pictures


def _layers(in_dir: Path) -> tuple[list[dict], dict[str, Image.Image], str]:
    """A layers version's layers (layers.json: far to near), their pictures, the version's name."""
    meta = json.loads((in_dir / "meta.json").read_text(encoding="utf-8"))
    if "layers" not in meta.get("outputs", {}):
        raise StepError("missing_input", f"{meta['version']}: a background rig takes a layers version (M55)")
    layers = json.loads((in_dir / meta["outputs"]["layers"]).read_text(encoding="utf-8"))
    pictures = {d["file"]: Image.open(in_dir / d["file"]).convert("RGBA") for d in layers}
    return layers, pictures, meta["version"]


def background(layers: list[dict], pictures: dict[str, Image.Image], p: dict, source: str) -> tuple[dict, dict]:
    """SP3's background rig (the module's docstring) and its parts' pictures by path."""
    w, h = pictures[layers[0]["file"]].size
    bones = [{"name": "root", "parent": None, "length": 0, "x": 0, "y": 0, "rotation": 0}]
    slots, attachments, parts = [], {}, {}
    for i, d in enumerate(layers):
        image = f"parts/layer_{i}.png"
        parts[image] = pictures[d["file"]]
        grow = round(1 + 2 * _clips2d.drift(w, d["scroll_scale"]) / w, 4)  # a full drift either way stays covered
        bones.append({"name": f"layer_{i}", "parent": "root", "length": 0, "x": w / 2, "y": h / 2, "rotation": 0})
        bones[-1] |= {"scale_x": grow, "scale_y": grow}
        slots.append({"name": f"layer_{i}", "bone": f"layer_{i}", "attachment": "layer", "blend": "normal", "color": [1.0] * 4})
        attachments[f"layer_{i}"] = {"layer": {"type": "region", "image": image, "width": w, "height": h, "x": 0, "y": 0}}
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
    while not outline or len(outline) > 64:  # a clipping polygon costs Spine per corner: keep it short
        outline = _engine2d.collision_polygon(part, frame, tolerance) or [(0, 0), (w, 0), (w, h), (0, h)]
        tolerance *= 2
    sx, sy = w / part.width, h / part.height  # the part's pixels to the rig's (the same unless scaled)
    vertices = [[round(x * sx - w / 2, 2), round(h / 2 - y * sy + body["y"], 2)] for x, y in outline]
    band, tall, start = _clips2d.shine_band(w, h)
    across = np.exp(-(((np.arange(band) + 0.5) / band - 0.5) / 0.22) ** 2)  # soft at both sides
    if rig["meta"].get("pixel_art"):
        across = (across > 0.5) * 0.8  # hard, as the pixels are
    alpha = np.round(255 * np.tile(across, (tall, 1))).astype(np.uint8)
    pictures["parts/shine.png"] = Image.fromarray(np.dstack([np.full_like(alpha, 255)] * 3 + [alpha]), "RGBA")
    rig["bones"].append({"name": "shine", "parent": "root", "length": 0, "x": round(start, 2), "y": body["y"], "rotation": 0})
    glow = next(k for k, s in enumerate(rig["slots"]) if s["name"] == "glow")
    rig["slots"][glow:glow] = [
        {"name": "clip", "bone": "root", "attachment": "clip", "blend": "normal", "color": [1.0, 1.0, 1.0, 1.0]},
        {"name": "shine", "bone": "shine", "attachment": "shine", "blend": "additive", "color": [1.0, 1.0, 1.0, 0.0]},
    ]
    rig["attachments"]["clip"] = {"clip": {"type": "clipping", "vertices": vertices, "end": "shine"}}
    region = {"type": "region", "image": "parts/shine.png", "width": band, "height": tall, "x": 0, "y": 0}
    rig["attachments"]["shine"] = {"shine": region | {"rotation": -_clips2d.SHINE_TILT}}


def animate(rig: dict, p: dict, pictures: dict[str, Image.Image]) -> dict:
    """`rig` with the clips `p` asks for, made for its size and template (`clips2d` calls it on a made rig); the
    `shine` clip adds its parts to the rig and their pictures to `pictures`."""
    (w, h), template = rig["size"], rig["meta"]["template"]
    if rig["meta"]["kind"] == "background":
        for c in p["clips"]:
            k, scales = float(c.get("intensity", p["intensity"])), rig["meta"]["scroll_scales"]
            rig["animations"][c["name"]] = _clips2d.background_clip(c["name"], scales, w, k, c.get("duration"), c.get("loop"))
        return rig
    for c in p["clips"]:
        if c["name"] == "shine" and template == "stack":
            raise StepError("bad_params", "shine sweeps one outline: not on a stack (its pieces move apart)")
        if c["name"] == "shine":
            add_shine(rig, pictures)
        k = float(c.get("intensity", p["intensity"]))
        made = _clips2d.clip(c["name"], h, k, c.get("duration"), c.get("loop"), template, width=w)
        rig["animations"][c["name"]] = _clips2d.staggered(made, rig["meta"]["pieces"]) if template == "stack" else made
    return rig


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
            frames.append(_rig2d.render(rig, pictures, name, k / PREVIEW_FPS, size, origin, nearest, zoom))
            durations.append(round(1000 / PREVIEW_FPS))
    frames[0].save(out / "preview.webp", save_all=True, append_images=frames[1:], duration=durations, loop=0)
    return len(frames)


def run(op, in_dir, out_dir, params):
    if op not in ("run", "generate"):
        raise StepError("bad_params", f"unknown op {op!r} (run)")
    if not in_dir:
        raise StepError("missing_input", "rig2d needs a version with a picture")
    p, out = _params(params), Path(out_dir)
    progress(0.2, f"rig: {p['kind']}, clips {', '.join(c['name'] for c in p['clips'])}")
    if p["kind"] == "background":
        layers, found, source = _layers(Path(in_dir))
        rig, pictures = background(layers, found, p, source)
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
        "bones": len(rig["bones"]),
        "slots": len(rig["slots"]),
        "parts": len(pictures),
        "size": rig["size"],
        "clips": {n: {"duration": a["duration"], "loop": a["loop"]} for n, a in rig["animations"].items()},
        "preview_frames": frames,
    }
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return {"outputs": outputs(pictures), "metrics": report}


if __name__ == "__main__":
    main(run)
