"""Research 20's Spine export (SP1): a `rig2d.json` as Spine 4.2's skeleton JSON and its atlas text. Our own writer
of the documented formats (esotericsoftware.com/spine-json-format, the atlas's text); never Spine's code (research
20 §4). Spine is y up, rotations in degrees counter-clockwise, times in seconds, colours rrggbbaa; a rotate key is
added to the setup rotation, a translate key to the setup place, a scale key multiplies the setup scale (as in
rig2d). A key's curve runs to the next key: "stepped", or per value channel a Bezier's two handles in absolute
time and value (4.0 and later). Spine has no loop flag in its data: the game plays a clip looping or not. A
clipping attachment (SP2's shine) is Spine's own: its polygon's vertices in the slot's bone frame, its end slot.
Events (SP4): each named once at the top, keyed in the animations' event timelines. A sequence (SP4's part 2):
the region's `path` the frames' common name and a `sequence` {count, start 0, digits 2, setup 0}, so Spine's
regions are path + 00, 01, ...; every animation plays it with one key on its `attachments` → skin → slot →
attachment `sequence` timeline (mode, index: the first frame, delay: 1 / fps). Sequences are not in the 3.8 page
above: their format is Spine 4.2's runtime reader's (SkeletonJson.readSequence, readAnimation)."""

from pathlib import Path

from steps import _rig2d

VERSION = "4.2.00"
BONE_FIELDS = (("length", "length", 0), ("x", "x", 0), ("y", "y", 0), ("rotation", "rotation", 0))
BONE_FIELDS += (("scale_x", "scaleX", 1), ("scale_y", "scaleY", 1))


def region(image: str) -> str:
    """An attachment's region in the atlas: its picture's file name without the extension."""
    return Path(image).stem


def _hex(color: list[float]) -> str:
    return "".join(f"{round(max(0.0, min(1.0, v)) * 255):02x}" for v in color)


def _curve(key: dict, after: dict | None):
    """Spine's curve of the segment from `key` to `after`: None for linear (the default), "stepped", or the
    Bezier's handles per channel [t1, v1, t2, v2, ...] in absolute time and value."""
    c = key.get("curve", "linear")
    if c == "linear" or after is None:
        return None
    if c == "stepped":
        return "stepped"
    t0, t1 = key["time"], after["time"]
    v0 = key["value"] if isinstance(key["value"], list) else [key["value"]]
    v1 = after["value"] if isinstance(after["value"], list) else [after["value"]]
    out = []
    for a, b in zip(v0, v1, strict=True):
        out += [
            t0 + c[0] * (t1 - t0),
            a + c[1] * (b - a),
            t0 + c[2] * (t1 - t0),
            a + c[3] * (b - a),
        ]
    return [round(v, 5) for v in out]


def _keys(keys: list[dict], write) -> list[dict]:
    rows = []
    for i, k in enumerate(keys):
        row = {"time": k["time"]} | write(k["value"])
        if (c := _curve(k, keys[i + 1] if i + 1 < len(keys) else None)) is not None:
            row["curve"] = c
        rows.append(row)
    return rows


def _bounds(rig: dict) -> tuple[float, float, float, float]:
    """The setup pose's box over every region it shows (x, y, width, height), for the skeleton's own box: a slot
    clear in it (the glow, the shine's band waiting beside the symbol) does not count."""
    bones, xs, ys = _rig2d.world(rig, _rig2d.local_pose(rig, None, 0.0)), [], []
    owner = {s["name"]: s["bone"] for s in rig["slots"]}
    clear = {s["name"] for s in rig["slots"] if s.get("color", [1.0] * 4)[3] <= 0}
    for slot, atts in rig.get("attachments", {}).items():
        for a in atts.values():
            if a.get("type") == "clipping" or slot in clear:
                continue
            m = _rig2d.compose(
                bones[owner[slot]],
                _rig2d.matrix(a.get("x", 0), a.get("y", 0), a.get("rotation", 0), 1, 1),
            )
            for u in (-a["width"] / 2, a["width"] / 2):
                for v in (-a["height"] / 2, a["height"] / 2):
                    xs.append(m[0] * u + m[1] * v + m[4])
                    ys.append(m[2] * u + m[3] * v + m[5])
    if not xs:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def skeleton(rig: dict, images: str = "./images/") -> dict:
    """The skeleton JSON (a dict to dump) of `rig`; `images` where the editor's Import Data finds the pictures."""
    bones = []
    for b in rig["bones"]:
        row = {"name": b["name"]} | ({"parent": b["parent"]} if b.get("parent") else {})
        row |= {
            spine: b[key] for key, spine, default in BONE_FIELDS if b.get(key, default) != default
        }
        bones.append(row)
    slots = []
    for s in rig["slots"]:
        row = {"name": s["name"], "bone": s["bone"]}
        if s.get("attachment"):
            row["attachment"] = s["attachment"]
        if (color := _hex(s.get("color", [1.0, 1.0, 1.0, 1.0]))) != "ffffffff":
            row["color"] = color
        if s.get("blend", "normal") != "normal":
            row["blend"] = s["blend"]
        slots.append(row)
    skin: dict[str, dict] = {}
    for slot, atts in rig.get("attachments", {}).items():
        for name, a in atts.items():
            if a.get("type") == "clipping":
                flat = [round(v, 2) for xy in a["vertices"] for v in xy]
                skin.setdefault(slot, {})[name] = {
                    "type": "clipping",
                    "end": a["end"],
                    "vertexCount": len(a["vertices"]),
                    "vertices": flat,
                }
                continue
            row = {
                "x": a.get("x", 0),
                "y": a.get("y", 0),
                "width": a["width"],
                "height": a["height"],
            }
            if a.get("rotation"):
                row["rotation"] = a["rotation"]
            if seq := a.get("sequence"):
                row["path"] = region(seq["frames"][0])[:-2]
                row["sequence"] = {"count": len(seq["frames"]), "start": 0, "digits": 2}
            elif region(a["image"]) != name:
                row["path"] = region(a["image"])
            skin.setdefault(slot, {})[name] = row
    animations = {}
    for name, an in rig.get("animations", {}).items():
        out: dict = {}
        for bone, timelines in an.get("bones", {}).items():
            for timeline, keys in timelines.items():
                write = (
                    (lambda v: {"value": v})
                    if timeline == "rotate"
                    else (lambda v: {"x": v[0], "y": v[1]})
                )
                out.setdefault("bones", {}).setdefault(bone, {})[timeline] = _keys(keys, write)
        for slot, timelines in an.get("slots", {}).items():
            out.setdefault("slots", {})[slot] = {
                "rgba": _keys(timelines["color"], lambda v: {"color": _hex(v)})
            }
        for s in rig["slots"]:  # a sequence plays in every clip, from its start
            if (
                seq := rig.get("attachments", {})
                .get(s["name"], {})
                .get(s.get("attachment") or "", {})
                .get("sequence")
            ):
                key = {
                    "mode": seq.get("mode", "loop"),
                    "index": seq.get("start", 0),
                    "delay": round(1 / seq["fps"], 6),
                }
                out.setdefault("attachments", {}).setdefault("default", {}).setdefault(
                    s["name"], {}
                )[s["attachment"]] = {"sequence": [key]}
        if an.get("events"):
            out["events"] = [{"time": e["time"], "name": e["name"]} for e in an["events"]]
        animations[name] = out
    events = sorted(
        {e["name"] for an in rig.get("animations", {}).values() for e in an.get("events", [])}
    )
    x, y, w, h = _bounds(rig)
    head = {
        "spine": VERSION,
        "x": round(x, 2),
        "y": round(y, 2),
        "width": round(w, 2),
        "height": round(h, 2),
    }
    return {
        "skeleton": head | {"images": images, "audio": ""},
        "bones": bones,
        "slots": slots,
        "skins": [{"name": "default", "attachments": skin}],
        **({"events": {e: {} for e in events}} if events else {}),
        "animations": animations,
    }


def atlas(
    pages: list[tuple[str, tuple[int, int]]],
    regions: list[tuple[str, int, int, int, int, int]],
    pma=False,
) -> str:
    """Spine's atlas text: per page its file, size and filter (and `pma: true` for premultiplied alpha), then its
    regions' bounds (x, y from the page's top left, width, height)."""
    blocks = []
    for p, (file, (w, h)) in enumerate(pages):
        lines = [file, f"size: {w}, {h}", "filter: Linear, Linear"] + (["pma: true"] if pma else [])
        for name, page, x, y, rw, rh in regions:
            if page == p:
                lines += [name, f"bounds: {x}, {y}, {rw}, {rh}"]
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks) + "\n"
