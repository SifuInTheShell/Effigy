"""M53: a sprite sheet exported for Godot 4 (SpriteFrames + an AnimatedSprite2D scene) and Unreal's Paper2D, and its
2D checklist (steps/_engine2d.py, steps/export.py, steps/validate.py). The engines' own import is in
docs/bench/engine-import.md (Godot 4.7.1 headless)."""

import json
import re

import numpy as np
import pytest
from PIL import Image

from steps import _engine2d, _sheet, export, validate
from steps._common import StepError


def _sheet_version(root, name="010_pixelize", soft=False, speck=False):
    """A 4-frame sheet: Walk (3 frames, looping) and Punch (1 frame held twice as long, played once); a figure
    standing on row 13 of a 16 px cell."""
    frames = []
    for k in range(4):
        a = np.zeros((16, 16, 4), np.uint8)
        a[4:14, 6:10] = (200, 40, 40, 255)  # the body: rows 4-13
        a[4 + k % 2, 10] = (20, 20, 20, 255)  # a fist that moves
        if soft and k == 0:
            a[5, 5] = (200, 40, 40, 128)
        if speck and k == 1:
            a[1, 1] = (20, 20, 20, 255)
        frames.append((f"f{k}", Image.fromarray(a, "RGBA")))
    tags = [
        {"name": "Walk", "from": 0, "to": 2, "direction": "forward", "repeat": "0"},
        {"name": "Punch", "from": 3, "to": 3, "direction": "forward", "repeat": "1"},
    ]
    sheet, data = _sheet.pack(frames, tags, [83, 83, 83, 166])
    d = root / name
    d.mkdir(parents=True)
    sheet.save(d / "sheet.png")
    (d / "sheet.json").write_text(json.dumps(data))
    (d / "meta.json").write_text(
        json.dumps(
            {
                "version": name,
                "asset_id": "hero",
                "licenses": [],
                "outputs": {"sheet": "sheet.png", "data": "sheet.json"},
            }
        )
    )
    return d, sheet, data


def test_godot_sprite_frames_and_scene(tmp_path):
    _, sheet, data = _sheet_version(tmp_path)
    tres = _engine2d.godot_sprite_frames(data, "sheet.png")
    assert tres.startswith('[gd_resource type="SpriteFrames" load_steps=6 format=3]')
    assert tres.count('[sub_resource type="AtlasTexture"') == 4 and 'path="sheet.png"' in tres
    walk, punch = re.findall(r'"loop": (\w+),\n"name": &"(\w+)",\n"speed": ([\d.]+)', tres)
    assert walk == ("true", "Walk", "12") and punch == (
        "false",
        "Punch",
        "6",
    )  # 83 ms is 12 fps; the punch is held
    assert "region = Rect2(16, 0, 16, 16)" in tres
    feet = _engine2d.feet_row(sheet, data)
    assert feet == 13
    scene = _engine2d.godot_scene("my hero!", "hero.tres", data, feet)
    assert '[node name="my_hero" type="AnimatedSprite2D"]' in scene
    assert (
        "offset = Vector2(-8, -14)" in scene
        and 'autoplay = "Walk"' in scene
        and "texture_filter = 1" in scene
    )


def test_paper2d_names_frames_by_animation_with_the_pivot_at_the_feet(tmp_path):
    _, _, data = _sheet_version(tmp_path)
    p = json.loads(_engine2d.paper2d(data, "hero.png"))
    assert list(p["frames"]) == ["Walk_00", "Walk_01", "Walk_02", "Punch_00"]
    assert p["frames"]["Walk_01"]["frame"] == {"x": 16, "y": 0, "w": 16, "h": 16}
    assert (
        p["frames"]["Punch_00"]["pivot"] == {"x": 0.5, "y": 1.0}
        and p["meta"]["image"] == "hero.png"
    )


def test_export_writes_the_2d_profiles_and_refuses_the_wrong_kind(tmp_path):
    src, _, _ = _sheet_version(tmp_path / "a")
    out = tmp_path / "out"
    out.mkdir()
    r = export.run("run", str(src), str(out), {"profile": "godot-2d"})
    assert sorted(r["outputs"]) == sorted(
        [
            "sheet.png",
            "sheet.json",
            "hero.tres",
            "hero.tscn",
            "README.txt",
            "CREDITS.txt",
            "LICENSES.json",
        ]
    )
    assert json.loads((out / "godot-2d" / "sheet.json").read_text())["meta"]["image"] == "sheet.png"
    assert 'scale_mode="integer"' in (out / "godot-2d" / "README.txt").read_text()
    out2 = tmp_path / "out2"
    out2.mkdir()
    r = export.run("run", str(src), str(out2), {"profile": "unreal-2d"})
    assert sorted(r["outputs"]) == sorted(
        ["hero.png", "hero.paper2dsprites", "README.txt", "CREDITS.txt", "LICENSES.json"]
    )
    with pytest.raises(StepError) as e:
        export.run(
            "run", str(src), str(tmp_path / "x"), {"profile": "godot"}
        )  # a 3D profile on a sheet
    assert e.value.code == "missing_input"
    mesh = tmp_path / "b"
    mesh.mkdir()
    (mesh / "meta.json").write_text(
        json.dumps(
            {
                "version": "010_bake",
                "asset_id": "crate",
                "licenses": [],
                "outputs": {"mesh": "mesh.glb"},
            }
        )
    )
    with pytest.raises(StepError) as e:
        export.run("run", str(mesh), str(tmp_path / "y"), {"profile": "godot-2d"})
    assert e.value.code == "missing_input" and "sprite sheet" in str(e.value)


def test_the_2d_checklist(tmp_path):
    clean, _, _ = _sheet_version(tmp_path / "a")
    out = tmp_path / "out"
    out.mkdir()
    r = validate.run("run", str(clean), str(out), {})
    items = json.loads((out / "checklist.json").read_text())["items"]
    assert r["metrics"]["fail"] == 0
    assert {k: v["status"] for k, v in items.items()} == {
        "uniform_cells": "pass",
        "hard_alpha": "pass",
        "palette": "pass",
        "stray_pixels": "pass",
        "sheet_size": "pass",
        "animations": "pass",
    }
    assert items["palette"]["value"] == 2 and items["animations"]["value"] == 2
    rough, _, _ = _sheet_version(tmp_path / "b", soft=True, speck=True)
    out2 = tmp_path / "out2"
    out2.mkdir()
    validate.run("run", str(rough), str(out2), {})
    items = json.loads((out2 / "checklist.json").read_text())["items"]
    assert items["hard_alpha"] == {"status": "warn", "value": 1}
    assert items["stray_pixels"] == {"status": "warn", "value": 1}


def _one_frame(root, mask, name="020_pixelize"):
    """A one-frame sheet (a prop) whose opaque pixels are `mask`."""
    a = np.zeros((*mask.shape, 4), np.uint8)
    a[mask] = (90, 140, 60, 255)
    sheet, data = _sheet.pack([("f0", Image.fromarray(a, "RGBA"))], [], [100])
    d = root / name
    d.mkdir(parents=True)
    sheet.save(d / "sheet.png")
    (d / "sheet.json").write_text(json.dumps(data))
    meta = {"version": name, "asset_id": "bush", "licenses": []}
    meta["outputs"] = {"sheet": "sheet.png", "data": "sheet.json"}
    (d / "meta.json").write_text(json.dumps(meta))
    return d, sheet, data


def test_collision_outline_of_a_disc_and_an_l(tmp_path):
    """2D-2: the outline runs through the boundary pixels' middles, a disc stays round, an L keeps its notch."""
    import cv2

    yy, xx = np.mgrid[:32, :32]
    _, sheet, data = _one_frame(tmp_path, (xx - 16) ** 2 + (yy - 16) ** 2 <= 100, "010_disc")
    poly = np.array(_engine2d.collision_polygon(sheet, data))
    r = np.hypot(poly[:, 0] - 16.5, poly[:, 1] - 16.5)
    assert len(poly) >= 8 and r.min() >= 8.5 and r.max() <= 10.5
    ell = np.zeros((24, 24), bool)
    ell[2:22, 2:22] = True
    ell[2:12, 12:22] = False  # the notch: the top right quarter
    _, sheet, data = _one_frame(tmp_path, ell, "020_ell")
    poly = np.array(_engine2d.collision_polygon(sheet, data), np.float32)
    assert cv2.pointPolygonTest(poly, (17.0, 6.0), False) < 0  # in the notch: outside
    assert cv2.pointPolygonTest(poly, (6.0, 17.0), False) > 0
    assert abs(cv2.contourArea(poly) - ell.sum()) < 0.15 * ell.sum()
    _, sheet, data = _one_frame(tmp_path, np.zeros((8, 8), bool), "030_empty")
    assert _engine2d.collision_polygon(sheet, data) == []


def test_export_traces_collision_for_a_prop_not_an_animation(tmp_path):
    yy, xx = np.mgrid[:32, :32]
    src, _, _ = _one_frame(tmp_path / "a", (xx - 16) ** 2 + (yy - 16) ** 2 <= 100)
    out = tmp_path / "out"
    out.mkdir()
    r = export.run("run", str(src), str(out), {"profile": "godot-2d"})
    scene = (out / "godot-2d" / "bush.tscn").read_text()
    assert '[node name="bush" type="StaticBody2D"]' in scene
    assert '[node name="Sprite" type="AnimatedSprite2D" parent="."]' in scene
    assert re.search(r"polygon = PackedVector2Array\(-?[\d.]+, -?[\d.]+, ", scene)
    assert "CollisionPolygon2D" in (out / "godot-2d" / "README.txt").read_text()
    assert "bush.tscn" in r["outputs"]
    out2 = tmp_path / "out2"
    out2.mkdir()
    r = export.run("run", str(src), str(out2), {"profile": "unreal-2d"})
    outline = json.loads((out2 / "unreal-2d" / "bush.collision.json").read_text())["polygon"]
    assert "bush.collision.json" in r["outputs"] and all(y <= 0 for _, y in outline)
    out3 = tmp_path / "out3"
    out3.mkdir()
    export.run("run", str(src), str(out3), {"profile": "godot-2d", "collision": False})
    assert "StaticBody2D" not in (out3 / "godot-2d" / "bush.tscn").read_text()
    hero, _, _ = _sheet_version(tmp_path / "b")  # four frames: an animation has none unless asked
    out4 = tmp_path / "out4"
    out4.mkdir()
    export.run("run", str(hero), str(out4), {"profile": "godot-2d"})
    assert "StaticBody2D" not in (out4 / "godot-2d" / "hero.tscn").read_text()
    out5 = tmp_path / "out5"
    out5.mkdir()
    export.run("run", str(hero), str(out5), {"profile": "godot-2d", "collision": True})
    assert "CollisionPolygon2D" in (out5 / "godot-2d" / "hero.tscn").read_text()
