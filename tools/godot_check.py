"""Research 20's headless Godot harness (SP1's plan, built in SP4's part 2): a godot-skeleton2d export opened by a
headless Godot 4 in a scratch project (imported, then `tests/godot/check_rig.gd` run on it): its bones and sprites,
every clip played through for its `rig_event` signals and sampled at the given times; JSON back. The binary:
`EFFIGY_GODOT` (`tests/test_godot_rig.py` skips without it). Headless: no window, no GPU driver.
ponytail: no pinned download yet (research 20 SP1's `server/godot_install.py`); the owner's Godot 4.3 or later.

    python tools/godot_check.py <export folder> <scene.tscn> ['{"win": [0.1, 0.5]}']
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tests" / "godot" / "check_rig.gd"


def check(
    export_dir: Path, scene: str, times: dict[str, list[float]], godot: str | None = None
) -> dict:
    """What Godot makes of `export_dir`/`scene`: {"bones", "sprites", "signal", "clips": {name: {"length",
    "events": [[name, position]], "samples": [{"time", "bones": {name: [x, y, rotation, sx, sy]}, "sprites":
    {name: [r, g, b, a, region x, region y]}}]}}} (Godot's frame: y down, radians)."""
    godot = godot or os.environ["EFFIGY_GODOT"]
    with tempfile.TemporaryDirectory() as tmp:
        proj = Path(tmp)
        (proj / "project.godot").write_text(
            'config_version=5\n\n[application]\n\nconfig/name="effigy_check"\n'
        )
        shutil.copytree(export_dir, proj / "rig")
        shutil.copy(SCRIPT, proj / "check_rig.gd")
        (proj / "times.json").write_text(json.dumps(times))
        base = [godot, "--headless", "--path", str(proj)]
        subprocess.run([*base, "--import"], capture_output=True, timeout=300, check=False)
        args = [
            "--script",
            "res://check_rig.gd",
            "--",
            f"res://rig/{scene}",
            str(proj / "times.json"),
            str(proj / "out.json"),
        ]
        r = subprocess.run([*base, *args], capture_output=True, text=True, timeout=300, check=False)
        if not (proj / "out.json").is_file():
            raise RuntimeError(
                f"Godot did not check {scene}:\n{r.stdout[-3000:]}\n{r.stderr[-3000:]}"
            )
        return json.loads((proj / "out.json").read_text())


if __name__ == "__main__":
    print(
        json.dumps(
            check(
                Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3]) if len(sys.argv) > 3 else {}
            ),
            indent=1,
        )
    )
