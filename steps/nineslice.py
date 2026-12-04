"""A UI panel's nine-slice (research 21's 2D-7, 2026-12-03): a frame picture whose corners stay as they are and whose
edges and middle stretch or repeat, as Godot's NinePatchRect and StyleBoxTexture and Unreal's Box brush draw it.

op run on a version with a picture (`image`, or `key` one of its `image_<k>`: a `brief` category `ui` cut out, pixel
art, an upload) → panel.png (the picture trimmed to what is opaque), nineslice.json ({"size": [w, h], "margins":
{"left", "top", "right", "bottom"} (px), "stretch": stretch | tile | tile_fit, "pixel_art"}), preview.png (the panel
at its own size with its margins marked, then wide and large), report.json. params: {margins: null (found) or
{"left", "top", "right", "bottom"} (px, the user's), stretch: auto | stretch | tile | tile_fit, tolerance: 8 (grey
levels two columns may differ by and still count as one), size: 256 (px, the longer side a smooth picture is
scaled down to; 0 keeps it; pixel art keeps its pixels), key}.

The margins: the widest band of columns (and of rows) that are all alike, nearest the middle, is the part that
stretches; what lies outside it is the corners and edges. A picture with no such band (a painted frame whose border
has grain) takes its margins where the flat middle ends along the centre lines, and repeats its edges (tile_fit)
instead of stretching them. ponytail: one middle band per axis; a frame with an ornament in the middle of an edge
needs two (Godot has none either: a 3 x 3 grid is all it draws).
"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from steps._common import StepError, main, progress

PIXEL_STEPS = ("pixelize", "sprites")
SIDES = ("left", "top", "right", "bottom")
STRETCH = ("stretch", "tile", "tile_fit")
MIDDLE_TOLERANCE = (
    4  # times the tolerance: how far the flat middle's colour may wander before the border begins
)


def _band(diffs: np.ndarray, tolerance: float, least: int) -> tuple[int, int] | None:
    """The widest run of lines that are all alike (`diffs[i]`: line i against line i + 1), nearest the middle on a
    tie: (its first line, the line after its last), or None under `least` lines."""
    n, best, start = len(diffs) + 1, None, None
    for i, same in enumerate([*(diffs <= tolerance), False]):
        if same and start is None:
            start = i
        elif not same and start is not None:
            run = (start, i + 1)  # lines start..i are alike
            score = (run[1] - run[0], -abs(run[0] + run[1] - n))
            if best is None or score > best[0]:
                best = (score, run)
            start = None
    return best[1] if best and best[1][1] - best[1][0] >= least else None


def _premultiplied(panel: Image.Image) -> np.ndarray:
    a = np.asarray(panel, np.float32)
    return np.dstack([a[..., :3] * a[..., 3:] / 255, a[..., 3:]])


def find(panel: Image.Image, tolerance: float = 8) -> tuple[dict, str, str]:
    """(margins, stretch, how they were found: "alike" or "middle")."""
    a = _premultiplied(panel)
    h, w = a.shape[:2]
    cols = (
        np.abs(np.diff(a, axis=1)).mean(2).max(0)
    )  # column x against x + 1, the most any row differs
    rows = np.abs(np.diff(a, axis=0)).mean(2).max(1)
    x, y = _band(cols, tolerance, max(2, w // 8)), _band(rows, tolerance, max(2, h // 8))
    if x and y:
        return (
            {"left": x[0], "top": y[0], "right": w - x[1], "bottom": h - y[1]},
            "stretch",
            "alike",
        )
    # no alike band: the flat middle, walked out from the centre along the centre lines until the border begins
    centre = a[h // 2, w // 2]
    off = np.abs(a - centre).mean(2) > MIDDLE_TOLERANCE * tolerance
    row, col = off[h // 2], off[:, w // 2]
    left = int(np.flatnonzero(row[: w // 2])[-1]) + 1 if row[: w // 2].any() else w // 4
    right = w - (w // 2 + int(np.flatnonzero(row[w // 2 :])[0])) if row[w // 2 :].any() else w // 4
    top = int(np.flatnonzero(col[: h // 2])[-1]) + 1 if col[: h // 2].any() else h // 4
    bottom = h - (h // 2 + int(np.flatnonzero(col[h // 2 :])[0])) if col[h // 2 :].any() else h // 4
    return {"left": left, "top": top, "right": right, "bottom": bottom}, "tile_fit", "middle"


def _fill(piece: Image.Image, size: tuple[int, int], stretch: str, nearest: bool) -> Image.Image:
    """`piece` over `size`: stretched, repeated from its corner (tile), or repeated a whole number of times and
    then fitted (tile_fit), as Godot draws a nine-patch's edges and middle."""
    mode = Image.Resampling.NEAREST if nearest else Image.Resampling.BILINEAR
    if stretch == "stretch" or piece.size == size:
        return piece.resize(size, mode)
    pw, ph = piece.size
    if stretch == "tile_fit":
        nx, ny = max(1, round(size[0] / pw)), max(1, round(size[1] / ph))
        whole = _fill(piece, (nx * pw, ny * ph), "tile", nearest)
        return whole.resize(size, mode)
    out = Image.new("RGBA", size)
    for y in range(0, size[1], ph):
        for x in range(0, size[0], pw):
            out.paste(piece, (x, y))
    return out


def draw(
    panel: Image.Image, m: dict, size: tuple[int, int], stretch: str = "stretch", nearest=False
) -> Image.Image:
    """The nine-slice of `panel` at `size` (at least its margins): the corners copied, the edges and middle filled."""
    w, h = panel.size
    width, height = max(size[0], m["left"] + m["right"]), max(size[1], m["top"] + m["bottom"])
    xs = ((0, m["left"], 0, m["left"]), (m["left"], w - m["right"], m["left"], width - m["right"]))
    xs += ((w - m["right"], w, width - m["right"], width),)
    ys = ((0, m["top"], 0, m["top"]), (m["top"], h - m["bottom"], m["top"], height - m["bottom"]))
    ys += ((h - m["bottom"], h, height - m["bottom"], height),)
    out = Image.new("RGBA", (width, height))
    for sx0, sx1, dx0, dx1 in xs:
        for sy0, sy1, dy0, dy1 in ys:
            if min(sx1 - sx0, sy1 - sy0, dx1 - dx0, dy1 - dy0) <= 0:
                continue
            piece = panel.crop((sx0, sy0, sx1, sy1))
            out.paste(_fill(piece, (dx1 - dx0, dy1 - dy0), stretch, nearest), (dx0, dy0))
    return out


def _picture(in_dir: Path, key: str | None) -> tuple[Image.Image, bool]:
    meta = json.loads((in_dir / "meta.json").read_text(encoding="utf-8"))
    outs, key = meta.get("outputs", {}), key or "image"
    if not re.fullmatch(r"image(_\d+)?", key) or key not in outs:
        raise StepError(
            "missing_input",
            f"{meta['version']} has no picture {key!r} (a sheet of frames: pick one)",
        )
    return Image.open(in_dir / outs[key]).convert("RGBA"), meta.get("step") in PIXEL_STEPS


def _preview(panel: Image.Image, m: dict, stretch: str, nearest: bool) -> Image.Image:
    """The panel at its own size with its margins in magenta, then 2.5 times as wide, then twice as large."""
    w, h = panel.size
    marked = panel.copy()
    pen = ImageDraw.Draw(marked)
    for x in (m["left"], w - m["right"] - 1):
        pen.line([(x, 0), (x, h - 1)], fill=(255, 0, 255, 255))
    for y in (m["top"], h - m["bottom"] - 1):
        pen.line([(0, y), (w - 1, y)], fill=(255, 0, 255, 255))
    shown = [
        marked,
        *(draw(panel, m, size, stretch, nearest) for size in ((round(2.5 * w), h), (2 * w, 2 * h))),
    ]
    gap = max(8, w // 16)
    y, x = np.indices(
        (max(s.height for s in shown) + 2 * gap, sum(s.width for s in shown) + 4 * gap)
    )
    grey = 200 - 40 * ((y // 8 + x // 8) % 2)  # a checker under the see-through parts
    canvas = Image.fromarray(
        np.dstack([grey, grey, grey, np.full_like(grey, 255)]).astype(np.uint8)
    )
    x = gap
    for s in shown:
        canvas.alpha_composite(s, (x, gap))
        x += s.width + gap
    return canvas


def run(op, in_dir, out_dir, params):
    if op not in ("run", "generate"):
        raise StepError("bad_params", f"unknown op {op!r} (run)")
    if not in_dir:
        raise StepError("missing_input", "nineslice needs a version with a picture")
    p = {"margins": None, "stretch": "auto", "tolerance": 8, "size": 256, "key": None} | params
    given = p["margins"]
    if not (
        (given is None or isinstance(given, dict) and set(given) == set(SIDES))
        and all(isinstance(v, int) and v >= 0 for v in (given or {}).values())
        and p["stretch"] in ("auto", *STRETCH)
        and 0 <= float(p["tolerance"]) <= 64
        and isinstance(p["size"], int)
        and (p["size"] == 0 or 16 <= p["size"] <= 2048)
    ):
        raise StepError(
            "bad_params", f"bad nineslice params: {params} (margins: {{{', '.join(SIDES)}}} in px)"
        )
    picture, pixel = _picture(Path(in_dir), p["key"])
    panel = picture.crop(picture.getchannel("A").getbbox() or (0, 0, *picture.size))
    if p["size"] and not pixel and max(panel.size) > p["size"]:
        f = p["size"] / max(panel.size)
        panel = panel.resize(
            (max(1, round(panel.width * f)), max(1, round(panel.height * f))),
            Image.Resampling.LANCZOS,
        )
    w, h = panel.size
    progress(0.3, "margins")
    margins, stretch, how = find(panel, float(p["tolerance"]))
    if given:
        margins, how = dict(given), "given"
    if margins["left"] + margins["right"] >= w or margins["top"] + margins["bottom"] >= h:
        raise StepError("bad_params", f"the margins {margins} leave no middle in a {w} x {h} panel")
    stretch = stretch if p["stretch"] == "auto" else p["stretch"]
    out = Path(out_dir)
    panel.save(out / "panel.png")
    data = {"size": [w, h], "margins": margins, "stretch": stretch, "pixel_art": pixel}
    (out / "nineslice.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    _preview(panel, margins, stretch, pixel).save(out / "preview.png")
    report = data | {
        "found": how,
        "least_size": [margins["left"] + margins["right"], margins["top"] + margins["bottom"]],
    }
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    outputs = {
        "panel": "panel.png",
        "data": "nineslice.json",
        "preview": "preview.png",
        "report": "report.json",
    }
    return {"outputs": outputs, "metrics": report}


if __name__ == "__main__":
    main(run)
