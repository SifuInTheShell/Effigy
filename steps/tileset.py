"""Tilesets with transitions (research 21's 2D-5, 2026-12-03): two seamless tiles become Godot's "Match Corners"
terrain set, the 16 tiles of every way four corners can be one terrain or the other.

op run on a tile version (a `tile` output: `concepts` op `tile`, or its pixel art) → tileset.png (4 x 4 tiles),
tileset.json ({"size", "names", "empty" (no second terrain), "mode", "tiles": [{"x", "y", "corners": [tl, tr, bl,
br]}]}, 0 the first terrain, 1 the second), preview.png (a painted sample map), report.json. params: {other: a version of this asset with a tile (the
second terrain; null: empty, the first terrain's edge against nothing), names: ["a", "b"] (the terrains' names in
Godot), edge: 0.15 (how ragged the border is, 0-0.3), feather: 0.06 (how soft, 0-0.2; pixel art is hard), seed}.

A tile is the first terrain where its corner field is under a half and the second where it is over: the field is
the four corners' bits blended across the tile, plus noise that repeats every tile, so two tiles that share a
corner meet in the same border on both sides of their edge (and every tile's own edges stay where the two
terrains' seamless tiles join). The `export` profile `godot-2d` writes a TileSet with every tile's corner bits set:
a TileMapLayer paints with it in terrain mode at once. ponytail: the border is a cut along the field; drawing it
again by Z-Image's inpaint (M54's mend) is research 21's next step, judged on the GPU.
"""

import json
import re
from pathlib import Path

import numpy as np
from PIL import Image

from steps import _pixel
from steps._common import StepError, main, progress

CORNERS = ("top_left_corner", "top_right_corner", "bottom_left_corner", "bottom_right_corner")
PIXEL_STEPS = ("pixelize",)


def bits(index: int) -> tuple[int, int, int, int]:
    """Tile `index`'s corners (tl, tr, bl, br): its bits 1, 2, 4, 8; its place in the 4 x 4 atlas is index % 4, index // 4."""
    return index & 1, index >> 1 & 1, index >> 2 & 1, index >> 3 & 1


def noise(size: int, seed: int, amount: float) -> np.ndarray:
    """Noise that repeats every `size` pixels both ways (sines of whole periods across the tile), zero mean, at
    most about `amount`."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:size, :size] / size
    out = np.zeros((size, size))
    for k, (fx, fy) in enumerate(((1, 0), (0, 1), (1, 1), (2, 1), (1, 2), (3, 2), (2, 3))):
        out += np.sin(2 * np.pi * (fx * x + fy * y) + rng.uniform(0, 2 * np.pi)) / (1 + k / 2)
    return out / np.abs(out).max() * amount


def mask(corners: tuple[int, ...], size: int, ragged: np.ndarray, feather: float) -> np.ndarray:
    """The second terrain's share (0-1) over a tile with these corners: the bilinear field of the bits at the
    pixels' middles, plus the repeating noise, through a smoothstep `feather` wide round a half (a step at 0)."""
    tl, tr, bl, br = corners
    v, u = (np.mgrid[:size, :size] + 0.5) / size
    field = tl * (1 - u) * (1 - v) + tr * u * (1 - v) + bl * (1 - u) * v + br * u * v
    if min(corners) == max(corners):
        return np.full(
            (size, size), float(corners[0])
        )  # one terrain: the noise never reaches across
    w = field + ragged
    if feather <= 0:
        return (w > 0.5).astype(np.float64)
    t = np.clip((w - 0.5 + feather) / (2 * feather), 0, 1)
    return t * t * (3 - 2 * t)


def joint_ratio(left: np.ndarray, right: np.ndarray) -> float:
    """How hard the step is where `right` follows `left`: the mean grey step across the joint over the strongest
    step between neighbouring columns inside either (as `_pixel.seam_ratio` measures a tile's own wrap)."""
    a, b = (t[..., :3].astype(np.float32).mean(-1) for t in (left, right))
    inside = max(
        np.abs(np.diff(a, axis=1)).mean(0).max(), np.abs(np.diff(b, axis=1)).mean(0).max(), 1e-6
    )
    return float(np.abs(a[:, -1] - b[:, 0]).mean() / inside)


def build(first: np.ndarray, second: np.ndarray | None, p: dict, pixel: bool) -> list[np.ndarray]:
    """The 16 tiles (RGBA), index order (`bits`)."""
    size = first.shape[0]
    second = np.zeros_like(first) if second is None else second
    ragged = noise(size, int(p["seed"]), float(p["edge"]))
    feather = 0.0 if pixel else float(p["feather"])
    tiles = []
    for i in range(16):
        m = mask(bits(i), size, ragged, feather)[..., None]
        tiles.append(np.round(first * (1 - m) + second * m).astype(np.uint8))
    return tiles


def _tile(d: Path) -> tuple[np.ndarray, bool]:
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    outs = meta.get("outputs", {})
    if "tile" not in outs:
        raise StepError(
            "missing_input", f"{meta['version']} has no seamless tile (concepts op tile)"
        )
    return np.asarray(Image.open(d / outs["tile"]).convert("RGBA")), meta.get("step") in PIXEL_STEPS


def run(op, in_dir, out_dir, params):
    if op not in ("run", "generate"):
        raise StepError("bad_params", f"unknown op {op!r} (run)")
    if not in_dir:
        raise StepError("missing_input", "tileset needs a tile version")
    p = {"other": None, "names": ["a", "b"], "edge": 0.15, "feather": 0.06, "seed": 0} | params
    names = p["names"]
    if not (
        (p["other"] is None or re.fullmatch(r"\d{3}_[a-z0-9_]+", str(p["other"])))
        and isinstance(names, list)
        and len(names) == 2
        and all(isinstance(n, str) and 0 < len(n) <= 32 and n.isprintable() for n in names)
        and 0 <= float(p["edge"]) <= 0.3
        and 0 <= float(p["feather"]) <= 0.2
    ):
        raise StepError(
            "bad_params", f"bad tileset params: {params} (other: a version name of this asset)"
        )
    first, pixel = _tile(Path(in_dir))
    if first.shape[0] != first.shape[1]:
        raise StepError("missing_input", "the tile is not square")
    second = None
    if p["other"]:
        other = Path(in_dir).parent / p["other"]
        if not (other / "meta.json").is_file():
            raise StepError("missing_input", f"no version {p['other']} beside this one")
        second, pixel_b = _tile(other)
        pixel = pixel and pixel_b
        if second.shape != first.shape:
            mode = Image.Resampling.NEAREST if pixel else Image.Resampling.LANCZOS
            second = np.asarray(Image.fromarray(second).resize(first.shape[1::-1], mode))
    progress(0.3, "the 16 corner tiles")
    tiles = build(first, second, p, pixel)
    size, out = first.shape[0], Path(out_dir)
    sheet = np.zeros((4 * size, 4 * size, 4), np.uint8)
    rows = []
    for i, t in enumerate(tiles):
        x, y = i % 4, i // 4
        sheet[y * size : (y + 1) * size, x * size : (x + 1) * size] = t
        rows.append({"x": x, "y": y, "corners": list(bits(i))})
    Image.fromarray(sheet).save(out / "tileset.png")
    data = {
        "size": size,
        "names": names,
        "empty": second is None,
        "mode": "match_corners",
        "tiles": rows,
    }
    (out / "tileset.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    # every pair that may meet side by side or one over the other: its joint as hard as the tiles' own lines
    worst = 0.0
    for a in range(16):
        for b in range(16):
            ta, tb = bits(a), bits(b)
            if (ta[1], ta[3]) == (tb[0], tb[2]):  # a's right corners are b's left ones
                worst = max(worst, joint_ratio(tiles[a], tiles[b]))
            if (ta[2], ta[3]) == (tb[0], tb[1]):  # a's bottom corners are b's top ones
                worst = max(
                    worst, joint_ratio(tiles[a].transpose(1, 0, 2), tiles[b].transpose(1, 0, 2))
                )
    preview = _preview(tiles, size)
    preview.save(out / "preview.png")
    report = {
        "size": size,
        "tiles": 16,
        "names": names,
        "joint_ratio": round(worst, 3),
        "pass": worst <= 1.1,
        "seam_ratio": round(_pixel.seam_ratio(first), 3),
        "pixel_art": pixel,
    }
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    outputs = {
        "tileset": "tileset.png",
        "data": "tileset.json",
        "preview": "preview.png",
        "report": "report.json",
    }
    return {"outputs": outputs, "metrics": report}


def _preview(tiles: list[np.ndarray], size: int) -> Image.Image:
    """An 8 x 6 map painted with the set: a blob of the second terrain in the first, each cell the tile whose
    corners the blob's corner points give, as Godot's terrain painter picks them."""
    grid = np.zeros((7, 9), int)  # corner points
    grid[2:5, 2:7] = 1
    grid[1, 4] = grid[5, 3] = 1
    canvas = np.zeros((6 * size, 8 * size, 4), np.uint8)
    for y in range(6):
        for x in range(8):
            i = grid[y, x] | grid[y, x + 1] << 1 | grid[y + 1, x] << 2 | grid[y + 1, x + 1] << 3
            canvas[y * size : (y + 1) * size, x * size : (x + 1) * size] = tiles[i]
    picture = Image.fromarray(canvas)
    return picture.resize((min(1024, picture.width), round(min(1024, picture.width) * 6 / 8)))


if __name__ == "__main__":
    main(run)
