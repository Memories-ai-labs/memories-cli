from __future__ import annotations

import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from memories_cli.release_helpers import (
    build_release_context,
    load_pyproject_version,
    render_archive_readme,
)


def _mark_executable(path: Path) -> Path:
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def run_pyinstaller_build(package_root: Path, dist_dir: Path, work_dir: Path) -> Path:
    package_root = package_root.resolve()
    dist_dir = dist_dir.resolve()
    work_dir = work_dir.resolve()
    spec_path = package_root / "packaging" / "memories.spec"

    shutil.rmtree(dist_dir, ignore_errors=True)
    shutil.rmtree(work_dir, ignore_errors=True)
    dist_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--clean",
            "--noconfirm",
            "--distpath",
            str(dist_dir),
            "--workpath",
            str(work_dir),
            str(spec_path),
        ],
        cwd=package_root,
        check=True,
    )

    return _mark_executable(dist_dir / "memories")


def package_release_archive(
    *,
    binary_path: Path,
    release_tag: str,
    pyproject_path: Path,
    platform: str,
    output_dir: Path,
) -> Path:
    binary_path = binary_path.resolve()
    pyproject_path = pyproject_path.resolve()
    output_dir = output_dir.resolve()

    version = load_pyproject_version(pyproject_path)
    context = build_release_context(
        release_tag=release_tag,
        pyproject_version=version,
        platform=platform,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    archive_path = output_dir / context.archive_name

    with tempfile.TemporaryDirectory(prefix="memories-release-") as temp_dir:
        stage_root = Path(temp_dir) / context.archive_root
        stage_root.mkdir(parents=True, exist_ok=True)

        staged_binary = _mark_executable(
            shutil.copy2(binary_path, stage_root / "memories")
        )
        staged_readme = stage_root / "README.txt"
        staged_readme.write_text(render_archive_readme(platform), encoding="utf-8")

        with tarfile.open(archive_path, "w:gz") as archive:
            archive.add(stage_root, arcname=context.archive_root, recursive=False)
            archive.add(staged_binary, arcname=f"{context.archive_root}/memories")
            archive.add(staged_readme, arcname=f"{context.archive_root}/README.txt")

    return archive_path
