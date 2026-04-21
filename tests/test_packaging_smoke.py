from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


PACKAGE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PACKAGE_ROOT.parents[1]
README_PATH = PACKAGE_ROOT / "README.md"


def _readme_text() -> str:
    return README_PATH.read_text(encoding="utf-8")


def test_readme_documents_developer_install_commands() -> None:
    readme = _readme_text()

    assert "python3 -m venv .venv" in readme
    assert "source .venv/bin/activate" in readme
    assert 'python3 -m pip install -e "tools/memories-cli[dev]"' in readme


def test_readme_documents_install_lane_order() -> None:
    readme = _readme_text()

    lane_1_position = readme.index("### Lane 1: Developer/Internal Install From Source")
    lane_2_position = readme.index("### Lane 2: External Install With Curl")
    lane_3_position = readme.index("### Lane 3: Manual Install From GitHub Releases")

    assert lane_1_position < lane_2_position < lane_3_position


def test_readme_documents_external_install_lanes() -> None:
    readme = _readme_text()

    assert "### Lane 2: External Install With Curl" in readme
    assert "The curl installer is the primary external install path." in readme
    assert (
        '(tmp="$(mktemp)" && curl -fsSL https://raw.githubusercontent.com/'
        "Memories-ai-labs/luci-oc-skills/main/tools/memories-cli/install.sh "
        '-o "$tmp" && sh "$tmp"; status=$?; rm -f "$tmp"; exit $status)'
    ) in readme
    assert (
        '(tmp="$(mktemp)" && curl -fsSL https://raw.githubusercontent.com/'
        "Memories-ai-labs/luci-oc-skills/main/tools/memories-cli/install.sh "
        '-o "$tmp" && sh "$tmp" --version 0.1.3; status=$?; rm -f "$tmp"; '
        "exit $status)"
    ) in readme
    assert (
        '(tmp="$(mktemp)" && curl -fsSL https://raw.githubusercontent.com/'
        "Memories-ai-labs/luci-oc-skills/main/tools/memories-cli/install.sh "
        '-o "$tmp" && sh "$tmp" --bin-dir ~/.local/bin --force; status=$?; '
        'rm -f "$tmp"; exit $status)'
    ) in readme
    assert (
        "curl -fsSL https://raw.githubusercontent.com/Memories-ai-labs/"
        "luci-oc-skills/main/tools/memories-cli/install.sh | sh"
    ) not in readme
    assert "published `memories-cli-v*` GitHub releases" in readme
    assert "### Lane 3: Manual Install From GitHub Releases" in readme
    assert "manual fallback lane" in readme
    assert "sha256sums.txt" in readme
    assert "Download `sha256sums.txt` and verify the archive against it." in readme
    assert "GitHub Releases" in readme
    assert "memories-v<version>-darwin-arm64.tar.gz" in readme
    assert "memories-v<version>-linux-x64.tar.gz" in readme
    assert "Intel macOS users should use the source install lane for now." in readme
    assert "MEMORIES_API_KEY" in readme
    assert "macOS 13+" in readme
    assert "glibc >= 2.35" in readme
    assert "./memories --help" in readme
    assert "may be unsigned" in readme
    assert "Gatekeeper" in readme


def test_readme_install_command_creates_memories_and_pytest_entrypoints(
    tmp_path: Path,
) -> None:
    readme = _readme_text()
    install_command = next(
        line.strip()
        for line in readme.splitlines()
        if line.strip().startswith(
            'python3 -m pip install -e "tools/memories-cli[dev]"'
        )
    )
    venv_dir = tmp_path / "packaging-venv"
    create_venv = subprocess.run(
        [sys.executable, "-m", "venv", str(venv_dir)],
        cwd=REPO_ROOT,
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
        ["/bin/sh", "-fc", install_command],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert install.returncode == 0, install.stderr or install.stdout
    assert memories.exists()

    pytest_result = subprocess.run(
        [str(bin_dir / "pytest"), "--version"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )

    assert pytest_result.returncode == 0, pytest_result.stderr or pytest_result.stdout
    assert "pytest " in pytest_result.stdout

    help_result = subprocess.run(
        [str(memories), "--help"],
        cwd=PACKAGE_ROOT,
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
