from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def test_readme_documents_virtualenv_install_and_test_flow() -> None:
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(
        encoding="utf-8"
    )

    assert "python3 -m venv .venv" in readme
    assert "source .venv/bin/activate" in readme
    assert 'python3 -m pip install -e "tools/memories-cli[dev]"' in readme
    assert "python3 -m pytest tools/memories-cli/tests -q" in readme


def test_readme_install_command_generates_memories_help_entry_point(
    tmp_path: Path,
) -> None:
    package_root = Path(__file__).resolve().parents[1]
    repo_root = package_root.parents[1]
    readme = (package_root / "README.md").read_text(encoding="utf-8")
    install_command = next(
        line.strip()
        for line in readme.splitlines()
        if line.strip().startswith("python3 -m pip install -e ")
    )
    venv_dir = tmp_path / "packaging-venv"
    create_venv = subprocess.run(
        [sys.executable, "-m", "venv", str(venv_dir)],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert create_venv.returncode == 0, create_venv.stderr or create_venv.stdout

    bin_dir = venv_dir / "bin"
    memories = bin_dir / "memories"
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env["PATH"] = f"{bin_dir}{os.pathsep}{env.get('PATH', '')}"
    env["VIRTUAL_ENV"] = str(venv_dir)

    install = subprocess.run(
        [
            "zsh",
            "-fc",
            install_command,
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert install.returncode == 0, install.stderr or install.stdout
    assert memories.exists()

    pytest_result = subprocess.run(
        [str(bin_dir / "python"), "-m", "pytest", "--version"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert pytest_result.returncode == 0, pytest_result.stderr or pytest_result.stdout
    assert "pytest " in pytest_result.stdout

    help_result = subprocess.run(
        [str(memories), "--help"],
        cwd=package_root,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert help_result.returncode == 0, help_result.stderr or help_result.stdout
    assert "usage: memories" in help_result.stdout
    assert "v1" in help_result.stdout
    assert "v2" in help_result.stdout
    assert "raw" in help_result.stdout
