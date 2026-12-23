"""A local, read-only support report for Setup."""

import os
import platform
import re
import subprocess
from pathlib import Path

from server import jobs, machine, models, settings

ROOT = Path(__file__).resolve().parents[1]
_TOKEN = re.compile(r"(?i)\b(?:hf_[a-z0-9]{8,}|gh[pousr]_[a-z0-9_]{12,})\b")
_WIN_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]|\\\\)[^\s,;]+")
_POSIX_PATH = re.compile(r"(?<![\w])/(?:[^/\s,;]+/)*[^/\s,;]+")
_SECRET = re.compile(r"(?i)\b(?:token|password|secret|prompt)\s*[:=]\s*[^\r\n,;]+")
_VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9.+_-]{0,39}\Z")


def _safe(value: str) -> str:
    """Keep report labels readable while stripping paths and common secret-shaped values."""
    text = str(value).replace("\r", " ").replace("\n", " ")
    text = _SECRET.sub("<redacted>", text)
    text = _TOKEN.sub("<redacted>", text)
    text = _WIN_PATH.sub("<path>", text)
    text = _POSIX_PATH.sub("<path>", text)
    user = Path.home().name
    if user:
        text = re.sub(rf"(?i)(?<![\w]){re.escape(user)}(?![\w])", "<user>", text)
    return text[:180]


def _version() -> str:
    version_file = ROOT / "VERSION"
    try:
        value = version_file.read_text(encoding="utf-8").strip()
        if _VERSION.fullmatch(value):
            return value
    except OSError:
        pass
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "describe", "--tags", "--always"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        value = result.stdout.strip()
        return value if result.returncode == 0 and _VERSION.fullmatch(value) else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def _torch() -> str:
    python = jobs.venv_python(".venv-ml")
    if not python.is_file():
        return "not installed"
    code = "import torch; print(torch.__version__); print(torch.version.cuda or torch.version.hip or '')"
    try:
        result = subprocess.run(
            [str(python), "-c", code],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown (probe failed or timed out)"
    if result.returncode:
        return "unknown (probe failed)"
    lines = result.stdout.splitlines()
    if not lines or not _VERSION.fullmatch(lines[0].strip()):
        return "unknown (version unavailable)"
    backend = lines[1].strip() if len(lines) > 1 else ""
    if backend and not _VERSION.fullmatch(backend):
        backend = "unknown"
    return f"{lines[0].strip()} (CUDA/HIP {backend or 'not reported'})"


def _blender() -> str:
    """Ask only the configured executable for its version; never connect to a running Blender."""
    configured = settings.read().get("blender_exe")
    if not configured:
        return "not configured"
    path = Path(os.fspath(configured))
    if not path.is_file():
        return "configured; executable unavailable"
    try:
        result = subprocess.run(
            [str(path), "--version"], capture_output=True, text=True, timeout=5, check=False
        )
    except (OSError, subprocess.SubprocessError):
        return "configured; version unknown"
    if result.returncode == 0 and result.stdout.splitlines():
        match = re.match(r"(?i)^Blender\s+(\d+\.\d+(?:\.\d+)?)\b", result.stdout.splitlines()[0])
        if match:
            return match.group(1)
    return "configured; version unknown"


def report() -> str:
    """Return only allowlisted, sanitized values; this function has no write or network operations."""
    checks = machine.check()
    rows = [
        f"- {_safe(row['label'])} [{row['level']}]"
        for row in checks
        if row.get("level") in {"ok", "warn", "bad"} and isinstance(row.get("label"), str)
    ]

    by_group = {group: [] for group in models.GROUPS}
    for row in models.listing():
        for group in row["groups"]:
            if group in by_group:
                by_group[group].append(bool(row["installed"]))

    lines = [
        "Effigy support report",
        f"App: {_version()}",
        f"OS: {_safe(platform.platform())}",
        f"Torch: {_torch()}",
        "",
        "Setup checks (labels and levels only):",
        *(rows or ["- unavailable"]),
        "",
        "Model groups (manifest size checks):",
        *[
            f"- {group}: {'complete' if states and all(states) else 'missing'}"
            for group, states in sorted(by_group.items())
        ],
        "",
        "Python environments (presence only):",
        *[
            f"- {name}: {'present' if jobs.venv_python(name).is_file() else 'missing'}"
            for name in jobs.VENV_GROUP
        ],
        "",
        f"Configured Blender: {_blender()}",
        "",
        "No prompts, project data, model filenames, paths, credentials, logs, or network results are included.",
    ]
    return "\n".join(lines) + "\n"
