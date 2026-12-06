"""Research 21's 2D-5 in Godot: the terrain export's dual grid (steps/_engine2d.GODOT_DUAL_GRID) draws, for an
irregular patch painted on its Map, a tile at every corner whose four corners are the four Map cells around it, so
no two neighbours disagree (Godot's own terrain painter left mismatched corners on the laptop, 2026-12-06). A
headless Godot 4 (`EFFIGY_GODOT`; skipped without it)."""

import json
import os
import shutil
import subprocess

import pytest

from steps import export, tileset
from tests.test_tileset import SIZE, _seamless, _version

pytestmark = pytest.mark.skipif(
    not os.environ.get("EFFIGY_GODOT"), reason="EFFIGY_GODOT: a Godot 4 binary"
)

CHECK = """extends SceneTree
func _initialize():
\tvar node: Node2D = load("res://t/ground_terrain.tscn").instantiate()
\troot.add_child(node)
\tvar map: TileMapLayer = node.get_node("Map")
\tvar tiles: TileMapLayer = node.get_node("Tiles")
\tvar dirt := [Vector2i(2, 1), Vector2i(3, 1), Vector2i(3, 2), Vector2i(4, 2), Vector2i(2, 3), Vector2i(6, 4)]
\tfor y in 6:
\t\tfor x in 8:
\t\t\tmap.set_cell(Vector2i(x, y), 0, Vector2i(3, 3) if Vector2i(x, y) in dirt else Vector2i.ZERO)
\tfor i in 3:
\t\tawait process_frame
\tvar bad := 0
\tfor at in tiles.get_used_cells():
\t\tvar c := tiles.get_cell_atlas_coords(at)
\t\tvar i := c.x + 4 * c.y
\t\tfor k in 4:
\t\t\tvar cell := at + Vector2i((k & 1) - 1, (k >> 1) - 1)
\t\t\tvar want := 0 if map.get_cell_atlas_coords(cell) == Vector2i.ZERO else 1
\t\t\tif (i >> k) & 1 != want:
\t\t\t\tbad += 1
\tvar out := {"tiles": tiles.get_used_cells().size(), "bad": bad, "map_visible": map.visible,
\t\t"offset": [tiles.position.x, tiles.position.y]}
\tFileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE).store_string(JSON.stringify(out))
\tquit()
"""


def test_the_dual_grid_draws_every_corner_from_the_four_cells_around_it(tmp_path):
    first = _version(tmp_path / "a", "010_concepts", _seamless((60, 160, 60)))
    _version(tmp_path / "a", "020_concepts", _seamless((150, 100, 50), 1.0))
    made = tmp_path / "a" / "030_tileset"
    made.mkdir()
    r = tileset.run(
        "run", str(first), str(made), {"other": "020_concepts", "names": ["grass", "dirt"]}
    )
    meta = {
        "version": made.name,
        "asset_id": "ground",
        "step": "tileset",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (made / "meta.json").write_text(json.dumps(meta))
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "project.godot").write_text(
        'config_version=5\n\n[application]\n\nconfig/name="effigy_dual"\n'
    )
    export.run("run", str(made), str(tmp_path / "out"), {"profile": "godot-2d"})
    shutil.copytree(tmp_path / "out" / "godot-2d", proj / "t")
    (proj / "check.gd").write_text(CHECK)
    base = [os.environ["EFFIGY_GODOT"], "--headless", "--path", str(proj)]
    subprocess.run([*base, "--import"], capture_output=True, timeout=300, check=False)
    run = [*base, "--script", "res://check.gd", "--", str(proj / "out.json")]
    p = subprocess.run(run, capture_output=True, text=True, timeout=300, check=False)
    assert (proj / "out.json").is_file(), p.stdout[-3000:] + p.stderr[-3000:]
    got = json.loads((proj / "out.json").read_text())
    assert got["bad"] == 0 and got["tiles"] == 9 * 7  # every corner of the 8 x 6 map, none wrong
    assert (
        got["offset"] == [-SIZE / 2, -SIZE / 2] and not got["map_visible"]
    )  # half a tile; the Map hidden in a game
