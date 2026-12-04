"""Research 21's 2D-7: a UI panel's nine-slice (steps/nineslice.py) and its exports (steps/_engine2d's
godot_nine_patch and godot_style_box)."""

import json

import numpy as np
import pytest
from PIL import Image

from steps import nineslice
from steps._common import StepError

W, H, BORDER, CORNER = 64, 48, 6, 10
FRAME, INSIDE, ORNAMENT = (160, 100, 40, 255), (30, 30, 50, 255), (220, 180, 60, 255)


def _frame(grain=False) -> np.ndarray:
    """A panel: a 6 px border round a flat middle, a 10 px ornament in each corner (wider than the border, so the
    corners reach past it); `grain` paints the border with noise, as a generated wooden frame has."""
    a = np.zeros((H, W, 4), np.uint8)
    a[:] = FRAME
    if grain:
        noise = np.random.default_rng(0).integers(-40, 40, (H, W, 1))
        a[..., :3] = np.clip(a[..., :3].astype(int) + noise, 0, 255)
    a[BORDER:-BORDER, BORDER:-BORDER] = INSIDE
    for ys in (slice(0, CORNER), slice(H - CORNER, H)):
        for xs in (slice(0, CORNER), slice(W - CORNER, W)):
            a[ys, xs] = ORNAMENT
    return a


def _version(root, name, picture, step="concepts", pad=8):
    """A version holding `picture` cut out on a clear canvas `pad` px larger on every side."""
    d = root / name
    d.mkdir(parents=True)
    canvas = np.zeros((picture.shape[0] + 2 * pad, picture.shape[1] + 2 * pad, 4), np.uint8)
    canvas[pad:-pad, pad:-pad] = picture
    Image.fromarray(canvas).save(d / "image.png")
    meta = {
        "version": name,
        "asset_id": "panel",
        "step": step,
        "licenses": [],
        "outputs": {"image": "image.png"},
    }
    (d / "meta.json").write_text(json.dumps(meta))
    return d


def test_the_margins_of_a_drawn_frame_are_found_exactly():
    m, stretch, how = nineslice.find(Image.fromarray(_frame()))
    assert m == {"left": CORNER, "top": CORNER, "right": CORNER, "bottom": CORNER}
    assert (stretch, how) == ("stretch", "alike")
    # a grain border has no alike columns: the middle's end along the centre lines, its edges repeated
    m, stretch, how = nineslice.find(Image.fromarray(_frame(grain=True)))
    assert m == {"left": BORDER, "top": BORDER, "right": BORDER, "bottom": BORDER}
    assert (stretch, how) == ("tile_fit", "middle")


@pytest.mark.parametrize("stretch", ["stretch", "tile", "tile_fit"])
def test_drawn_at_three_sizes_it_keeps_its_corners(stretch):
    panel = Image.fromarray(_frame())
    m, c = {"left": CORNER, "top": CORNER, "right": CORNER, "bottom": CORNER}, CORNER
    for size in ((W, H), (3 * W, H), (2 * W, 5 * H)):
        out = np.asarray(nineslice.draw(panel, m, size, stretch))
        a = np.asarray(panel)
        assert out.shape[:2] == size[::-1]
        for ys, xs in (
            ((0, c), (0, c)),
            ((0, c), (-c, None)),
            ((-c, None), (0, c)),
            ((-c, None), (-c, None)),
        ):
            assert np.array_equal(out[slice(*ys), slice(*xs)], a[slice(*ys), slice(*xs)]), (
                size,
                ys,
                xs,
            )
        assert tuple(out[size[1] // 2, size[0] // 2]) == INSIDE  # the middle stays flat
        assert tuple(out[2, size[0] // 2]) == FRAME  # the top edge stays the border
    small = nineslice.draw(panel, m, (4, 4))  # never under its margins
    assert small.size == (2 * c, 2 * c)


def test_step_writes_the_panel_and_takes_given_margins(tmp_path):
    src = _version(tmp_path, "010_concepts", _frame())
    out = tmp_path / "020_nineslice"
    out.mkdir()
    r = nineslice.run("run", str(src), str(out), {})
    assert r["outputs"] == {
        "panel": "panel.png",
        "data": "nineslice.json",
        "preview": "preview.png",
        "report": "report.json",
    }
    assert Image.open(out / "panel.png").size == (W, H)  # trimmed to what is opaque
    data = json.loads((out / "nineslice.json").read_text())
    assert (
        data["margins"]["left"] == CORNER and data["stretch"] == "stretch" and not data["pixel_art"]
    )
    assert r["metrics"]["found"] == "alike" and r["metrics"]["least_size"] == [
        2 * CORNER,
        2 * CORNER,
    ]
    given = {"left": 12, "top": 11, "right": 12, "bottom": 11}
    r = nineslice.run("run", str(src), str(out), {"margins": given, "stretch": "tile"})
    assert (
        r["metrics"]["margins"] == given
        and r["metrics"]["found"] == "given"
        and r["metrics"]["stretch"] == "tile"
    )
    for bad in (
        {"margins": {"left": 40, "top": 1, "right": 40, "bottom": 1}},  # no middle left
        {"margins": {"left": 1}},
        {"stretch": "wrap"},
        {"key": "sheet"},
    ):
        with pytest.raises(StepError):
            nineslice.run("run", str(src), str(out), bad)


def test_godot_and_unreal_exports_carry_the_margins(tmp_path):
    from steps import export

    src = _version(tmp_path / "a", "010_pixelize", _frame(), step="pixelize")
    made = tmp_path / "a" / "020_nineslice"
    made.mkdir()
    r = nineslice.run("run", str(src), str(made), {})
    meta = {
        "version": "020_nineslice",
        "asset_id": "menu frame",
        "step": "nineslice",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (made / "meta.json").write_text(json.dumps(meta))
    out = tmp_path / "out"
    out.mkdir()
    files = export.run("run", str(made), str(out), {"profile": "godot-2d"})["outputs"]
    assert {"menu frame.png", "menu frame.tscn", "menu frame_style.tres", "README.txt"} <= set(
        files
    )
    scene = (out / "godot-2d" / "menu frame.tscn").read_text()
    assert (
        '[node name="menu_frame" type="NinePatchRect"]' in scene
        and "patch_margin_left = 10" in scene
    )
    assert (
        "texture_filter = 1" in scene and "axis_stretch_horizontal = 0" in scene
    )  # pixel art, stretched
    style = (out / "godot-2d" / "menu frame_style.tres").read_text()
    assert (
        '[gd_resource type="StyleBoxTexture"' in style and "texture_margin_bottom = 10.0" in style
    )
    export.run("run", str(made), str(out), {"profile": "unreal-2d"})
    sliced = json.loads((out / "unreal-2d" / "menu frame.nineslice.json").read_text())
    assert sliced["margins_px"]["top"] == 10 and sliced["margins_uv"] == {
        "left": round(10 / W, 4),
        "top": round(10 / H, 4),
        "right": round(10 / W, 4),
        "bottom": round(10 / H, 4),
    }
