"""Research 20's Godot check (SP1's harness, built in SP4's part 2): a rig exported for Godot plays as the reference
sampler says. A headless Godot 4 (`EFFIGY_GODOT`, the binary; skipped without it) opens each export
(`tools/godot_check.py`), plays every clip in one instance and samples it at the baked times: every bone's place,
turn and scale, every sprite's colour and frame (a sequence's) within 0.01 px / 0.01 degrees / 1e-4, and the
`rig_event` signals at their times in order."""

import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from steps import _rig2d, export, rig2d

pytestmark = pytest.mark.skipif(
    not os.environ.get("EFFIGY_GODOT"), reason="EFFIGY_GODOT: a Godot 4 binary"
)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))


def _version(d: Path, step: str, outputs: dict) -> Path:
    (d / "meta.json").write_text(
        json.dumps(
            {"version": d.name, "asset_id": "x", "step": step, "licenses": [], "outputs": outputs}
        )
    )
    return d


def _symbol(root: Path) -> Path:
    d = root / "010_concepts"
    d.mkdir(parents=True)
    a = np.zeros((70, 50, 4), np.uint8)
    a[5:-5, 5:-5] = (200, 30, 30, 255)
    Image.fromarray(a, "RGBA").save(d / "image.png")
    return _version(d, "concepts", {"image": "image.png"})


def _flame(root: Path) -> Path:
    from steps import _sheet

    d = root / "010_pixelize"
    d.mkdir(parents=True)
    ims = []
    for i in range(5):
        a = np.zeros((16, 12, 4), np.uint8)
        a[16 - 6 - i :, 4:8] = (250, 140, 20, 255)
        ims.append((f"f{i}", Image.fromarray(a, "RGBA")))
    sheet, data = _sheet.pack(
        ims, [{"name": "burn", "from": 0, "to": 4, "direction": "pingpong"}], 125
    )
    sheet.save(d / "sheet.png")
    (d / "sheet.json").write_text(json.dumps(data))
    return _version(d, "pixelize", {"sheet": "sheet.png", "data": "sheet.json"})


def _clean(t: float, fps_list: list[float]) -> bool:
    """Not on a sequence's frame change (Godot's float32 key times and ours could fall either side)."""
    return all(min(t * f % 1, 1 - t * f % 1) > 0.05 for f in fps_list)


@pytest.mark.parametrize(
    "make, params",
    [
        (_symbol, {"size": 64, "clips": ["idle", "win", "pop", "rays", "burst", "sparkle"]}),
        (_flame, {"size": 0, "clips": ["idle", "land", "win"]}),
    ],
)
def test_godot_plays_the_rig_as_the_sampler(tmp_path, make, params):
    import godot_check

    src = make(tmp_path)
    made = tmp_path / "020_rig2d"
    made.mkdir()
    r = rig2d.run("run", str(src), str(made), params)
    _version(made, "rig2d", r["outputs"])
    out = tmp_path / "out"
    out.mkdir()
    export.run("run", str(made), str(out), {"profile": "godot-skeleton2d"})
    rig = json.loads((made / "rig2d.json").read_text())
    seqs = {
        s["name"]: a["sequence"]
        for s in rig["slots"]
        if "sequence"
        in (a := rig["attachments"].get(s["name"], {}).get(s.get("attachment") or "", {}))
    }
    fps = sorted({q["fps"] for q in seqs.values()})
    times = {
        n: [k / 30 for k in range(round(a["duration"] * 30)) if _clean(k / 30, fps)][::2]
        for n, a in rig["animations"].items()
    }
    got = godot_check.check(out / "godot-skeleton2d", "x.tscn", times)

    tscn = (out / "godot-skeleton2d" / "x.tscn").read_text()
    found = re.findall(
        r'id="(AtlasTexture_\d+)"\]\natlas = [^\n]+\nregion = Rect2\((\d+), (\d+)', tscn
    )
    regions = {i: (float(x), float(y)) for i, x, y in found}
    tex = {image: regions[f"AtlasTexture_{k}"] for k, image in enumerate(_rig2d.images(rig))}
    assert got["signal"] == bool(rig2d.events(rig)) and set(got["bones"]) == {
        b["name"] for b in rig["bones"]
    }
    assert set(got["clips"]) == set(rig["animations"])
    for clip, seen in got["clips"].items():
        heard = [[n, round(t, 3)] for n, t in seen["events"]]
        assert [n for n, _ in heard] == [n for n, _ in rig2d.events(rig).get(clip, [])], clip
        assert all(
            abs(t - want) <= 1 / 120 + 1e-3
            for (_, t), (_, want) in zip(heard, rig2d.events(rig).get(clip, []))
        ), clip
        for sample in seen["samples"]:
            t = sample["time"]
            pose = _rig2d.local_pose(rig, clip, t)
            for bone, (x, y, rot, sx, sy) in sample["bones"].items():
                ex, ey, er, esx, esy = pose[bone]
                turn = (rot + math.radians(er) + math.pi) % (
                    2 * math.pi
                ) - math.pi  # Godot: y down, -radians
                assert (
                    abs(x - ex) < 0.01 and abs(y + ey) < 0.01 and abs(turn) < math.radians(0.01)
                ), (clip, t, bone)
                assert abs(sx - esx) < 1e-4 and abs(sy - esy) < 1e-4, (clip, t, bone)
            for s in rig["slots"]:
                a = rig["attachments"].get(s["name"], {}).get(s.get("attachment") or "")
                if not a or a.get("type") == "clipping":
                    continue
                r, g, b, al, rx, ry = sample["sprites"][s["name"]]
                want = _rig2d.slot_color(rig, clip, s, t)
                assert max(abs(u - v) for u, v in zip((r, g, b, al), want)) < 1e-4, (
                    clip,
                    t,
                    s["name"],
                )
                assert (rx, ry) == tex[_rig2d.image_at(a, clip, t)], (clip, t, s["name"])
