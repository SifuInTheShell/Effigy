"""A kit (research 21's 2D-7, 2026-12-03): N subjects drawn alike into one library folder (icons, items, UI panels),
each a 2D asset with its brief and one picture made with the kit's category, size, style and seed, cut out; with
`pixel` its pixel art too, every subject on the same palette. One subject after another (the picture model runs one
at a time); a failed subject never stops the rest, but bad params stop the kit (the rest would fail alike). The
atlas of the set is 2D-3's (`library.export_atlas`) once they are done.
"""

import random
import threading
import time
import uuid

from server import jobs, library
from server.library import ApiError

CATEGORIES = (
    "icon",
    "item",
    "ui",
    "portrait",
    "picture",
)  # brief's 2D categories that make one thing each
PICTURE_STEP, PIXEL_STEP = "concepts", "pixelize"  # the tests run steps._echo instead
KITS: dict[str, dict] = {}
_one = threading.Lock()  # one kit at a time; a second waits for it


def plan(
    subjects: list[str],
    category: str,
    folder: str,
    width: int = 1024,
    height: int = 1024,
    style: str | None = None,
    seed: int | None = None,
    cutout: bool = True,
    pixel: dict | None = None,
) -> dict:
    """The kit's settings, checked before any asset is made (400 otherwise)."""
    names = [s.strip() for s in subjects if isinstance(s, str)]
    if not (1 <= len(names) == len(subjects) <= 32 and all(0 < len(s) <= 200 for s in names)):
        raise ApiError(400, "bad_params", "subjects: 1-32 descriptions, each 1-200 characters")
    if category not in CATEGORIES:
        raise ApiError(400, "bad_params", f"category: one of {CATEGORIES}")
    if not all(isinstance(x, int) and x % 64 == 0 and 256 <= x <= 2048 for x in (width, height)):
        raise ApiError(400, "bad_params", "width and height: multiples of 64 from 256 to 2048")
    if pixel is not None and not isinstance(pixel, dict):
        raise ApiError(
            400,
            "bad_params",
            'pixel: pixelize\'s params, e.g. {"height_px": 32, "palette": "pico-8"}',
        )
    folder = library.folder_path(folder)
    if not folder:
        raise ApiError(400, "bad_params", "folder: the library folder the kit goes into")
    seed = random.randrange(2**31) if seed is None else seed
    concepts = {
        "op": "image",
        "width": width,
        "height": height,
        "count": 1,
        "seed": seed,
        "cutout": cutout,
    }
    return {
        "folder": folder,
        "category": category,
        "concepts": concepts | ({"lora": style} if style else {}),
        "pixel": pixel,
        "items": [{"subject": s, "status": "queued"} for s in names],
    }


def _step(k: dict, asset_id: str, step: str, parent: str | None, params: dict) -> str:
    """Run one step and wait for it: its version, or the job's error raised."""
    job, _ = jobs.submit(asset_id, step, parent, params)
    while job.status in ("queued", "running"):
        if k["cancel"]:
            jobs.cancel(job.id)
        time.sleep(0.2)
    if job.status != "done":
        error = job.error or {}
        raise ApiError(500, error.get("code", job.status), error.get("message", job.status))
    return job.version


def _make(it: dict, k: dict) -> None:
    """One subject: its asset in the kit's folder, the brief, the picture, its pixel art."""
    asset = library.create_asset(it["subject"], kind="2d")
    it["asset_id"] = asset["id"]
    library.update_asset(asset["id"], folder=k["folder"], tags=["kit"])
    jobs.publish("kit", public(k))
    brief = _step(
        k, asset["id"], "brief", None, {"prompt": it["subject"], "category": k["category"]}
    )
    it["version"] = _step(k, asset["id"], PICTURE_STEP, brief, k["concepts"])
    if k["pixel"] is not None:
        it["version"] = _step(k, asset["id"], PIXEL_STEP, it["version"], k["pixel"])


def _run(k: dict) -> None:
    with _one:
        for it in k["items"]:
            if k["cancel"]:
                it["status"] = "cancelled"
                continue
            it["status"] = "running"
            jobs.publish("kit", public(k))
            try:
                _make(it, k)
                it["status"] = "done"
            except Exception as e:  # noqa: BLE001 - one bad subject never stops the rest
                it |= {"status": "failed", "error": str(e)}
                if (
                    getattr(e, "code", "") == "bad_params"
                ):  # the same params for all: the rest would fail alike
                    k["cancel"] = True
        k["status"] = "cancelled" if k["cancel"] else "done"
        jobs.publish("kit", public(k))


def start(**settings) -> dict:
    k = plan(**settings) | {"kit_id": uuid.uuid4().hex[:12], "status": "running", "cancel": False}
    KITS[k["kit_id"]] = k
    threading.Thread(target=_run, args=(k,), daemon=True).start()
    return {
        "kit_id": k["kit_id"],
        "items": len(k["items"]),
        "folder": k["folder"],
        "seed": k["concepts"]["seed"],
    }


def get(kit_id: str) -> dict:
    if kit_id not in KITS:
        raise ApiError(404, "not_found", f"no kit {kit_id!r}")
    return KITS[kit_id]


def public(k: dict) -> dict:
    counts: dict[str, int] = {}
    for it in k["items"]:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    return {key: k[key] for key in ("kit_id", "folder", "status", "items")} | {"counts": counts}


def cancel(kit_id: str) -> None:
    """The running subject's job is cancelled, the subjects after it are not started."""
    get(kit_id)["cancel"] = True
