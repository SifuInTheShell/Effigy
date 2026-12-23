import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from server import install, jobs, machine, models, settings, setup_report
from server.app import app

REAL_RUN = subprocess.run  # before any test replaces it


def _fake_report(monkeypatch, tmp_path):
    monkeypatch.setattr(
        machine,
        "check",
        lambda: [
            {
                "id": "gpu",
                "level": "ok",
                "label": r"GPU at C:\Users\ReportTester\private",
                "detail": "password=never include this",
            },
            {
                "id": "driver",
                "level": "warn",
                "label": "Driver 123.4 hf_secretTOKEN123456",
                "detail": "private detail",
            },
            {"id": "ram", "level": "warn", "label": "ReportTester prompt=private brief"},
        ],
    )
    monkeypatch.setattr(models, "GROUPS", {"alpha", "beta"})
    monkeypatch.setattr(
        models,
        "listing",
        lambda: [
            {"groups": ["alpha"], "installed": True, "name": "private-model-name"},
            {"groups": ["beta"], "installed": False, "name": "private-model-name"},
        ],
    )
    blender = tmp_path / "Blender 5.2" / "blender.exe"
    blender.parent.mkdir()
    blender.write_text("", encoding="utf-8")
    monkeypatch.setattr(settings, "_cache", {"blender_exe": str(blender)})
    monkeypatch.setattr(Path, "home", lambda: Path("C:/Users/ReportTester"))
    interpreters = tmp_path / "interpreters"
    interpreters.mkdir()
    torch_python = interpreters / ".venv-ml.exe"
    torch_python.write_text("", encoding="utf-8")
    monkeypatch.setattr(
        jobs,
        "venv_python",
        lambda name: torch_python if name == ".venv-ml" else interpreters / name,
    )

    def run(args, **kwargs):
        if (
            args[0] == "uname"
        ):  # platform.platform() asks uname on Linux and macOS, through subprocess.run
            return REAL_RUN(args, **kwargs)
        if args[0] == "git":
            return subprocess.CompletedProcess(args, 0, "v0.5.0\n", "")
        if args[-1] == "--version":
            assert kwargs["timeout"] == 5
            return subprocess.CompletedProcess(args, 0, "Blender 5.2.1\n", "")
        assert "import torch" in args[-1]
        assert kwargs["timeout"] == 20
        return subprocess.CompletedProcess(args, 0, "2.8.0+cu128\n12.8\n", "")

    monkeypatch.setattr(setup_report.subprocess, "run", run)


def test_report_is_allowlisted_read_only_and_redacted(monkeypatch, tmp_path):
    _fake_report(monkeypatch, tmp_path)
    before = dict(jobs.JOBS)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("the report must not mutate state or make network calls")

    monkeypatch.setattr(install, "environments", forbidden)
    monkeypatch.setattr(jobs, "submit", forbidden)
    monkeypatch.setattr(settings, "write", forbidden)
    monkeypatch.setattr("socket.create_connection", forbidden)
    monkeypatch.setattr("urllib.request.urlopen", forbidden)

    text = setup_report.report()

    assert "App: v0.5.0" in text
    assert "OS: " in text and "Torch: 2.8.0+cu128 (CUDA/HIP 12.8)" in text
    assert "GPU at <path> [ok]" in text
    assert "Driver 123.4 <redacted> [warn]" in text
    assert "<user> <redacted> [warn]" in text
    assert "alpha: complete" in text and "beta: missing" in text
    assert ".venv-ml: present" in text
    assert "Configured Blender: 5.2.1" in text
    for secret in (
        "ReportTester",
        "C:\\Users",
        "hf_secret",
        "private-model-name",
        "password=",
        "private detail",
        "brief",
    ):
        assert secret not in text
    assert jobs.JOBS == before


def test_report_api_returns_plain_text(monkeypatch, tmp_path):
    _fake_report(monkeypatch, tmp_path)
    response = TestClient(app).get("/api/setup/report")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert response.headers["cache-control"] == "no-store"
    assert response.text.startswith("Effigy support report\n")
    assert "C:\\Users" not in response.text


def test_version_probe_timeouts_are_unknown_without_raw_output(monkeypatch, tmp_path):
    _fake_report(monkeypatch, tmp_path)

    def run(args, **kwargs):
        if args[0] == "uname":
            return REAL_RUN(args, **kwargs)
        if args[0] == "git":
            return subprocess.CompletedProcess(args, 0, "v0.5.0\n", "")
        raise subprocess.TimeoutExpired(
            args, kwargs["timeout"], output="C:\\Users\\secret\\traceback"
        )

    monkeypatch.setattr(setup_report.subprocess, "run", run)
    text = setup_report.report()

    assert "Torch: unknown (probe failed or timed out)" in text
    assert "Configured Blender: configured; version unknown" in text
    assert "traceback" not in text and "C:\\Users" not in text
