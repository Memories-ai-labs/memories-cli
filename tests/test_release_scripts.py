from __future__ import annotations

import tarfile
from pathlib import Path

from memories_cli.release_helpers import TAG_PREFIX, load_pyproject_version
from memories_cli.release_packaging import package_release_archive


def test_package_release_archive_stages_binary_and_readme_under_archive_root(
    tmp_path: Path,
) -> None:
    package_root = Path(__file__).resolve().parents[1]
    pyproject_path = package_root / "pyproject.toml"
    version = load_pyproject_version(pyproject_path)
    binary_path = tmp_path / "memories"
    binary_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")

    archive_path = package_release_archive(
        binary_path=binary_path,
        release_tag=f"{TAG_PREFIX}{version}",
        pyproject_path=pyproject_path,
        platform="linux-x64",
        output_dir=tmp_path / "dist",
    )

    assert archive_path.name == f"memories-v{version}-linux-x64.tar.gz"

    with tarfile.open(archive_path, "r:gz") as archive:
        members = sorted(
            member.name
            + ("/" if member.isdir() and not member.name.endswith("/") else "")
            for member in archive.getmembers()
        )
        readme = archive.extractfile(f"memories-v{version}-linux-x64/README.txt")

        assert readme is not None
        readme_text = readme.read().decode("utf-8")

    assert members == [
        f"memories-v{version}-linux-x64/",
        f"memories-v{version}-linux-x64/README.txt",
        f"memories-v{version}-linux-x64/memories",
    ]
    assert "Set `MEMORIES_API_KEY`" in readme_text
    assert "Run `./memories --help`" in readme_text
