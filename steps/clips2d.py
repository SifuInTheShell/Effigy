"""A skeletal rig's clips changed without making it again (research 20 SP2, 2026-12-03): added, replaced or
re-timed on the same art.

op run on a rig2d (or clips2d) version → the same files as rig2d (rig2d.json, parts/, preview.webp, report.json),
the art copied. params: {clips: [names, or {"name", "intensity", "duration", "loop"}] (from `_clips2d.BUILDERS`; a background's from `_clips2d.BACKGROUND`),
intensity: 0.5 (the default of every clip), replace: false (true: only these clips; false: these added, an
existing one of the same name made again), particle: coin | star (SP4: a burst's picture, when the rig has no
burst yet)}. The rig's template and size stay its own.
"""

import json
import shutil
from pathlib import Path

from PIL import Image

from steps import _rig2d, rig2d
from steps._common import StepError, main, progress


def run(op, in_dir, out_dir, params):
    if op not in ("run", "generate"):
        raise StepError("bad_params", f"unknown op {op!r} (run)")
    src = Path(in_dir or "")
    meta = json.loads((src / "meta.json").read_text(encoding="utf-8")) if in_dir else {}
    if "rig" not in meta.get("outputs", {}):
        raise StepError("missing_input", "clips2d needs a skeletal rig (rig2d)")
    rig = json.loads((src / meta["outputs"]["rig"]).read_text(encoding="utf-8"))
    kind = rig["meta"].get("kind", "symbol")  # a background takes its own clips
    asked = {
        k: params[k] for k in ("particle",) if k in params
    }  # a burst's picture, when the rig has none yet
    p = rig2d._params(
        {"kind": kind, "clips": params.get("clips", []), "intensity": params.get("intensity", 0.5)}
        | asked
    )
    replace = params.get("replace", False)
    if not isinstance(replace, bool):
        raise StepError("bad_params", "replace: true or false")
    if replace:
        rig["animations"] = {}
    pictures = {i: Image.open(src / i).convert("RGBA") for i in _rig2d.images(rig)}
    rig = rig2d.animate(rig, p, pictures)
    if errors := _rig2d.validate(rig):
        raise StepError("failed", f"the rig does not hold: {errors}")
    out = Path(out_dir)
    shutil.copytree(src / "parts", out / "parts", dirs_exist_ok=True)
    for path, pic in pictures.items():
        if not (out / path).exists():  # a part the clips added (the shine's band)
            pic.save(out / path)
    (out / "rig2d.json").write_text(json.dumps(rig, indent=1), encoding="utf-8")
    progress(0.5, "preview")
    frames = rig2d.preview(rig, pictures, out)
    report = {
        "kind": rig["meta"]["kind"],
        "template": rig["meta"]["template"],
        "bones": len(rig["bones"]),
        "slots": len(rig["slots"]),
        "parts": len(pictures),
        "size": rig["size"],
        "clips": {
            n: {"duration": a["duration"], "loop": a["loop"]} for n, a in rig["animations"].items()
        },
        "events": rig2d.events(rig),
        "budget": rig2d.budget(rig, pictures),
        "preview_frames": frames,
    }
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return {"outputs": rig2d.outputs(pictures), "metrics": report}


if __name__ == "__main__":
    main(run)
