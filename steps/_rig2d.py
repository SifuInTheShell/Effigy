"""Research 20's `rig2d.json`, the one model of a 2D skeletal asset (SP1): its checks, the reference sampler (the
pose of every bone at a time of a clip) and the world transforms. The Spine writer (`_spine.py`), the Godot writer
(`_godot2d.py`) and the preview all read this; the sampler is what their output is held to.

The model (`"rig2d": 1`; y up, pixels, the origin at the asset's anchor):
- `bones`: parents before children, the first the root (`parent` null): `name`, `parent`, `length`, the setup pose
  `x`, `y`, `rotation` (degrees, counter-clockwise), `scale_x`, `scale_y`.
- `slots` (draw order = list order): `name`, `bone`, `attachment` (the setup one, or null), `blend` (normal,
  additive, multiply, screen), `color` [r, g, b, a] 0-1.
- `attachments`: {slot: {name: {"type": "region", "image": a path in the version, "width", "height", "x", "y",
  "rotation"}}}: the picture's middle at (x, y) in its bone's frame; or (SP2's shine) {"type": "clipping",
  "vertices": [[x, y], ...] (a polygon in its bone's frame), "end": a later slot}: the slots after it, through
  `end`, are drawn only inside the polygon (Spine's clipping attachment). A region may carry a `sequence` (SP4's
  part 2, Spine 4.1+'s sequence attachment): {"frames": [paths], "fps", "mode": loop | once | pingpong, "start"}, its
  pictures played in turn in every clip from the clip's start (frame `start` first; Spine 4.2's SequenceTimeline),
  the first frame its `image` and the setup pose's; the frames named `<name>00`, `<name>01`, ... (Spine finds
  them by that name and the number).
- `animations`: {name: {"duration", "loop", "bones": {bone: {"rotate" | "translate" | "scale": keys}}, "slots":
  {slot: {"color": keys}}}}. A key is {"time", "value", "curve"}: `value` a number (rotate: degrees added to the
  setup rotation), [x, y] (translate: added to the setup place; scale: multiplying the setup scale) or [r, g, b, a]
  (color: the slot's colour); `curve` (from this key to the next) "linear", "stepped" or [x1, y1, x2, y2], a cubic
  Bezier on the segment's time and value, both 0-1 (CSS's cubic-bezier). Before the first key the first value
  holds, after the last the last (as in Spine). An animation's `events` (SP4): [{"time", "name"}] in time order
  within its duration, a game's cue (a sound) at that moment.
- `size` [w, h] (the art's box, for previews), `meta` (kind, template, source version, params).
"""

import itertools
import math

BLENDS = ("normal", "additive", "multiply", "screen")
MODES = ("loop", "once", "pingpong")  # a sequence's (Spine's SequenceMode names)
TIMELINES = {"rotate": 1, "translate": 2, "scale": 2}


def validate(rig: dict) -> list[str]:
    """What is wrong with `rig` ([] when nothing): the checks every writer relies on."""
    errors = []
    if rig.get("rig2d") != 1:
        errors.append("rig2d: version 1 expected")
    seen: set[str] = set()
    for k, b in enumerate(rig.get("bones", [])):
        name, parent = b.get("name"), b.get("parent")
        if not name or name in seen:
            errors.append(f"bone {k}: a name, used once")
        if (k == 0) != (parent is None):
            errors.append(f"bone {name}: only the first bone, the root, has no parent")
        elif parent is not None and parent not in seen:
            errors.append(f"bone {name}: its parent {parent!r} must come before it")
        seen.add(name)
    if not seen:
        errors.append("bones: at least the root")
    slots = rig.get("slots", [])
    names = [s.get("name") for s in slots]
    if len(set(names)) != len(names):
        errors.append("slots: each name once")
    attachments = rig.get("attachments", {})
    for s in slots:
        if s.get("bone") not in seen:
            errors.append(f"slot {s.get('name')}: no bone {s.get('bone')!r}")
        if s.get("blend", "normal") not in BLENDS:
            errors.append(f"slot {s.get('name')}: blend one of {BLENDS}")
        if s.get("attachment") and s["attachment"] not in attachments.get(s["name"], {}):
            errors.append(f"slot {s['name']}: no attachment {s['attachment']!r}")
        for a in attachments.get(s.get("name"), {}).values():
            if a.get("type", "region") == "clipping" and (
                len(a.get("vertices", [])) < 3
                or a.get("end") not in names[names.index(s["name"]) + 1 :]
            ):
                errors.append(
                    f"slot {s['name']}: a clipping polygon has 3 corners or more and ends at a later slot"
                )
            if "sequence" in a and not _sequence_ok(a):
                errors.append(
                    f"slot {s['name']}: a sequence's frames named <name>00, <name>01, ... (at most 100), the "
                    f"first its image, fps over 0, mode one of {MODES}, start one of its frames"
                )
    for name, a in rig.get("animations", {}).items():
        if not a.get("duration", 0) > 0:
            errors.append(f"animation {name}: a duration over 0")
        tracks = [
            (f"bone {b}", t, keys) for b, tl in a.get("bones", {}).items() for t, keys in tl.items()
        ]
        tracks += [
            (f"slot {s}", t, keys) for s, tl in a.get("slots", {}).items() for t, keys in tl.items()
        ]
        times = [e.get("time", -1) for e in a.get("events", [])]
        if times != sorted(times) or not all(0 <= t <= a.get("duration", 0) for t in times):
            errors.append(f"animation {name}: events in time order, within its duration")
        if not all(isinstance(e.get("name"), str) and e["name"] for e in a.get("events", [])):
            errors.append(f"animation {name}: every event named")
        for owner, timeline, keys in tracks:
            times = [k["time"] for k in keys]
            if not keys or times != sorted(times) or len(set(times)) != len(times):
                errors.append(
                    f"animation {name}, {owner} {timeline}: keys in time order, each time once"
                )
            for k in keys:
                c = k.get("curve", "linear")
                if not (c in ("linear", "stepped") or (isinstance(c, list) and len(c) == 4)):
                    errors.append(
                        f"animation {name}, {owner} {timeline}: a curve is linear, stepped or 4 numbers"
                    )
                if isinstance(c, list) and not (0 <= c[0] <= 1 and 0 <= c[2] <= 1):
                    errors.append(f"animation {name}, {owner} {timeline}: a curve's x within 0-1")
    return errors


def _sequence_ok(a: dict) -> bool:
    seq = a["sequence"]
    frames = seq.get("frames") or []
    stems = [f.rsplit("/", 1)[-1].rsplit(".", 1)[0] for f in frames]
    return (
        0 < len(frames) <= 100
        and a.get("image") == frames[0]
        and stems == [f"{stems[0][:-2]}{i:02d}" for i in range(len(frames))]
        and seq.get("fps", 0) > 0
        and seq.get("mode", "loop") in MODES
        and isinstance(seq.get("start", 0), int)
        and 0 <= seq.get("start", 0) < len(frames)
    )


def images(rig: dict) -> list[str]:
    """Every picture the rig draws, sorted: its regions' and their sequences' frames."""
    out: set[str] = set()
    for atts in rig.get("attachments", {}).values():
        for a in atts.values():
            out |= set(a.get("sequence", {}).get("frames", [])) | (
                {a["image"]} if "image" in a else set()
            )
    return sorted(out)


def frame(seq: dict, animation: str | None, t: float) -> int:
    """A sequence's frame at time `t` of a clip, as Spine 4.2's SequenceTimeline counts it (`start` plus the frames
    elapsed, then wrapped by the mode); the setup pose (no clip) shows the first."""
    if animation is None:
        return 0
    n, i = len(seq["frames"]), seq.get("start", 0) + int(t * seq["fps"] + 0.0001)
    if seq.get("mode", "loop") == "once":
        return min(n - 1, i)
    if seq["mode"] == "pingpong":
        m = 2 * n - 2
        i = 0 if m == 0 else i % m
        return m - i if i >= n else i
    return i % n


def image_at(a: dict, animation: str | None, t: float) -> str:
    """The picture a region shows at time `t` of a clip: its sequence's frame, or its image."""
    return (
        a["sequence"]["frames"][frame(a["sequence"], animation, t)]
        if "sequence" in a
        else a["image"]
    )


def bezier(c: list[float], s: float) -> float:
    """The value share (0-1) of a cubic Bezier `c` = [x1, y1, x2, y2] at time share `s`: its x(u) = s found by
    bisection (x is monotonic for x1, x2 in 0-1), 40 halvings, the same on every machine."""
    lo, hi = 0.0, 1.0
    for _ in range(40):
        u = (lo + hi) / 2
        x = 3 * (1 - u) ** 2 * u * c[0] + 3 * (1 - u) * u**2 * c[2] + u**3
        lo, hi = (u, hi) if x < s else (lo, u)
    u = (lo + hi) / 2
    return 3 * (1 - u) ** 2 * u * c[1] + 3 * (1 - u) * u**2 * c[3] + u**3


def value_at(keys: list[dict], t: float):
    """A timeline's value at time `t` (a number or a list, as its keys hold)."""
    if t <= keys[0]["time"]:
        return keys[0]["value"]
    for a, b in itertools.pairwise(keys):
        if t < b["time"]:
            s = (t - a["time"]) / (b["time"] - a["time"])
            curve = a.get("curve", "linear")
            if curve == "stepped":
                return a["value"]
            f = bezier(curve, s) if isinstance(curve, list) else s
            if isinstance(a["value"], list):
                return [v0 + f * (v1 - v0) for v0, v1 in zip(a["value"], b["value"], strict=True)]
            return a["value"] + f * (b["value"] - a["value"])
    return keys[-1]["value"]


def local_pose(
    rig: dict, animation: str | None, t: float
) -> dict[str, tuple[float, float, float, float, float]]:
    """Every bone's local (x, y, rotation, scale_x, scale_y) at time `t` of `animation` (None: the setup pose)."""
    timelines = rig["animations"][animation].get("bones", {}) if animation else {}
    pose = {}
    for b in rig["bones"]:
        x, y, r = b.get("x", 0.0), b.get("y", 0.0), b.get("rotation", 0.0)
        sx, sy = b.get("scale_x", 1.0), b.get("scale_y", 1.0)
        tl = timelines.get(b["name"], {})
        if "rotate" in tl:
            r += value_at(tl["rotate"], t)
        if "translate" in tl:
            dx, dy = value_at(tl["translate"], t)
            x, y = x + dx, y + dy
        if "scale" in tl:
            fx, fy = value_at(tl["scale"], t)
            sx, sy = sx * fx, sy * fy
        pose[b["name"]] = (x, y, r, sx, sy)
    return pose


def matrix(x: float, y: float, rotation: float, sx: float, sy: float) -> tuple[float, ...]:
    """The affine (a, b, c, d, tx, ty) of translate · rotate · scale: a point (u, v) maps to (a u + b v + tx,
    c u + d v + ty)."""
    cos, sin = math.cos(math.radians(rotation)), math.sin(math.radians(rotation))
    return (cos * sx, -sin * sy, sin * sx, cos * sy, x, y)


def compose(p: tuple[float, ...], q: tuple[float, ...]) -> tuple[float, ...]:
    """p · q (q first)."""
    a, b, c, d, tx, ty = p
    e, f, g, h, ux, uy = q
    return (
        a * e + b * g,
        a * f + b * h,
        c * e + d * g,
        c * f + d * h,
        a * ux + b * uy + tx,
        c * ux + d * uy + ty,
    )


def world(rig: dict, pose: dict) -> dict[str, tuple[float, ...]]:
    """Every bone's world affine from a local pose (parents first, so one pass)."""
    out: dict[str, tuple[float, ...]] = {}
    for b in rig["bones"]:
        m = matrix(*pose[b["name"]])
        out[b["name"]] = compose(out[b["parent"]], m) if b.get("parent") else m
    return out


def slot_color(rig: dict, animation: str | None, slot: dict, t: float) -> list[float]:
    """A slot's colour at time `t` of `animation` (its setup colour where no timeline drives it)."""
    keys = (
        (rig["animations"][animation].get("slots", {}).get(slot["name"], {}).get("color"))
        if animation
        else None
    )
    return list(value_at(keys, t)) if keys else list(slot.get("color", [1.0, 1.0, 1.0, 1.0]))


def render(
    rig: dict,
    pictures: dict,
    animation: str | None,
    t: float,
    size: tuple[int, int],
    origin: tuple[float, float],
    nearest: bool = False,
    zoom: float = 1.0,
):
    """The pose at time `t` drawn on a clear canvas of `size`, the rig's origin at the canvas pixel `origin` (y
    down), `zoom` canvas pixels a rig pixel (a background's preview draws smaller): every slot in draw order, its region mapped through its bone's world transform (Pillow's affine,
    inverted), tinted by the slot's colour, blended normal (over) or additive (added, its alpha as weight);
    multiply and screen draw normal here; a clipping polygon masks the slots after it through its end.
    `pictures`: image path → RGBA Image. The preview's frames."""
    import numpy as np
    from PIL import Image, ImageDraw

    bones = world(rig, local_pose(rig, animation, t))
    canvas = np.zeros((size[1], size[0], 4), np.float32)
    z = zoom
    to_world = np.array(
        [[1 / z, 0, -origin[0] / z], [0, -1 / z, origin[1] / z], [0, 0, 1]], np.float64
    )

    def m3(m):
        return np.array([[m[0], m[1], m[4]], [m[2], m[3], m[5]], [0, 0, 1]], np.float64)

    clip, clip_end = (
        None,
        None,
    )  # the mask (H x W x 1, 0-1) a clipping slot set, and the slot it ends at
    for s in rig["slots"]:
        a = rig.get("attachments", {}).get(s["name"], {}).get(s.get("attachment") or "")
        color = slot_color(rig, animation, s, t)
        if a and a.get("type") == "clipping":
            to_canvas = np.linalg.inv(to_world) @ m3(bones[s["bone"]])
            corners = [tuple((to_canvas @ [x, y, 1])[:2]) for x, y in a["vertices"]]
            mask = Image.new("L", size)
            ImageDraw.Draw(mask).polygon(corners, fill=255)
            clip, clip_end = np.asarray(mask, np.float32)[..., None] / 255, a["end"]
            continue
        if (
            not a or color[3] <= 0 or abs(np.linalg.det(m3(bones[s["bone"]]))) < 1e-12
        ):  # clear, or scaled to nothing
            if s["name"] == clip_end:
                clip = clip_end = None
            continue
        pic = pictures[image_at(a, animation, t)]
        to_image = np.array(
            [[z, 0, a["width"] * z / 2], [0, -z, a["height"] * z / 2], [0, 0, 1]], np.float64
        )
        place = m3(matrix(a.get("x", 0), a.get("y", 0), a.get("rotation", 0), 1, 1))
        t3 = to_image @ np.linalg.inv(place) @ np.linalg.inv(m3(bones[s["bone"]])) @ to_world
        pic = pic.resize((max(1, round(a["width"] * z)), max(1, round(a["height"] * z))))
        mode = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
        layer = np.asarray(
            pic.transform(size, Image.Transform.AFFINE, tuple(t3[:2].ravel()), mode), np.float32
        )
        layer = layer / 255 * np.array(color, np.float32)
        alpha = layer[..., 3:4] if clip is None else layer[..., 3:4] * clip
        if s["name"] == clip_end:
            clip = clip_end = None
        # the canvas premultiplied while slots are drawn, straight again at the end
        if s.get("blend") == "additive":
            canvas[..., :3] = np.minimum(1, canvas[..., :3] + layer[..., :3] * alpha)
            canvas[..., 3:4] = np.maximum(canvas[..., 3:4], alpha)
        else:
            canvas[..., :3] = layer[..., :3] * alpha + canvas[..., :3] * (1 - alpha)
            canvas[..., 3:4] = alpha + canvas[..., 3:4] * (1 - alpha)
    canvas[..., :3] = np.minimum(1, canvas[..., :3] / np.maximum(canvas[..., 3:4], 1e-6))
    return Image.fromarray((canvas * 255 + 0.5).astype(np.uint8), "RGBA")
