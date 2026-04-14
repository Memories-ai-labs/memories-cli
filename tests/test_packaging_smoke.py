from __future__ import annotations

import shlex
import subprocess
import sys
from pathlib import Path


def test_readme_install_command_generates_memories_help_entry_point() -> None:
    package_root = Path(__file__).resolve().parents[1]
    repo_root = package_root.parents[1]
    python = Path(sys.executable)
    memories = python.with_name("memories")
    readme = (package_root / "README.md").read_text(encoding="utf-8")
    install_command = next(
        line.strip()
        for line in readme.splitlines()
        if line.strip().startswith("python3 -m pip install -e ")
    )
    shell_install_command = install_command.replace(
        "python3", shlex.quote(str(python)), 1
    )

    install = subprocess.run(
        [
            "zsh",
            "-fc",
            f"{shell_install_command} --no-deps",
        ],
        cwd=repo_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert install.returncode == 0, install.stderr or install.stdout
    assert memories.exists()

    help_result = subprocess.run(
        [str(memories), "--help"],
        cwd=package_root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert help_result.returncode == 0, help_result.stderr or help_result.stdout
    assert "usage: memories" in help_result.stdout
    assert "v1" in help_result.stdout
    assert "v2" in help_result.stdout
    assert "raw" in help_result.stdout
