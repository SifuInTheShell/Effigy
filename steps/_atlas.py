"""Texture atlases (research 21's 2D-3, research 20's Spine atlas: one packer): pictures packed into pages by
MaxRects (best short side fit, no rotation), each with an edge bleed (its border pixels repeated outward, so
filtering at its edge never reads a neighbour) and a gap; a page is cropped to the smallest power of two that
holds what is on it."""

import json

import numpy as np
from PIL import Image


def _place(free: list[list[int]], w: int, h: int) -> tuple[int, int, int] | None:
    """(score, x, y) of the free rect where a w x h rect leaves the least on its shorter side, None if none fits."""
    best = None
    for fx, fy, fw, fh in free:
        if fw >= w and fh >= h:
            score = (min(fw - w, fh - h), max(fw - w, fh - h), fy, fx)
            if best is None or score < best[0]:
                best = (score, fx, fy)
    return best and (best[0][0], best[1], best[2])


def _split(free: list[list[int]], x: int, y: int, w: int, h: int) -> list[list[int]]:
    """MaxRects: every free rect the placed one overlaps gives up to four maximal rects round it; then none inside
    another is kept."""
    out = []
    for fx, fy, fw, fh in free:
        if x >= fx + fw or x + w <= fx or y >= fy + fh or y + h <= fy:
            out.append([fx, fy, fw, fh])
            continue
        if x > fx:
            out.append([fx, fy, x - fx, fh])
        if x + w < fx + fw:
            out.append([x + w, fy, fx + fw - x - w, fh])
        if y > fy:
            out.append([fx, fy, fw, y - fy])
        if y + h < fy + fh:
            out.append([fx, y + h, fw, fy + fh - y - h])

    def inside(a, b):
        (ax, ay, aw, ah), (bx, by, bw, bh) = a, b
        return ax >= bx and ay >= by and ax + aw <= bx + bw and ay + ah <= by + bh

    keep = []
    for i, a in enumerate(out):  # a duplicate goes too, its first copy stays
        if not any(i != j and inside(a, b) and (a != b or j < i) for j, b in enumerate(out)):
            keep.append(a)
    return keep


def _pow2(n: int) -> int:
    return 1 << max(0, n - 1).bit_length()


def page_for(images: list[Image.Image], bleed: int = 2, gap: int = 2) -> int:
    """A rig's atlas page side: 2048 px (research 20 §10), 4096 when a picture does not fit one (a 2048 px wide
    background layer)."""
    return 2048 if all(max(im.size) + 2 * bleed + gap <= 2048 for im in images) else 4096


def pack(
    images: list[Image.Image], page: int = 2048, bleed: int = 1, gap: int = 1
) -> tuple[list[Image.Image], list[tuple[int, int, int]]]:
    """(pages, places): `places[k]` is (page, x, y) of `images[k]`'s top left on its page, its bleed round it.
    Largest first (ties in the given order), so the same pictures give the same atlas. A picture larger than a
    page (with its bleed) is refused. ponytail: no rotation (Godot's AtlasTexture has none; Spine's does), O(n x
    free rects) per picture, fine for the hundreds of frames a game's set holds."""
    border = 2 * bleed + gap
    for k, im in enumerate(images):
        if im.width + border > page or im.height + border > page:
            size = f"{im.width} x {im.height}"
            raise ValueError(f"picture {k} ({size}) does not fit a {page} px page")

    def larger(k: int) -> tuple[int, int, int]:
        return -max(images[k].size), -min(images[k].size), k

    order = sorted(range(len(images)), key=larger)
    frees: list[list[list[int]]] = []
    places: list[tuple[int, int, int]] = [(0, 0, 0)] * len(images)
    for k in order:
        w, h = images[k].width + border, images[k].height + border
        found = [(p, *spot) for p, free in enumerate(frees) if (spot := _place(free, w, h))]
        if not found:
            frees.append([[0, 0, page, page]])
            found = [(len(frees) - 1, *_place(frees[-1], w, h))]
        p, _, x, y = min(found, key=lambda f: (f[1], f[0]))
        frees[p] = _split(frees[p], x, y, w, h)
        places[k] = (p, x + bleed, y + bleed)
    pages = []
    for p in range(len(frees)):
        mine = [k for k in range(len(images)) if places[k][0] == p]
        right = max(places[k][1] + images[k].width + bleed for k in mine)
        bottom = max(places[k][2] + images[k].height + bleed for k in mine)
        canvas = np.zeros((_pow2(bottom), _pow2(right), 4), np.uint8)
        for k in mine:
            pad = ((bleed, bleed), (bleed, bleed), (0, 0))
            a = np.pad(np.asarray(images[k].convert("RGBA")), pad, "edge")
            _, x, y = places[k]
            canvas[y - bleed : y - bleed + a.shape[0], x - bleed : x - bleed + a.shape[1]] = a
        pages.append(Image.fromarray(canvas, "RGBA"))
    return pages, places


def write_set(
    sheets: list[tuple[str, Image.Image, dict]], out, name: str, page: int = 2048
) -> list[str]:
    """Research 21's 2D-3: the frames of several sprite sheets ((asset, sheet, its Aseprite json-array data)),
    each trimmed to what is opaque in it, packed into one atlas in the folder `out`: `<name>_<k>.png` pages,
    `<asset>.tres` per sheet (a Godot `SpriteFrames` on the pages, a trimmed frame put back in place by its
    AtlasTexture's margin), `<name>.json` (every frame's page, place, trim and duration, and the tags). Returns
    the files written. ponytail: equal frames are packed twice, dedupe when a set's atlas runs to more pages."""
    from steps import _engine2d

    pictures, owner = [], []
    for asset, sheet, data in sheets:
        rgba = sheet.convert("RGBA")
        for k, f in enumerate(data["frames"]):
            r = f["frame"]
            cell = rgba.crop((r["x"], r["y"], r["x"] + r["w"], r["y"] + r["h"]))
            # an empty frame keeps one clear pixel
            box = cell.getchannel("A").getbbox() or (0, 0, 1, 1)
            pictures.append(cell.crop(box))
            owner.append((asset, k, box))
    pages, places = pack(pictures, page)
    files = [f"{name}_{p}.png" for p in range(len(pages))]
    for f, im in zip(files, pages, strict=True):
        im.save(out / f)
    plain = {"pages": list(files), "assets": {}}
    for asset, _, data in sheets:
        rows, godot = [], []
        for i in (i for i, o in enumerate(owner) if o[0] == asset):
            _, k, (x0, y0, x1, y1) = owner[i]
            p, x, y = places[i]
            full, ms = data["frames"][k]["frame"], data["frames"][k]["duration"]
            rect = {"x": x, "y": y, "w": x1 - x0, "h": y1 - y0}
            source = {"x": x0, "y": y0, "w": full["w"], "h": full["h"]}
            rows.append({"page": p, "frame": rect, "source": source, "duration": ms})
            margin = [x0, y0, full["w"] - rect["w"], full["h"] - rect["h"]]
            godot.append({"frame": rect, "duration": ms, "page": p, "margin": margin})
        tags = data["meta"].get("frameTags", [])
        plain["assets"][asset] = {"frames": rows, "frameTags": tags}
        tres = _engine2d.godot_sprite_frames(
            {"frames": godot, "meta": data["meta"]}, files[: len(pages)]
        )
        (out / f"{asset}.tres").write_text(tres, encoding="utf-8")
        files.append(f"{asset}.tres")
    (out / f"{name}.json").write_text(json.dumps(plain, indent=1), encoding="utf-8")
    assets = ", ".join(a for a, _, _ in sheets)
    readme = ATLAS_README.format(name=name, pages=len(pages), assets=assets)
    (out / "README.txt").write_text(readme, encoding="utf-8")
    return [*files, f"{name}.json", "README.txt"]


ATLAS_README = """{name}: one atlas of {pages} page(s) for {assets} (Effigy's set export)

Godot 4: copy this folder into your project. Each <asset>.tres is a SpriteFrames whose frames lie on the shared
pages {name}_<k>.png: set it on an AnimatedSprite2D (for pixel art, Nearest filtering and the pixel-perfect
project settings of a godot-2d export's README). The frames were trimmed to what is opaque in them; their
AtlasTexture margins put each one back where it stood in its sprite, so the sprites play as they did.

Other engines: {name}.json lists every frame: its page, its place on it ("frame"), where that sat in the full
frame and the full frame's size ("source"), its milliseconds, and each sprite's tags (Aseprite's frameTags).
"""
