"""Launcher argument/error checks; no dependency installation or app-data writes."""
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "start.sh"


def run_script(*arguments, cwd=None):
    return subprocess.run(
        ["bash", str(SCRIPT), *arguments],
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=15,
        env=os.environ.copy(),
    )


def test_help_from_another_directory(tmp_path):
    result = run_script("--help", cwd=tmp_path)
    assert result.returncode == 0
    assert "--demo" in result.stdout and "--python" in result.stdout
    assert not (tmp_path / ".venv").exists()


@pytest.mark.parametrize("arguments", [
    ("--unknown",), ("--port",), ("--python",), ("--port", "0"), ("--port", "65536"),
])
def test_invalid_arguments_fail_before_setup(arguments, tmp_path):
    result = run_script(*arguments, "--venv", str(tmp_path / "untouched"), cwd=tmp_path)
    assert result.returncode != 0
    assert not (tmp_path / "untouched").exists()


def test_busy_port_fails_without_creating_environment(tmp_path):
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = str(listener.getsockname()[1])
        result = run_script("--port", port, "--venv", str(tmp_path / "untouched"))
    assert result.returncode != 0
    assert "Cannot bind" in result.stderr
    assert not (tmp_path / "untouched").exists()


def test_existing_unrelated_directory_is_preserved(tmp_path):
    marker = tmp_path / "keep.txt"
    marker.write_text("Existing user data")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = str(probe.getsockname()[1])
    result = run_script("--port", port, "--venv", str(tmp_path), "--python", sys.executable)
    assert result.returncode != 0
    assert "not a Python virtual environment" in result.stderr
    assert marker.read_text() == "Existing user data"
    assert not (tmp_path / "pyvenv.cfg").exists()
