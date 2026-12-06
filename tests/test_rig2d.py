"""Research 20 SP1: the rig2d model (steps/_rig2d.py: checks, sampler, world transforms, preview), the slot clips
(steps/_clips2d.py), the rig2d step, and the Spine (steps/_spine.py) and Godot (steps/_godot2d.py) exports."""

import json
import re

import numpy as np
import pytest
from PIL import Image

from steps import _clips2d, _godot2d, _rig2d, _spine, export, rig2d
from steps._common import StepError


def _picture(root, name="010_concepts", step="concepts", size=(40, 60)):
    """A version holding a cut-out: a red block with a white middle pixel, a clear margin round it."""
    d = root / name
    d.mkdir(parents=True)
    a = np.zeros((size[1] + 20, size[0] + 20, 4), np.uint8)
    a[10:-10, 10:-10] = (200, 30, 30, 255)
    a[10 + size[1] // 2, 10 + size[0] // 2] = (255, 255, 255, 255)
    Image.fromarray(a, "RGBA").save(d / "image.png")
    meta = {
        "version": name,
        "asset_id": "cherry",
        "step": step,
        "licenses": [],
        "outputs": {"image": "image.png"},
    }
    (d / "meta.json").write_text(json.dumps(meta))
    return d


def test_curves_and_values():
    keys = [{"time": 0, "value": 0.0, "curve": "linear"}, {"time": 1, "value": 10.0}]
    assert (
        _rig2d.value_at(keys, -1) == 0
        and _rig2d.value_at(keys, 0.25) == 2.5
        and _rig2d.value_at(keys, 5) == 10
    )
    keys[0]["curve"] = "stepped"
    assert _rig2d.value_at(keys, 0.99) == 0.0
    keys[0]["curve"] = [0.42, 0.0, 0.58, 1.0]  # ease in-out: slow, then fast, symmetric
    assert _rig2d.value_at(keys, 0.1) < 1.0 and abs(_rig2d.value_at(keys, 0.5) - 5) < 1e-6
    pair = [{"time": 0, "value": [1.0, 2.0]}, {"time": 2, "value": [3.0, 6.0]}]
    assert _rig2d.value_at(pair, 1) == [2.0, 4.0]
    for s in (0, 0.3, 1):
        assert abs(_rig2d.bezier([0.0, 0.0, 1.0, 1.0], s) - s) < 1e-9  # the straight one


def test_world_transforms_compose_parent_first():
    rig = {
        "rig2d": 1,
        "bones": [
            {"name": "root", "parent": None, "rotation": 90},
            {"name": "arm", "parent": "root", "x": 10},
        ],
    }
    w = _rig2d.world(rig, _rig2d.local_pose(rig, None, 0))
    arm = w["arm"]
    assert abs(arm[4]) < 1e-9 and abs(arm[5] - 10) < 1e-9  # (10, 0) turned a quarter left: (0, 10)


def test_validate_names_what_is_wrong():
    good = rig2d.build(Image.new("RGBA", (8, 8), (9, 9, 9, 255)), False, rig2d._params({}), "x")[0]
    assert _rig2d.validate(good) == []
    bad = json.loads(json.dumps(good))
    bad["bones"].append({"name": "hand", "parent": "arm"})
    bad["slots"][0]["blend"] = "glow"
    bad["animations"]["idle"]["bones"]["root"]["scale"].reverse()
    errors = " | ".join(_rig2d.validate(bad))
    assert (
        "parent 'arm' must come before" in errors
        and "blend one of" in errors
        and "time order" in errors
    )


def test_clips_loop_closed_and_lengths():
    idle = _clips2d.clip("idle", 100)
    keys = idle["bones"]["root"]["scale"]
    assert idle["loop"] and idle["duration"] == 2.0 and keys[0]["value"] == keys[-1]["value"]
    land, win = _clips2d.clip("land", 100, 1.0), _clips2d.clip("win", 100, 0.5, duration=1.5)
    assert (land["duration"], land["loop"]) == (0.4, False) and land["bones"]["root"]["translate"][
        0
    ]["value"] == [0.0, 50.0]
    glow = win["slots"]["glow"]["color"]
    assert (
        win["duration"] == 1.5
        and glow[0]["value"][3] == 0
        and glow[-1]["value"][3] == 0
        and glow[1]["value"][3] > 0
    )


def test_step_writes_the_rig_the_part_and_a_preview(tmp_path):
    src, out = _picture(tmp_path), tmp_path / "020_rig2d"
    out.mkdir()
    r = rig2d.run(
        "run", str(src), str(out), {"size": 120, "clips": ["idle", {"name": "win", "intensity": 1}]}
    )
    assert r["outputs"] == {
        "rig": "rig2d.json",
        "part_body": "parts/body.png",
        "preview": "preview.webp",
        "report": "report.json",
    }
    rig = json.loads((out / "rig2d.json").read_text())
    assert _rig2d.validate(rig) == [] and rig["size"] == [
        80,
        120,
    ]  # trimmed to 40 x 60, scaled to 120 tall
    assert list(rig["animations"]) == ["idle", "win"] and [s["blend"] for s in rig["slots"]] == [
        "normal",
        "additive",
    ]
    assert r["metrics"]["preview_frames"] == 30 + 15  # 2 s and 1 s at 15 fps
    preview, total = Image.open(out / "preview.webp"), 0
    for k in range(preview.n_frames):  # WebP folds a frame that does not change into the one before
        preview.seek(k)
        preview.load()
        total += preview.info["duration"]
    assert total == 45 * round(1000 / rig2d.PREVIEW_FPS)
    pixel = tmp_path / "p"
    src = _picture(pixel, "010_pixelize", "pixelize", (10, 15))
    (pixel / "020").mkdir()
    rig2d.run("run", str(src), str(pixel / "020"), {"size": 64})
    assert Image.open(pixel / "020" / "parts" / "body.png").size == (40, 60)  # whole numbers: 4 x
    for bad in (
        {"kind": "character"},
        {"clips": ["dance"]},
        {"clips": []},
        {"intensity": 2},
        {"size": 8},
    ):
        with pytest.raises(StepError) as e:
            rig2d.run("run", str(src), str(pixel / "020"), bad)
        assert e.value.code == "bad_params"


def test_the_preview_draws_the_part_where_the_rig_puts_it():
    part = Image.new("RGBA", (20, 10), (0, 0, 255, 255))
    rig = rig2d.build(part, False, rig2d._params({"size": 0}), "x")[0]
    frame = np.asarray(_rig2d.render(rig, {"parts/body.png": part}, None, 0, (100, 100), (50, 50)))
    assert (
        tuple(frame[50, 50]) == (0, 0, 255, 255) and frame[50, 65, 3] == 0
    )  # the middle, and past its right edge
    assert frame[50, 42, 3] == 255 and frame[50, 37, 3] == 0  # 20 wide round x 50


def test_spine_json_and_atlas():
    rig = rig2d.build(
        Image.new("RGBA", (30, 40), (1, 2, 3, 255)), False, rig2d._params({"size": 0}), "x"
    )[0]
    sk = _spine.skeleton(rig)
    assert (
        sk["skeleton"]["spine"] == "4.2.00"
        and sk["skeleton"]["width"] == 30
        and sk["skeleton"]["y"] == -20
    )
    assert sk["bones"] == [{"name": "root"}]
    assert sk["slots"][1] == {
        "name": "glow",
        "bone": "root",
        "attachment": "glow",
        "color": "ffffff00",
        "blend": "additive",
    }
    assert sk["skins"][0]["attachments"]["glow"]["glow"] == {
        "x": 0,
        "y": 0,
        "width": 30,
        "height": 40,
        "path": "body",
    }
    scale = sk["animations"]["idle"]["bones"]["root"]["scale"]
    assert (
        scale[0]["time"] == 0 and scale[0]["x"] == 1 and len(scale[0]["curve"]) == 8
    )  # x and y, 4 handles each
    assert scale[0]["curve"][:2] == [
        0.42,
        1.0,
    ]  # the handle in absolute time (0.42 of 1 s) and value
    assert "curve" not in scale[-1]
    assert sk["animations"]["win"]["slots"]["glow"]["rgba"][0]["color"] == "ffffff00"
    text = _spine.atlas([("cherry.png", (64, 64))], [("body", 0, 2, 2, 30, 40)])
    assert text == "cherry.png\nsize: 64, 64\nfilter: Linear, Linear\nbody\nbounds: 2, 2, 30, 40\n"


def test_godot_scene_bakes_every_clip():
    rig = rig2d.build(
        Image.new("RGBA", (30, 40), (1, 2, 3, 255)), False, rig2d._params({"size": 0}), "x"
    )[0]
    tscn = _godot2d.scene(rig, "cherry", ["cherry.png"], {"parts/body.png": (0, 2, 2, 30, 40)})
    assert '[node name="Skeleton2D" type="Skeleton2D" parent="."]' in tscn
    assert '[node name="root" type="Bone2D" parent="Skeleton2D"]' in tscn
    assert (
        '[node name="glow" type="Sprite2D" parent="Skeleton2D/root"]' in tscn
        and "blend_mode = 1" in tscn
    )
    assert "region = Rect2(2, 2, 30, 40)" in tscn and 'autoplay = &"idle"' in tscn
    idle = tscn.split('id="Animation_idle"]')[1].split("[sub_resource")[0]
    assert "loop_mode = 1" in idle and 'NodePath("Skeleton2D/root:scale")' in idle
    times = (
        re.search(r'"times": PackedFloat32Array\(([^)]*)\)', idle.split('root:scale")')[1])
        .group(1)
        .split(", ")
    )
    assert len(times) == 61 and times[-1] == "2"  # 2 s at 30 fps, both ends
    held = idle.split('root:position")')[1]  # win moves it: idle holds the setup place, one key
    assert (
        re.search(r'"times": PackedFloat32Array\(([^)]*)\)', held).group(1) == "0"
        and '"values": [Vector2(0, 0)]' in held
    )
    win = tscn.split('id="Animation_win"]')[1].split("[sub_resource")[0]
    assert (
        'NodePath("Skeleton2D/root:position")' in win
        and 'NodePath("Skeleton2D/root/glow:modulate")' in win
    )
    moves = win.split('root:position")')[1]
    assert re.search(
        r'"values": \[Vector2\(0, 0\), Vector2\(0, -', moves
    )  # at rest, then up (y down: negative)


def test_export_spine_and_godot_skeleton2d(tmp_path):
    src = _picture(tmp_path / "a")
    rigged = tmp_path / "a" / "020_rig2d"
    rigged.mkdir()
    r = rig2d.run("run", str(src), str(rigged), {"size": 64})
    meta = {
        "version": "020_rig2d",
        "asset_id": "cherry",
        "step": "rig2d",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (rigged / "meta.json").write_text(json.dumps(meta))
    out = tmp_path / "out"
    out.mkdir()
    files = export.run("run", str(rigged), str(out), {"profile": "spine"})["outputs"]
    spine = out / "spine"
    assert {"cherry.json", "cherry.atlas", "cherry.png", "images/body.png", "README.txt"} <= set(
        files
    )
    assert json.loads((spine / "cherry.json").read_text())["skeleton"]["spine"] == "4.2.00"
    assert (spine / "cherry.atlas").read_text().startswith("cherry.png\nsize: ")
    out2 = tmp_path / "out2"
    out2.mkdir()
    files = export.run("run", str(rigged), str(out2), {"profile": "godot-skeleton2d"})["outputs"]
    assert {"cherry.tscn", "cherry.png", "README.txt"} <= set(files)
    for version, profile in ((rigged, "godot-2d"), (src, "spine")):
        with pytest.raises(StepError) as e:
            export.run("run", str(version), str(tmp_path / f"x{profile}"), {"profile": profile})
        assert e.value.code == "missing_input"


SQUARE = [
    (10, 10),
    (30, 10),
    (30, 30),
    (10, 30),
]  # an outline for the shine's clipping, in the part's pixels


def _square_outline(monkeypatch):
    """The shine's clipping polygon without OpenCV: a 20 px square in the middle of a 40 px part."""
    from steps import _engine2d

    monkeypatch.setattr(_engine2d, "collision_polygon", lambda part, frame, tolerance: SQUARE)


def test_the_shine_sweeps_inside_its_clipping_only(monkeypatch):
    _square_outline(monkeypatch)
    part = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    rig, pictures = rig2d.build(
        part, False, rig2d._params({"size": 0, "clips": ["shine"], "intensity": 1}), "x"
    )
    assert _rig2d.validate(rig) == [] and set(pictures) == {"parts/body.png", "parts/shine.png"}
    assert [s["name"] for s in rig["slots"]] == ["body", "clip", "shine", "glow"]
    assert rig["attachments"]["clip"]["clip"]["vertices"] == [
        [-10, 10],
        [10, 10],
        [10, -10],
        [-10, -10],
    ]
    band, tall, start = _clips2d.shine_band(40, 40)
    assert rig["bones"][1] == {
        "name": "shine",
        "parent": "root",
        "length": 0,
        "x": round(start, 2),
        "y": 0,
        "rotation": 0,
    }
    assert pictures["parts/shine.png"].size == (band, tall)
    move = rig["animations"]["shine"]["bones"]["shine"]["translate"]
    assert move[-1]["value"] == [-2 * start, 0.0]  # from wholly left of the symbol to wholly right
    # half way the band is over the middle: it lights the clipping square and nothing outside it
    frame = np.asarray(_rig2d.render(rig, pictures, "shine", 0.4, (40, 40), (20, 20)))
    assert frame[20, 20, 1] > 150 and tuple(frame[3, 20]) == (200, 30, 30, 255)
    assert tuple(np.asarray(_rig2d.render(rig, pictures, None, 0, (40, 40), (20, 20)))[20, 20]) == (
        200,
        30,
        30,
        255,
    )
    bad = json.loads(json.dumps(rig))
    bad["attachments"]["clip"]["clip"]["end"] = "body"  # an end before it
    assert any("clipping polygon" in e for e in _rig2d.validate(bad))


def test_spine_and_godot_carry_the_clipping(monkeypatch):
    _square_outline(monkeypatch)
    part = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    rig = rig2d.build(part, False, rig2d._params({"size": 0, "clips": ["shine"]}), "x")[0]
    sk = _spine.skeleton(rig)
    clip = sk["skins"][0]["attachments"]["clip"]["clip"]
    assert clip == {
        "type": "clipping",
        "end": "shine",
        "vertexCount": 4,
        "vertices": [-10, 10, 10, 10, 10, -10, -10, -10],
    }
    assert sk["skins"][0]["attachments"]["shine"]["shine"]["rotation"] == -_clips2d.SHINE_TILT
    assert sk["skeleton"]["width"] == 40  # the box is the regions', not the polygon's
    tscn = _godot2d.scene(
        rig,
        "cherry",
        ["cherry.png"],
        {"parts/body.png": (0, 2, 2, 40, 40), "parts/shine.png": (0, 44, 2, 8, 62)},
    )
    assert (
        '[node name="clip" type="Polygon2D" parent="Skeleton2D/root"]\nz_index = 1\nclip_children = 1'
        in tscn
    )
    assert "polygon = PackedVector2Array(-10, -10, 10, -10, 10, 10, -10, 10)" in tscn  # y down
    assert '[node name="shine" type="Sprite2D" parent="Skeleton2D/root/clip"]' in tscn
    assert (
        '[node name="shine_place" type="RemoteTransform2D" parent="Skeleton2D/root/shine"]' in tscn
    )
    assert 'remote_path = NodePath("../../clip/shine")' in tscn
    sweep = tscn.split('id="Animation_shine"]')[1].split("[sub_resource")[0]
    assert (
        'NodePath("Skeleton2D/root/shine:position")' in sweep
        and 'NodePath("Skeleton2D/root/clip/shine:modulate")' in sweep
    )


def test_shine_traced_from_the_picture_and_exported(tmp_path):
    """The real outline (OpenCV): a clipping polygon round the block, exported for Spine with the band's region."""
    from steps import clips2d

    src = _picture(tmp_path)
    made = tmp_path / "020_rig2d"
    made.mkdir()
    r = rig2d.run("run", str(src), str(made), {"size": 0})
    (made / "meta.json").write_text(
        json.dumps(
            {"version": "020_rig2d", "asset_id": "cherry", "step": "rig2d", "outputs": r["outputs"]}
        )
    )
    added = tmp_path / "030_clips2d"
    added.mkdir()
    out = clips2d.run("run", str(made), str(added), {"clips": ["shine"]})
    assert (
        out["outputs"]["part_shine"] == "parts/shine.png"
        and (added / "parts" / "shine.png").is_file()
    )
    rig = json.loads((added / "rig2d.json").read_text())
    xs = [x for x, _ in rig["attachments"]["clip"]["clip"]["vertices"]]
    assert 3 <= len(xs) <= 64 and min(xs) <= -19 and max(xs) >= 19  # round the 40 px block
    meta = {
        "version": "030_clips2d",
        "asset_id": "cherry",
        "step": "clips2d",
        "licenses": [],
        "outputs": out["outputs"],
    }
    (added / "meta.json").write_text(json.dumps(meta))
    files = export.run("run", str(added), str(tmp_path / "out"), {"profile": "spine"})["outputs"]
    assert (
        "images/shine.png" in files
        and "\nshine\nbounds: " in (tmp_path / "out" / "spine" / "cherry.atlas").read_text()
    )


def test_every_clip_holds_and_the_looping_ones_close(monkeypatch):
    """SP2: the whole clip library on one rig, each template."""
    _square_outline(monkeypatch)
    for template in _clips2d.TEMPLATES:
        clips = [
            c for c in _clips2d.BUILDERS if not (template == "stack" and c in _clips2d.OWN_PARTS)
        ]  # no parts of their own on a stack
        p = rig2d._params({"size": 0, "template": template, "clips": clips})
        rig = rig2d.build(Image.new("RGBA", (20, 40), (9, 9, 9, 255)), False, p, "x")[0]
        assert _rig2d.validate(rig) == [], template
        for name, an in rig["animations"].items():
            if an["loop"]:
                for tl in an.get("bones", {}).get("root", {}).values():
                    assert tl[0]["value"] == tl[-1]["value"], (template, name)
    y = {
        t: rig2d.build(
            Image.new("RGBA", (20, 40), (9, 9, 9, 255)),
            False,
            rig2d._params({"size": 0, "template": t}),
            "x",
        )[0]["attachments"]["body"]["body"]["y"]
        for t in ("single", "pivot-bottom", "pendulum")
    }
    assert y == {
        "single": 0,
        "pivot-bottom": 20,
        "pendulum": -20,
    }  # the picture's middle from the anchor
    sway = _clips2d.clip("idle", 40, 0.5, template="pendulum")["bones"]["root"]
    assert list(sway) == ["rotate"] and max(k["value"] for k in sway["rotate"]) == 3.0
    dim = _clips2d.clip("dim", 40, 1.0)["slots"]["body"]["color"]
    assert dim[-1]["value"] == [0.5, 0.5, 0.5, 1.0]
    with pytest.raises(StepError):
        rig2d._params({"template": "upside-down"})


def test_clips2d_changes_the_clips_on_the_same_art(tmp_path):
    from steps import clips2d

    src = _picture(tmp_path)
    made = tmp_path / "020_rig2d"
    made.mkdir()
    r = rig2d.run("run", str(src), str(made), {"size": 64, "template": "pivot-bottom"})
    (made / "meta.json").write_text(
        json.dumps({"version": "020_rig2d", "step": "rig2d", "outputs": r["outputs"]})
    )
    added = tmp_path / "030_clips2d"
    added.mkdir()
    out = clips2d.run(
        "run", str(made), str(added), {"clips": ["dim", {"name": "idle", "duration": 3}]}
    )
    rig = json.loads((added / "rig2d.json").read_text())
    assert (
        list(rig["animations"]) == ["idle", "land", "win", "dim"]
        and rig["animations"]["idle"]["duration"] == 3
    )
    assert rig["meta"]["template"] == "pivot-bottom" and out["outputs"]["rig"] == "rig2d.json"
    assert (added / "parts" / "body.png").read_bytes() == (made / "parts" / "body.png").read_bytes()
    only = tmp_path / "040_clips2d"
    only.mkdir()
    clips2d.run("run", str(made), str(only), {"clips": ["big_win"], "replace": True})
    assert list(json.loads((only / "rig2d.json").read_text())["animations"]) == ["big_win"]
    stars = tmp_path / "045_clips2d"  # a burst added later takes the particle asked for
    stars.mkdir()
    out = clips2d.run("run", str(made), str(stars), {"clips": ["burst"], "particle": "star"})
    assert (
        json.loads((stars / "rig2d.json").read_text())["meta"]["particle"] == "star"
        and (stars / "parts" / "particle.png").is_file()
    )
    assert out["metrics"]["template"] == "pivot-bottom" and out["metrics"]["events"]["burst"] == [
        ["coin", 0]
    ]
    for bad_in, params in (
        (src, {"clips": ["dim"]}),
        (made, {"clips": []}),
        (made, {"clips": ["x"]}),
        (made, {"clips": ["burst"], "particle": "gem"}),
    ):
        with pytest.raises(StepError):
            clips2d.run("run", str(bad_in), str(tmp_path / "050"), params)


def _word():
    """Three pieces between clear columns (a short word), and a one-column speck after the second."""
    a = np.zeros((20, 60, 4), np.uint8)
    a[5:20, 0:15] = (200, 30, 30, 255)  # 15 tall
    a[0:20, 20:35] = (30, 200, 30, 255)  # 20 tall
    a[19, 36] = (30, 200, 30, 255)  # a speck: joins the piece before it
    a[10:20, 40:60] = (30, 30, 200, 255)  # 10 tall
    return Image.fromarray(a, "RGBA")


def test_a_stack_plays_each_clip_on_every_piece_in_turn():
    word = _word()
    assert rig2d.pieces(word) == [(0, 5, 15, 20), (20, 0, 37, 20), (40, 10, 60, 20)]
    p = rig2d._params({"size": 0, "template": "stack", "clips": ["idle", "win", "dim"]})
    rig, pictures = rig2d.build(word, False, p, "x")
    assert _rig2d.validate(rig) == [] and rig["meta"]["pieces"] == 3
    assert [b["name"] for b in rig["bones"]] == ["root", "piece_0", "piece_1", "piece_2"]
    assert rig["bones"][1] == {
        "name": "piece_0",
        "parent": "root",
        "length": 0,
        "x": -22.5,
        "y": 0,
        "rotation": 0,
    }
    assert [s["name"] for s in rig["slots"]] == [
        "body_0",
        "body_1",
        "body_2",
        "glow_0",
        "glow_1",
        "glow_2",
    ]
    assert (
        pictures["parts/body_1.png"].size == (17, 20)
        and rig["attachments"]["body_2"]["body"]["y"] == 5
    )
    win = rig["animations"]["win"]
    assert win["duration"] == 1.0 + 2 * _clips2d.STAGGER
    starts = [win["bones"][f"piece_{i}"]["translate"][0]["time"] for i in range(3)]
    assert starts == [0, _clips2d.STAGGER, 2 * _clips2d.STAGGER] and "root" not in win["bones"]
    assert set(win["slots"]) == {"glow_0", "glow_1", "glow_2"} and set(
        rig["animations"]["dim"]["slots"]
    ) == {"body_0", "body_1", "body_2"}
    for i in range(3):  # a looping clip still ends where it begins, piece by piece
        scale = rig["animations"]["idle"]["bones"][f"piece_{i}"]["scale"]
        assert scale[0]["value"] == scale[-1]["value"]
    # the setup pose draws the word as it was
    frame = np.asarray(_rig2d.render(rig, pictures, None, 0, (60, 20), (30, 20)))
    assert np.array_equal(frame[..., 3] > 0, np.asarray(word)[..., 3] > 0)
    assert [s["name"] for s in _spine.skeleton(rig)["slots"]][:3] == ["body_0", "body_1", "body_2"]
    with pytest.raises(StepError):
        rig2d.build(
            word, False, rig2d._params({"size": 0, "template": "stack", "clips": ["shine"]}), "x"
        )


def _layers(root, name="030_layers"):
    """A layers version (M55): an opaque far layer and a near one holding only its bottom half."""
    d = root / name
    d.mkdir(parents=True)
    far = np.zeros((32, 64, 4), np.uint8)
    far[:] = (40, 60, 200, 255)
    near = np.zeros((32, 64, 4), np.uint8)
    near[16:] = (30, 160, 30, 255)
    Image.fromarray(far, "RGBA").save(d / "layer_0.png")
    Image.fromarray(near, "RGBA").save(d / "layer_1.png")
    layers = [
        {"file": "layer_0.png", "scroll_scale": 0.3, "share": 0.5},
        {"file": "layer_1.png", "scroll_scale": 1.0, "share": 0.5},
    ]
    (d / "layers.json").write_text(json.dumps(layers))
    outputs = {"layer_0": "layer_0.png", "layer_1": "layer_1.png", "layers": "layers.json"}
    meta = {
        "version": name,
        "asset_id": "forest",
        "step": "layers",
        "licenses": [],
        "outputs": outputs,
    }
    (d / "meta.json").write_text(json.dumps(meta))
    return d


def test_a_background_sways_its_layers_by_depth_and_never_bares_an_edge(tmp_path):
    from steps import clips2d

    src, out = _layers(tmp_path), tmp_path / "040_rig2d"
    out.mkdir()
    r = rig2d.run("run", str(src), str(out), {"kind": "background"})
    assert r["outputs"] == {
        "rig": "rig2d.json",
        "part_layer_0": "parts/layer_0.png",
        "part_layer_1": "parts/layer_1.png",
        "preview": "preview.webp",
        "report": "report.json",
    }
    rig = json.loads((out / "rig2d.json").read_text())
    assert (
        _rig2d.validate(rig) == []
        and rig["size"] == [64, 32]
        and rig["meta"]["scroll_scales"] == [0.3, 1.0]
    )
    near = rig["bones"][2]
    assert (near["name"], near["x"], near["y"], near["scale_x"]) == (
        "layer_1",
        32,
        16,
        1.04,
    )  # 2 % of 64 px either way
    ambient = rig["animations"]["ambient"]
    move = ambient["bones"]["layer_1"]["translate"]
    assert (ambient["duration"], ambient["loop"]) == (8.0, True) and move[0]["value"] == move[-1][
        "value"
    ] == [-0.64, 0.0]
    assert ambient["bones"]["layer_0"]["translate"][1]["value"] == [
        round(0.64 * 0.3, 2),
        0.0,
    ]  # far layers move less
    pictures = {
        f"parts/layer_{i}.png": Image.open(out / "parts" / f"layer_{i}.png").convert("RGBA")
        for i in range(2)
    }
    for t in (0, 2, 4, 6):  # the frame stays covered at every point of the sway
        frame = np.asarray(_rig2d.render(rig, pictures, "ambient", t, (64, 32), (0, 32)))
        assert frame[..., 3].min() == 255, t
    assert Image.open(out / "preview.webp").size == (64, 32)
    again = tmp_path / "050_clips2d"
    again.mkdir()
    (out / "meta.json").write_text(
        json.dumps({"version": "040_rig2d", "step": "rig2d", "outputs": r["outputs"]})
    )
    clips2d.run("run", str(out), str(again), {"clips": [{"name": "ambient", "duration": 12}]})
    assert json.loads((again / "rig2d.json").read_text())["animations"]["ambient"]["duration"] == 12
    meta = {
        "version": "040_rig2d",
        "asset_id": "bg",
        "step": "rig2d",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (out / "meta.json").write_text(json.dumps(meta))
    (tmp_path / "out").mkdir()
    export.run("run", str(out), str(tmp_path / "out"), {"profile": "godot-skeleton2d"})
    readme = (tmp_path / "out" / "godot-skeleton2d" / "README.txt").read_text()
    assert "scroll scales, far to near, for your camera's own parallax: 0.3, 1." in readme
    for bad in ({"kind": "background", "clips": ["idle"]},):
        with pytest.raises(StepError):
            rig2d.run("run", str(src), str(tmp_path / "x"), bad)
    with pytest.raises(StepError):
        clips2d.run("run", str(out), str(tmp_path / "y"), {"clips": ["win"]})
    with pytest.raises(StepError) as e:
        rig2d.run("run", str(_picture(tmp_path / "p")), str(tmp_path / "z"), {"kind": "background"})
    assert e.value.code == "missing_input"


def test_godot_scene_takes_several_pages():
    rig = rig2d.build(
        Image.new("RGBA", (30, 40), (1, 2, 3, 255)),
        False,
        rig2d._params({"size": 0, "clips": ["idle"]}),
        "x",
    )[0]
    rig["attachments"]["glow"]["glow"]["image"] = (
        "parts/glow.png"  # a second picture, on the second page
    )
    tscn = _godot2d.scene(
        rig,
        "cherry",
        ["cherry_0.png", "cherry_1.png"],
        {"parts/body.png": (0, 2, 2, 30, 40), "parts/glow.png": (1, 2, 2, 30, 40)},
    )
    assert '[ext_resource type="Texture2D" path="cherry_1.png" id="2_page"]' in tscn
    glow = tscn.split('[sub_resource type="AtlasTexture" id="AtlasTexture_1"]')[1]
    assert glow.lstrip().startswith('atlas = ExtResource("2_page")')


def test_rays_and_a_burst_add_their_parts_and_the_clips_their_cues():
    part = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    p = rig2d._params(
        {
            "size": 0,
            "clips": ["win", "rays", "burst", "pulse", "pop"],
            "seed": 3,
            "particle": "star",
        }
    )
    rig, pictures = rig2d.build(part, False, p, "x")
    assert _rig2d.validate(rig) == [] and {"parts/rays.png", "parts/particle.png"} <= set(pictures)
    names = [s["name"] for s in rig["slots"]]
    assert (
        names[0] == "rays"
        and names[1] == "body"
        and names[-1] == "particle_9"
        and len(names) == 3 + _clips2d.PARTICLES
    )
    assert pictures["parts/rays.png"].size == (64, 64) and pictures["parts/particle.png"].size == (
        9,
        9,
    )
    rays = rig["animations"]["rays"]
    assert (
        rays["loop"] and rays["bones"]["rays"]["rotate"][-1]["value"] == -360 / _clips2d.RAYS
    )  # one ray's step
    ends = [b["translate"][-1]["value"] for b in rig["animations"]["burst"]["bones"].values()]
    assert all(
        b["translate"][0]["value"] == [0.0, 0.0]
        for b in rig["animations"]["burst"]["bones"].values()
    )
    assert (
        min(x for x, _ in ends) < -20 < 20 < max(x for x, _ in ends)
        and min(y for _, y in ends) < -20
    )  # out every way
    again = rig2d.build(part, False, p, "x")[0]
    assert again["animations"]["burst"] == rig["animations"]["burst"]  # seeded
    assert rig2d.events(rig) == {
        "win": [["ding", 0.25]],
        "burst": [["coin", 0]],
        "pop": [["whoosh", 0]],
    }
    assert not np.asarray(_rig2d.render(rig, pictures, "pop", 0, (60, 60), (30, 30)))[
        ..., 3
    ].any()  # from nothing
    # the rays show only while their clip plays, behind the body: the body's middle stays its own colour
    clear = np.asarray(_rig2d.render(rig, pictures, None, 0, (120, 120), (60, 60)))
    lit = np.asarray(
        _rig2d.render(rig, pictures, "rays", 0, (120, 120), (60, 60))
    )  # a ray points left at 0
    assert clear[60, 36, 3] == 0 and lit[60, 36, 3] > 0 and tuple(lit[60, 60]) == (200, 30, 30, 255)
    sk = _spine.skeleton(rig)
    assert sk["events"] == {"coin": {}, "ding": {}, "whoosh": {}}
    assert sk["animations"]["win"]["events"] == [{"time": 0.25, "name": "ding"}]
    rects = {i: (0, 0, 0, pic.width, pic.height) for i, pic in pictures.items()}
    tscn = _godot2d.scene(rig, "cherry", ["cherry.png"], rects)
    assert (
        '[sub_resource type="GDScript" id="GDScript_events"]' in tscn
        and "signal rig_event(name: StringName)" in tscn
    )
    assert '[node name="cherry" type="Node2D"]\nscript = SubResource("GDScript_events")' in tscn
    win = tscn.split('id="Animation_win"]')[1].split("[sub_resource")[0]
    assert (
        'type = "method"' in win
        and '"args": [&"rig_event", &"ding"]' in win
        and '"times": PackedFloat32Array(0.25)' in win
    )
    with pytest.raises(StepError):
        rig2d.build(
            _word(), False, rig2d._params({"size": 0, "template": "stack", "clips": ["rays"]}), "x"
        )


def test_an_effect_needs_no_picture(tmp_path):
    out = tmp_path / "010_rig2d"
    out.mkdir()
    r = rig2d.run("run", None, str(out), {"kind": "effect", "size": 128})
    rig = json.loads((out / "rig2d.json").read_text())
    assert (
        _rig2d.validate(rig) == []
        and rig["size"] == [128, 128]
        and list(rig["animations"]) == ["rays", "burst"]
    )
    assert set(r["outputs"]) == {"rig", "part_rays", "part_particle", "preview", "report"}
    assert r["metrics"]["kind"] == "effect" and r["metrics"]["events"] == {"burst": [["coin", 0]]}
    assert r["metrics"]["template"] == "single" and (out / "preview.webp").is_file()
    meta = {
        "version": "010_rig2d",
        "asset_id": "fx",
        "step": "rig2d",
        "licenses": [],
        "outputs": r["outputs"],
    }
    (out / "meta.json").write_text(json.dumps(meta))
    for profile, cue, beside in (
        ("spine", "AnimationState", "track 1"),
        ("godot-skeleton2d", "rig_event", "A win effect"),
    ):
        (tmp_path / profile).mkdir()
        export.run("run", str(out), str(tmp_path / profile), {"profile": profile})
        readme = next((tmp_path / profile).rglob("README.txt")).read_text()
        assert (
            "Events (sound cues): coin." in readme
            and cue in readme
            and "To play rays beside" in readme
            and beside in readme
        )
    for bad in ({"kind": "effect", "clips": ["win"]}, {"kind": "effect", "particle": "gem"}):
        with pytest.raises(StepError):
            rig2d.run("run", None, str(out), bad)
    with pytest.raises(StepError) as e:
        rig2d.run("run", None, str(out), {})
    assert e.value.code == "missing_input"


def test_a_sequence_counts_its_frames_as_spine_does():
    seq = {
        "frames": [f"parts/f_{i:02d}.png" for i in range(4)],
        "fps": 10,
        "mode": "loop",
        "start": 1,
    }
    assert _rig2d.frame(seq, None, 5) == 0  # the setup pose: the first
    assert [_rig2d.frame(seq, "c", t) for t in (0, 0.1, 0.25, 0.3, 0.5)] == [1, 2, 3, 0, 2]
    seq["mode"] = "once"
    assert [_rig2d.frame(seq, "c", t) for t in (0, 0.2, 0.9)] == [1, 3, 3]
    seq |= {"mode": "pingpong", "start": 0}  # 0 1 2 3 2 1 0 1 ...
    assert [_rig2d.frame(seq, "c", k / 10) for k in range(8)] == [0, 1, 2, 3, 2, 1, 0, 1]
    a = {"type": "region", "image": seq["frames"][0], "width": 4, "height": 4, "sequence": seq}
    rig = {
        "rig2d": 1,
        "bones": [{"name": "root", "parent": None}],
        "slots": [{"name": "s", "bone": "root", "attachment": "a"}],
    }
    rig |= {"attachments": {"s": {"a": a}}, "animations": {}}
    assert _rig2d.validate(rig) == [] and _rig2d.images(rig) == seq["frames"]
    for bad in (
        {"frames": ["parts/f_00.png", "parts/f_02.png"]},
        {"fps": 0},
        {"mode": "hold"},
        {"start": 4},
    ):
        a["sequence"] = seq | bad
        a["image"] = a["sequence"]["frames"][0]
        assert len(_rig2d.validate(rig)) == 1, bad


def test_sparkles_twinkle_as_sequences_in_both_exports():
    part = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    p = rig2d._params({"size": 0, "clips": ["win", "sparkle"], "seed": 5})
    rig, pictures = rig2d.build(part, False, p, "x")
    assert _rig2d.validate(rig) == [] and [
        f"parts/sparkle_{i:02d}.png" for i in range(8)
    ] == sorted(k for k in pictures if "sparkle" in k)
    spots = [(b["x"], b["y"]) for b in rig["bones"] if b["name"].startswith("sparkle_")]
    assert len(spots) == _clips2d.SPARKLES and all(
        -20 <= x <= 20 and -20 <= y <= 20 for x, y in spots
    )  # on the body
    starts = [
        rig["attachments"][f"sparkle_{i}"]["sparkle"]["sequence"]["start"]
        for i in range(_clips2d.SPARKLES)
    ]
    assert len(set(starts)) == _clips2d.SPARKLES  # out of step
    assert rig2d.build(part, False, p, "x")[0]["bones"] == rig["bones"]  # seeded
    d = rig["animations"]["sparkle"]["duration"]
    assert (
        round(d * _clips2d.SPARKLE_FPS) == 2 * _clips2d.SPARKLE_FRAMES
    )  # two twinkles: the loop closes
    sk = _spine.skeleton(rig)
    att = sk["skins"][0]["attachments"]["sparkle_2"]["sparkle"]
    assert att["path"] == "sparkle_" and att["sequence"] == {"count": 8, "start": 0, "digits": 2}
    key = sk["animations"]["win"]["attachments"]["default"]["sparkle_2"]["sparkle"]["sequence"]
    assert key == [{"mode": "loop", "index": starts[2], "delay": round(1 / 12, 6)}]
    rects = {i: (0, 0, 0, 8, 8) for i in _rig2d.images(rig)}
    tscn = _godot2d.scene(rig, "cherry", ["cherry.png"], rects)
    track = tscn.split('id="Animation_sparkle"]')[1].split("[sub_resource")[0]
    assert (
        'path = NodePath("Skeleton2D/root/sparkle_0/sparkle_0:texture")' in track
        and '"update": 1,' in track
    )
    tex = {i: f"AtlasTexture_{k}" for k, i in enumerate(_rig2d.images(rig))}
    first = rig["attachments"]["sparkle_0"]["sparkle"]["sequence"]
    assert f'"values": [SubResource("{tex[first["frames"][first["start"]]]}")' in track
    # the preview draws the twinkles (additive, over the red body) only while their clip plays, frame by frame
    light = [
        np.asarray(_rig2d.render(rig, pictures, c, t, (80, 80), (40, 40)), np.int64)[..., 1].sum()
        for c, t in ((None, 0), ("sparkle", 0), ("sparkle", 0.2))
    ]
    assert light[0] < light[1] != light[2]
    slot = next(s for s in rig["slots"] if s["name"] == "sparkle_0")
    assert (
        _rig2d.slot_color(rig, "win", slot, 0.3)[3]
        == 0
        < _rig2d.slot_color(rig, "sparkle", slot, 0.3)[3]
    )


def _sheet_version(
    root, frames=6, tags=({"name": "burn", "from": 1, "to": 4, "direction": "pingpong"},)
):
    """A pixelize version holding a sheet of `frames` frames: a bar growing a pixel taller each frame."""
    from steps import _sheet

    d = root / "020_pixelize"
    d.mkdir(parents=True)
    ims = []
    for i in range(frames):
        a = np.zeros((16, 12, 4), np.uint8)
        a[16 - 6 - i :, 4:8] = (250, 140, 20, 255)
        ims.append((f"f{i}", Image.fromarray(a, "RGBA")))
    sheet, data = _sheet.pack(ims, list(tags), 125)
    sheet.save(d / "sheet.png")
    (d / "sheet.json").write_text(json.dumps(data))
    meta = {
        "version": "020_pixelize",
        "asset_id": "flame",
        "step": "pixelize",
        "outputs": {"sheet": "sheet.png", "data": "sheet.json"},
    }
    (d / "meta.json").write_text(json.dumps(meta))
    return d


def test_a_sheet_of_frames_becomes_a_sequence_body(tmp_path):
    src = _sheet_version(tmp_path)
    out = tmp_path / "030_rig2d"
    out.mkdir()
    r = rig2d.run("run", str(src), str(out), {"size": 0, "clips": ["idle", "win", "sparkle"]})
    rig = json.loads((out / "rig2d.json").read_text())
    body = rig["attachments"]["body"]["body"]
    assert body["sequence"] == {
        "frames": [f"parts/body_{i:02d}.png" for i in range(4)],
        "fps": 8.0,
        "mode": "pingpong",
        "start": 0,
    }
    assert (
        rig["attachments"]["glow"]["glow"]["sequence"] == body["sequence"]
        and rig["meta"]["pixel_art"]
    )
    assert rig["size"] == [4, 10] and Image.open(out / "parts/body_03.png").size == (
        4,
        10,
    )  # every frame in one box
    assert (
        r["metrics"]["budget"]["over"] == []
        and r["metrics"]["budget"]["counts"]["pictures"] == 4 + 8
    )
    assert r["metrics"]["budget"]["counts"]["pages"] == 1
    from steps import clips2d

    (out / "meta.json").write_text(
        json.dumps(
            {
                "version": "030_rig2d",
                "asset_id": "flame",
                "step": "rig2d",
                "licenses": [],
                "outputs": r["outputs"],
            }
        )
    )
    (tmp_path / "040_clips2d").mkdir()
    c = clips2d.run(
        "run", str(out), str(tmp_path / "040_clips2d"), {"clips": ["dim"], "replace": True}
    )  # the frames stay
    assert (
        c["metrics"]["budget"]["counts"]["pictures"] == 4 + 8
        and (tmp_path / "040_clips2d" / "parts/body_03.png").is_file()
    )
    (tmp_path / "spine").mkdir()
    files = export.run("run", str(out), str(tmp_path / "spine"), {"profile": "spine"})["outputs"]
    sk = json.loads((tmp_path / "spine" / "spine" / "flame.json").read_text())
    assert {f"images/body_{i:02d}.png" for i in range(4)} <= set(
        files
    )  # path "body_" + 00..03: Spine's regions
    assert sk["skins"][0]["attachments"]["body"]["body"]["sequence"] == {
        "count": 4,
        "start": 0,
        "digits": 2,
    }
    assert (
        sk["animations"]["idle"]["attachments"]["default"]["body"]["body"]["sequence"][0]["mode"]
        == "pingpong"
    )
    for bad in ({"tag": "walk"}, {"template": "stack"}):
        with pytest.raises(StepError):
            rig2d.run("run", str(src), str(tmp_path / "x"), bad)
    one = _sheet_version(tmp_path / "one", frames=1, tags=())
    (one / "image.png").write_bytes((one / "sheet.png").read_bytes())
    meta = json.loads((one / "meta.json").read_text())
    meta["outputs"]["image"] = "image.png"
    (one / "meta.json").write_text(json.dumps(meta))
    (tmp_path / "y").mkdir()
    rig2d.run("run", str(one), str(tmp_path / "y"), {"size": 0})  # one frame: a picture
    assert (
        "sequence"
        not in json.loads((tmp_path / "y" / "rig2d.json").read_text())["attachments"]["body"][
            "body"
        ]
    )


def test_the_budget_counts_what_a_rig_uses():
    part = Image.new("RGBA", (40, 40), (200, 30, 30, 255))
    rig, pictures = rig2d.build(
        part, False, rig2d._params({"size": 0, "clips": ["win", "rays", "burst", "sparkle"]}), "x"
    )
    b = rig2d.budget(rig, pictures)
    assert b["counts"] == {
        "bones": 1 + 1 + 10 + 5,
        "slots": 2 + 1 + 10 + 5,
        "pictures": 1 + 1 + 1 + 8,
        "corners": 0,
        "pages": 1,
    }
    assert b["over"] == [] and b["limits"] == rig2d.BUDGET["symbol"]
    rig["bones"] += [{"name": f"extra_{i}", "parent": "root"} for i in range(10)]
    assert rig2d.budget(rig, pictures)["over"] == ["bones"]
