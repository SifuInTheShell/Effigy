"""Research 21's 2D-7: a kit, N subjects drawn alike into one library folder (server/kits.py, /api/kits)."""

import time

import pytest
from fastapi.testclient import TestClient

from server import kits
from server.app import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("EFFIGY_LIBRARY", str(tmp_path / "library"))
    monkeypatch.setattr(kits, "PICTURE_STEP", "_echo")
    monkeypatch.setattr(kits, "PIXEL_STEP", "_echo")
    with TestClient(app) as c:
        yield c


def finish(c, kit_id, timeout=30):
    end = time.time() + timeout
    while (k := c.get(f"/api/kits/{kit_id}").json())["status"] == "running":
        assert time.time() < end, k
        time.sleep(0.05)
    return k


def test_a_kit_makes_an_asset_per_subject_in_its_folder(client):
    body = {
        "subjects": ["a sword", "a shield"],
        "folder": " Kits / Weapons ",
        "seed": 7,
        "pixel": {"height_px": 32},
    }
    r = client.post("/api/kits", json=body)
    assert r.status_code == 202 and r.json() | {"kit_id": ""} == {
        "kit_id": "",
        "items": 2,
        "folder": "Kits/Weapons",
        "seed": 7,
    }
    k = finish(client, r.json()["kit_id"])
    assert [i["status"] for i in k["items"]] == ["done", "done"] and k["counts"] == {"done": 2}
    assets = {a["name"]: a for a in client.get("/api/assets").json()}
    sword = assets["a sword"]
    assert sword["folder"] == "Kits/Weapons" and sword["kind"] == "2d" and sword["tags"] == ["kit"]
    versions = client.get(f"/api/assets/{sword['id']}").json()["versions"]
    assert [v["step"] for v in versions] == [
        "brief",
        "_echo",
        "_echo",
    ]  # brief, the picture, its pixel art
    assert versions[0]["params"] == {"prompt": "a sword", "category": "icon"}
    picture = {"op": "image", "width": 1024, "height": 1024, "count": 1, "seed": 7, "cutout": True}
    assert versions[1]["params"] == picture and versions[1]["parent"] == versions[0]["version"]
    assert (
        versions[2]["params"] == {"height_px": 32}
        and k["items"][0]["version"] == versions[2]["version"]
    )


def test_bad_settings_are_refused_and_bad_params_stop_the_kit(client):
    for bad in (
        {"subjects": [], "folder": "Kits"},
        {"subjects": ["a"], "folder": ""},
        {"subjects": ["a"], "folder": "Kits", "category": "character"},
        {"subjects": ["a"], "folder": "Kits", "width": 1000},
    ):
        assert client.post("/api/kits", json=bad).status_code == 400, bad
    assert client.get("/api/assets").json() == []  # nothing made
    body = {"subjects": ["a", "b", "c"], "folder": "Kits", "pixel": {"fail": "bad_params"}}
    k = finish(client, client.post("/api/kits", json=body).json()["kit_id"])
    assert [i["status"] for i in k["items"]] == ["failed", "cancelled", "cancelled"] and k[
        "status"
    ] == "cancelled"
    assert client.get("/api/kits/nope").status_code == 404
