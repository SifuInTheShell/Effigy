"""Research 21's 2D-5: two seamless tiles into Godot's Match Corners terrain set (steps/tileset.py), its TileSet
export (steps/_engine2d.godot_terrain_tileset)."""

import json

import numpy as np
import pytest
from PIL import Image

from steps import export, tileset
from steps._common import StepError

SIZE = 32


def _seamless(colour, phase=0.0):
    """A seamless tile: a colour shaded by whole-period sines, so its wrap is one more of its own lines."""
    y, x = np.mgrid[:SIZE, :SIZE] / SIZE
    shade = 0.8 + 0.2 * np.sin(2 * np.pi * (x + 2 * y) + phase)
    rgb = np.clip(np.array(colour)[None, None] * shade[..., None], 0, 255)
    return np.dstack([rgb, np.full((SIZE, SIZE), 255.0)]).astype(np.uint8)


def _version(root, name, picture, asset="ground", step="concepts"):
    d = root / name
    d.mkdir(parents=True)
    Image.fromarray(picture).save(d / "tile.png")
    meta = {
        "version": name,
        "asset_id": asset,
        "step": step,
        "licenses": [],
        "outputs": {"tile": "tile.png"},
    }
    (d / "meta.json").write_text(json.dumps(meta))
    return d


def test_the_sixteen_tiles_and_their_corners():
    a, b = _seamless((60, 160, 60)), _seamless((150, 100, 50), 1.0)
    tiles = tileset.build(a, b, {"seed": 1, "edge": 0.15, "feather": 0.06}, False)
    assert len(tiles) == 16 and tileset.bits(6) == (0, 1, 1, 0)
    assert np.array_equal(tiles[0], a) and np.array_equal(
        tiles[15], b
    )  # one terrain: the tile itself
    m = tileset.mask((0, 0, 0, 1), SIZE, tileset.noise(SIZE, 1, 0.15), 0.06)
    assert m[0, 0] == 0 and m[-1, -1] == 1  # the second terrain at its corner only
    n = tileset.noise(SIZE, 3, 0.2)
    assert abs(n).max() <= 0.2 + 1e-9
    # it repeats every tile: across the wrap it steps no more than between neighbouring columns inside
    for g in (n, n.T):
        assert np.abs(g[:, 0] - g[:, -1]).max() <= np.abs(np.diff(g, axis=1)).max() + 1e-9


def test_step_writes_the_set_and_its_joints_hold(tmp_path):
    first = _version(tmp_path, "010_concepts", _seamless((60, 160, 60)))
    _version(tmp_path, "020_concepts", _seamless((150, 100, 50), 1.0))
    out = tmp_path / "030_tileset"
    out.mkdir()
    r = tileset.run(
        "run",
        str(first),
        str(out),
        {"other": "020_concepts", "names": ["grass", "dirt"], "seed": 2},
    )
    assert r["outputs"] == {
        "tileset": "tileset.png",
        "data": "tileset.json",
        "preview": "preview.png",
        "report": "report.json",
    }
    assert Image.open(out / "tileset.png").size == (4 * SIZE, 4 * SIZE)
    data = json.loads((out / "tileset.json").read_text())
    assert data["names"] == ["grass", "dirt"] and not data["empty"] and len(data["tiles"]) == 16
    assert data["tiles"][6] == {"x": 2, "y": 1, "corners": [0, 1, 1, 0]}
    assert r["metrics"]["pass"], r["metrics"][
        "joint_ratio"
    ]  # every pair that meets joins as its own lines do
    for bad in ({"other": "../x"}, {"names": ["only"]}, {"edge": 0.5}, {"other": "099_none"}):
        with pytest.raises(StepError):
            tileset.run("run", str(first), str(out), bad)


def test_godot_tileset_has_every_corner_bit(tmp_path):
    first = _version(tmp_path / "a", "010_concepts", _seamless((60, 160, 60)))
    _version(tmp_path / "a", "020_concepts", _seamless((150, 100, 50), 1.0))
    made = tmp_path / "a" / "030_tileset"
    made.mkdir()
    r = tileset.run(
        "run", str(first), str(made), {"other": "020_concepts", "names": ["grass", "dirt"]}
    )
    meta = {
        "version": "030_tileset",
        "asset_id": "ground",
        "step": "tileset",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (made / "meta.json").write_text(json.dumps(meta))
    out = tmp_path / "out"
    out.mkdir()
    files = export.run("run", str(made), str(out), {"profile": "godot-2d"})["outputs"]
    assert {"ground.png", "ground.tres", "tileset.json", "README.txt"} <= set(files)
    assert {"ground_dual_grid.gd", "ground_terrain.tscn"} <= set(files)  # the dual grid
    scene = (out / "godot-2d" / "ground_terrain.tscn").read_text()
    assert 'path="ground.tres"' in scene and 'map = NodePath("../Map")' in scene
    tres = (out / "godot-2d" / "ground.tres").read_text()
    assert "terrain_set_0/mode = 1" in tres and 'terrain_set_0/terrain_1/name = "dirt"' in tres
    assert tres.count("/terrains_peering_bit/") == 64  # 16 tiles, 4 corners
    assert "2:1/0/terrains_peering_bit/top_right_corner = 1" in tres  # tile 6
    assert "2:1/0/terrains_peering_bit/top_left_corner = 0" in tres
    alone = tmp_path / "a" / "040_tileset"
    alone.mkdir()
    tileset.run(
        "run", str(first), str(alone), {"names": ["grass", "air"]}
    )  # the edge against nothing
    data = json.loads((alone / "tileset.json").read_text())
    assert data["empty"] and Image.open(alone / "tileset.png").getchannel("A").getextrema()[0] == 0
