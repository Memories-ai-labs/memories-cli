from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import tomllib

from memories_cli.errors import CliError

TAG_PREFIX = "memories-cli-v"

_SUPPORTED_PLATFORMS = {
    "darwin-arm64": {
        "display_name": "macOS Apple Silicon (macOS 13+)",
        "runtime_contract": "macOS 13+ on Apple Silicon",
        "signing_required": True,
    },
    "darwin-x64": {
        "display_name": "macOS Intel (macOS 13+)",
        "runtime_contract": "macOS 13+ on Intel",
        "signing_required": True,
    },
    "linux-x64": {
        "display_name": "Linux x86_64 (`glibc >= 2.35`)",
        "runtime_contract": "x86_64 Linux with `glibc >= 2.35`, validated on Ubuntu 22.04",
        "signing_required": False,
    },
}


@dataclass(frozen=True)
class ReleaseContext:
    release_tag: str
    version: str
    platform: str
    archive_name: str
    archive_root: str
    platform_display_name: str
    runtime_contract: str
    signing_required: bool


def load_pyproject_version(pyproject_path: Path) -> str:
    with pyproject_path.open("rb") as handle:
        pyproject_data = tomllib.load(handle)
    return str(pyproject_data["project"]["version"])


def build_release_context(
    *, release_tag: str, pyproject_version: str, platform: str
) -> ReleaseContext:
    platform_metadata = _SUPPORTED_PLATFORMS.get(platform)
    if platform_metadata is None:
        raise CliError(
            "validation_error",
            f"Unsupported release platform: {platform}",
        )

    expected_tag = f"{TAG_PREFIX}{pyproject_version}"
    if release_tag != expected_tag:
        raise CliError(
            "validation_error",
            f"Release tag {release_tag!r} does not match project version {pyproject_version!r}",
        )

    archive_root = f"memories-v{pyproject_version}-{platform}"
    return ReleaseContext(
        release_tag=release_tag,
        version=pyproject_version,
        platform=platform,
        archive_name=f"{archive_root}.tar.gz",
        archive_root=archive_root,
        platform_display_name=platform_metadata["display_name"],
        runtime_contract=platform_metadata["runtime_contract"],
        signing_required=bool(platform_metadata["signing_required"]),
    )


def render_archive_readme(platform: str) -> str:
    context = build_release_context(
        release_tag=f"{TAG_PREFIX}0.0.0",
        pyproject_version="0.0.0",
        platform=platform,
    )
    if context.signing_required:
        platform_notes = [
            "Public macOS release artifacts are signed and notarized.",
            "Any unsigned macOS artifacts are for internal validation only.",
        ]
    else:
        platform_notes = [
            "This build targets x86_64 Linux with `glibc >= 2.35`.",
            "Validation coverage currently targets Ubuntu 22.04.",
        ]

    return "\n".join(
        [
            "# memories CLI",
            "",
            f"Platform: {context.platform_display_name}",
            f"Runtime contract: {context.runtime_contract}",
            "",
            "## Quick start",
            "1. Set `MEMORIES_API_KEY` to a valid memories.ai API credential.",
            "2. Run `./memories --help` to confirm the binary launches.",
            "",
            "This binary is a packaged form of the same CLI; the Python package is the source of truth.",
            "",
            "## Notes",
            *platform_notes,
        ]
    )
