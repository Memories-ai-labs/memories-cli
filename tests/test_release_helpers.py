from __future__ import annotations

from pathlib import Path

import pytest

from memories_cli.errors import CliError
from memories_cli.release_helpers import (
    TAG_PREFIX,
    build_release_context,
    load_pyproject_version,
    normalize_release_tag,
    release_archive_name,
    release_archive_root,
    render_archive_readme,
)


def test_normalize_release_tag_accepts_plain_version() -> None:
    assert normalize_release_tag("0.1.0") == f"{TAG_PREFIX}0.1.0"


def test_normalize_release_tag_accepts_prefixed_tag() -> None:
    assert normalize_release_tag(f"{TAG_PREFIX}0.1.0") == f"{TAG_PREFIX}0.1.0"


def test_normalize_release_tag_rejects_blank_value() -> None:
    with pytest.raises(CliError) as excinfo:
        normalize_release_tag("   ")

    assert excinfo.value.code == "validation_error"
    assert "blank" in excinfo.value.message


def test_release_archive_helpers_return_versioned_platform_names() -> None:
    assert release_archive_root("0.1.0", "linux-x64") == "memories-v0.1.0-linux-x64"
    assert (
        release_archive_name("0.1.0", "linux-x64") == "memories-v0.1.0-linux-x64.tar.gz"
    )


def test_build_release_context_accepts_matching_release_tag_and_platform() -> None:
    pyproject_version = load_pyproject_version(
        Path(__file__).resolve().parents[1] / "pyproject.toml"
    )

    context = build_release_context(
        release_tag=f"{TAG_PREFIX}{pyproject_version}",
        pyproject_version=pyproject_version,
        platform="darwin-arm64",
    )

    assert context.release_tag == f"{TAG_PREFIX}{pyproject_version}"
    assert context.version == pyproject_version
    assert context.platform == "darwin-arm64"
    assert context.archive_name == f"memories-v{pyproject_version}-darwin-arm64.tar.gz"
    assert context.archive_root == f"memories-v{pyproject_version}-darwin-arm64"
    assert context.platform_display_name == "macOS Apple Silicon (macOS 13+)"
    assert context.runtime_contract == "macOS 13+ on Apple Silicon"


def test_build_release_context_rejects_version_mismatch() -> None:
    with pytest.raises(CliError) as excinfo:
        build_release_context(
            release_tag=f"{TAG_PREFIX}9.9.9",
            pyproject_version="0.1.0",
            platform="darwin-x64",
        )

    assert excinfo.value.code == "validation_error"
    assert "does not match" in excinfo.value.message


def test_build_release_context_rejects_unknown_platform() -> None:
    with pytest.raises(CliError) as excinfo:
        build_release_context(
            release_tag=f"{TAG_PREFIX}0.1.0",
            pyproject_version="0.1.0",
            platform="windows-x64",
        )

    assert excinfo.value.code == "validation_error"
    assert "Unsupported release platform" in excinfo.value.message


def test_render_archive_readme_for_darwin_x64_mentions_key_help_and_gatekeeper_note() -> (
    None
):
    readme = render_archive_readme("darwin-x64")

    assert "Set `MEMORIES_API_KEY`" in readme
    assert "Run `./memories --help`" in readme
    assert (
        "Public macOS release artifacts may be signed and notarized when Apple credentials are configured"
        in readme
    )
    assert "same CLI" in readme
    assert "Python package is the source of truth" in readme
    assert "manual approval in Gatekeeper" in readme


def test_render_archive_readme_for_linux_x64_mentions_glibc_and_ubuntu() -> None:
    readme = render_archive_readme("linux-x64")

    assert "`glibc >= 2.35`" in readme
    assert "Ubuntu 22.04" in readme
    assert "same CLI" in readme
    assert "Python package is the source of truth" in readme


def test_pyinstaller_spec_resolves_main_script_from_package_root() -> None:
    spec_path = Path(__file__).resolve().parents[1] / "packaging" / "memories.spec"
    spec_text = spec_path.read_text(encoding="utf-8")

    assert "Path(SPECPATH).resolve().parent" in spec_text
    assert "'src'" in spec_text
    assert "'memories_cli'" in spec_text
    assert "'__main__.py'" in spec_text
