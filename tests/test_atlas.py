"""Research 21's 2D-3 (and research 20's Spine atlas): steps/_atlas.py packs pictures into power-of-two pages, each
with an edge bleed, none overlapping, the same pictures always to the same places."""

import numpy as np
import pytest
from PIL import Image

from steps import _atlas


def _pictures(n=40, seed=0):
    rng = np.random.default_rng(seed)
    shapes = [(int(rng.integers(1, 90)), int(rng.integers(1, 90))) for _ in range(n)]
    return [Image.fromarray(rng.integers(0, 256, (h, w, 4), np.uint8), "RGBA") for h, w in shapes]


def test_every_picture_once_inside_its_page_with_its_bleed_and_no_overlap():
    pictures = _pictures()
    pages, places = _atlas.pack(pictures, page=256, bleed=2, gap=1)
    assert len(pages) > 1  # 40 pictures up to 89 px are more than one 256 px page
    taken: dict[int, list[tuple[int, int, int, int]]] = {}
    for k, (p, x, y) in enumerate(places):
        a, page = np.asarray(pictures[k]), np.asarray(pages[p])
        h, w = a.shape[:2]
        assert x >= 2 and y >= 2 and x + w + 2 <= page.shape[1] and y + h + 2 <= page.shape[0]
        assert np.array_equal(page[y : y + h, x : x + w], a)  # cut back out: the same picture
        bled = np.pad(a, ((2, 2), (2, 2), (0, 0)), "edge")
        # the bleed is its edge
        assert np.array_equal(page[y - 2 : y + h + 2, x - 2 : x + w + 2], bled)
        taken.setdefault(p, []).append((x - 2, y - 2, w + 4, h + 4))
    for boxes in taken.values():
        for i, (ax, ay, aw, ah) in enumerate(boxes):
            for bx, by, bw, bh in boxes[i + 1 :]:
                assert ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay
    assert all(s & (s - 1) == 0 and s <= 256 for page in pages for s in page.size)
    assert _atlas.pack(pictures, page=256, bleed=2, gap=1)[1] == places


def test_a_page_is_cropped_to_a_power_of_two_and_too_large_a_picture_refused():
    pages, places = _atlas.pack([Image.new("RGBA", (30, 10), (1, 2, 3, 4))], page=2048)
    assert places == [(0, 1, 1)] and pages[0].size == (32, 16)
    with pytest.raises(ValueError, match="does not fit"):
        _atlas.pack([Image.new("RGBA", (300, 10))], page=256)


def _sheet(n, w=24, h=32):
    """A sheet of `n` frames, each a small figure off-centre in a larger cell (room to trim), and its data."""
    from steps import _sheet

    frames = []
    for k in range(n):
        a = np.zeros((h, w, 4), np.uint8)
        a[10 + k : 30, 6:14] = (200, 40, 40, 255)
        frames.append((f"f{k}", Image.fromarray(a, "RGBA")))
    tags = [{"name": "Walk", "from": 0, "to": n - 1, "direction": "forward", "repeat": "0"}]
    return _sheet.pack(frames, tags, 100)


def test_write_set_trims_packs_and_puts_frames_back_in_place(tmp_path):
    import json
    import re

    hero, bush = _sheet(3), _sheet(1, 16, 16)
    files = _atlas.write_set([("hero", *hero), ("bush", *bush)], tmp_path, "level", page=256)
    assert files == ["level_0.png", "hero.tres", "bush.tres", "level.json", "README.txt"]
    plain = json.loads((tmp_path / "level.json").read_text())
    page = np.asarray(Image.open(tmp_path / "level_0.png"))
    sheet = np.asarray(hero[0])
    for k, row in enumerate(plain["assets"]["hero"]["frames"]):
        f, s, cell = row["frame"], row["source"], hero[1]["frames"][k]["frame"]
        # trimmed to the figure, from its full frame
        assert (f["w"], f["h"]) == (8, 20 - k) and (s["w"], s["h"]) == (24, 32)
        cut = page[f["y"] : f["y"] + f["h"], f["x"] : f["x"] + f["w"]]
        x, y = cell["x"] + s["x"], cell["y"] + s["y"]
        # the figure, where it was
        assert np.array_equal(cut, sheet[y : y + f["h"], x : x + f["w"]])
    assert plain["assets"]["hero"]["frameTags"][0]["name"] == "Walk"
    tres = (tmp_path / "hero.tres").read_text()
    margins = re.findall(r"margin = Rect2\((\d+), (\d+), (\d+), (\d+)\)", tres)
    assert margins[0] == ("6", "10", "16", "12")  # at (6, 10) of its 24 x 32 frame: 8 + 16, 20 + 12
    assert 'path="level_0.png"' in tres and tres.count("AtlasTexture_") == 6  # 3 defined, 3 used
    # bush.tres has its page only, not hero.tres written before it
    assert (tmp_path / "bush.tres").read_text().count("ext_resource") == 1
    # an empty frame keeps one clear pixel
    blank = {"frames": [{"frame": {"x": 0, "y": 0, "w": 8, "h": 8}, "duration": 100}], "meta": {}}
    (tmp_path / "e").mkdir()
    _atlas.write_set([("ghost", Image.new("RGBA", (8, 8)), blank)], tmp_path / "e", "x")
    ghost = json.loads((tmp_path / "e" / "x.json").read_text())["assets"]["ghost"]["frames"][0]
    assert (ghost["frame"]["w"], ghost["frame"]["h"]) == (1, 1)


def test_export_atlas_endpoint(tmp_path, monkeypatch):
    import json

    from fastapi.testclient import TestClient

    from server import library
    from server.app import app

    monkeypatch.setenv("EFFIGY_LIBRARY", str(tmp_path / "lib"))

    def sheet_version(name, frames, **meta):
        a = library.create_asset(name, kind="2d")["id"]
        d = library.asset_dir(a) / "010_pixelize"
        d.mkdir()
        sheet, data = _sheet(frames)
        sheet.save(d / "sheet.png")
        (d / "sheet.json").write_text(json.dumps(data))
        m = {"version": "010_pixelize", "step": "pixelize", "parent": None, "licenses": []} | meta
        m["outputs"] = {"sheet": "sheet.png", "data": "sheet.json"}
        (d / "meta.json").write_text(json.dumps(m))
        return {"asset_id": a, "version": "010_pixelize"}

    out = tmp_path / "out"
    out.mkdir()
    with TestClient(app) as c:
        hero, crate = sheet_version("Hero", 3), sheet_version("Crate", 1)
        shady = sheet_version("Shady", 1, restricted=True)
        body = {"folder": str(out), "name": "level", "items": [hero, crate, shady]}
        r = c.post("/api/export/atlas", json=body).json()
        assert r["dir"] == str(out / "level_atlas") and r["packed"] == [hero, crate]
        assert r["skipped"] == [shady | {"reason": "restricted"}]
        wanted = {"level_0.png", "hero.tres", "crate.tres", "CREDITS.txt", "LICENSES.json"}
        assert wanted <= set(r["files"])
        assert sorted(p.name for p in (out / "level_atlas").iterdir()) == sorted(r["files"])
        again = c.post("/api/export/atlas", json=body)
        assert (again.status_code, again.json()["error"]["code"]) == (400, "exists")
        for change, code in (
            ({"name": "bad name"}, "bad_params"),
            ({"page": 1000}, "bad_params"),
            ({"name": "two", "items": [hero, hero]}, "bad_params"),
            ({"folder": "relative"}, "bad_path"),
        ):
            r = c.post("/api/export/atlas", json=body | change)
            assert (r.status_code, r.json()["error"]["code"]) == (400, code)
        a = library.create_asset("Lamp")["id"]
        d = library.asset_dir(a) / "010_clean"
        d.mkdir()
        clean = {"version": "010_clean", "step": "clean", "outputs": {}}
        (d / "meta.json").write_text(json.dumps(clean))
        model = [{"asset_id": a, "version": "010_clean"}]
        r = c.post("/api/export/atlas", json=body | {"name": "m", "items": model})
        assert (r.status_code, r.json()["error"]["code"]) == (400, "bad_params")
        r = c.post("/api/export/atlas", json=body | {"name": "none", "items": [shady]}).json()
        none = {"dir": None, "files": [], "packed": []}
        assert r == none | {"skipped": [shady | {"reason": "restricted"}]}
        assert not (out / "none_atlas").exists()
