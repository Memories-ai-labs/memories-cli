from __future__ import annotations

import hashlib
import http.server
import json
import os
import subprocess
import tarfile
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from memories_cli.release_helpers import (
    TAG_PREFIX,
    release_archive_name,
    release_archive_root,
)

PACKAGE_ROOT = Path(__file__).resolve().parents[1]
INSTALL_SCRIPT = PACKAGE_ROOT / "install.sh"
REPO_SLUG = "Memories-ai-labs/luci-oc-skills"
FIXTURE_BINARY = "#!/bin/sh\nprintf 'fixture-help\\n'\n"


def _release_entry(
    tag: str, *, prerelease: bool = False, draft: bool = False
) -> dict[str, object]:
    return {"tag_name": tag, "prerelease": prerelease, "draft": draft}


def _run_installer(
    tmp_path: Path,
    *,
    base_url: str,
    args: list[str] | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    command = ["sh", str(INSTALL_SCRIPT), *(args or [])]
    env = {
        "HOME": str(tmp_path / "home"),
        "MEMORIES_INSTALL_GITHUB_BASE_URL": base_url,
        "MEMORIES_INSTALL_REPO": REPO_SLUG,
        "MEMORIES_INSTALL_UNAME_S": "Linux",
        "MEMORIES_INSTALL_UNAME_M": "x86_64",
    }
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        command,
        cwd=PACKAGE_ROOT,
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def _write_release_files(
    root: Path,
    *,
    tag: str,
    platform: str,
    binary_text: str = FIXTURE_BINARY,
) -> None:
    version = tag.removeprefix(TAG_PREFIX)
    archive_root = release_archive_root(version, platform)
    archive_name = release_archive_name(version, platform)
    download_dir = root / REPO_SLUG / "releases" / "download" / tag
    staging_dir = root / "staging" / archive_root
    archive_path = download_dir / archive_name
    checksum_path = download_dir / "sha256sums.txt"
    binary_path = staging_dir / "memories"

    staging_dir.mkdir(parents=True, exist_ok=True)
    download_dir.mkdir(parents=True, exist_ok=True)
    binary_path.write_text(binary_text, encoding="utf-8")
    binary_path.chmod(0o755)

    with tarfile.open(archive_path, "w:gz") as archive:
        archive.add(staging_dir, arcname=archive_root)

    digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
    checksum_path.write_text(f"{digest}  {archive_name}\n", encoding="utf-8")


def _start_release_server(
    root: Path,
    *,
    latest_tag: str,
    release_tags: list[str] | None = None,
    release_pages: list[list[str | dict[str, object]]] | None = None,
    tag_status_codes: dict[str, int] | None = None,
    request_log: list[str] | None = None,
) -> tuple[str, http.server.ThreadingHTTPServer, threading.Thread]:
    def normalize_entry(entry: str | dict[str, object]) -> dict[str, object]:
        if isinstance(entry, str):
            return _release_entry(entry)

        return {"prerelease": False, "draft": False, **entry}

    if release_pages is None:
        release_tags = (
            [] if release_tags is None and latest_tag == "releases" else release_tags
        )
        release_tags = release_tags or [latest_tag]
        release_pages = [[normalize_entry(tag) for tag in release_tags]]
    else:
        release_pages = [
            [normalize_entry(entry) for entry in page] for page in release_pages
        ]

    tag_status_codes = tag_status_codes or {}

    class ReleaseHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            parsed_url = urlparse(self.path)
            path = parsed_url.path
            query = parse_qs(parsed_url.query)
            api_releases_path = f"/repos/{REPO_SLUG}/releases"
            api_v3_releases_path = f"/api/v3/repos/{REPO_SLUG}/releases"
            latest_path = f"/{REPO_SLUG}/releases/latest"
            releases_path = f"/{REPO_SLUG}/releases"
            tag_prefix = f"/{REPO_SLUG}/releases/tag/"
            download_prefix = f"/{REPO_SLUG}/releases/download/"

            if request_log is not None:
                request_log.append(self.path)

            if path == api_releases_path or path == api_v3_releases_path:
                page = int(query.get("page", ["1"])[0])
                page_tags = (
                    release_pages[page - 1] if page <= len(release_pages) else []
                )
                body = json.dumps(page_tags).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == latest_path:
                redirect_path = (
                    releases_path
                    if latest_tag == "releases"
                    else f"{tag_prefix}{latest_tag}"
                )
                self.send_response(302)
                self.send_header("Location", redirect_path)
                self.end_headers()
                return

            if path == releases_path:
                body = b"releases"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path.startswith(tag_prefix):
                tag = path.removeprefix(tag_prefix)
                status_code = tag_status_codes.get(tag)
                if status_code is None:
                    download_dir = root / REPO_SLUG / "releases" / "download" / tag
                    status_code = (
                        200 if download_dir.is_dir() or tag == latest_tag else 404
                    )

                if status_code == 200:
                    body = tag.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

                self.send_error(status_code)
                return

            if path.startswith(download_prefix):
                relative_path = path.removeprefix("/")
                file_path = root / relative_path
                if file_path.is_file():
                    body = file_path.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/octet-stream")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return

            self.send_error(404)

        def log_message(self, format: str, *args: object) -> None:
            return

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), ReleaseHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return f"http://{host}:{port}", server, thread


def test_install_script_installs_latest_release_to_custom_bin_dir(
    tmp_path: Path,
) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"

    _write_release_files(tmp_path, tag=tag, platform=platform)
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.exists()
    assert f'export PATH="{bin_dir}:$PATH"' in result.stdout

    help_result = subprocess.run(
        [str(installed_binary)],
        cwd=PACKAGE_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )

    assert help_result.returncode == 0, help_result.stderr or help_result.stdout
    assert help_result.stdout.strip() == "fixture-help"


def test_install_script_uses_api_v3_for_latest_lookup_on_non_github_host(
    tmp_path: Path,
) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    request_log: list[str] = []

    _write_release_files(tmp_path, tag=tag, platform=platform)
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=tag,
        request_log=request_log,
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode == 0, result.stderr or result.stdout
    assert f"/api/v3/repos/{REPO_SLUG}/releases?per_page=100&page=1" in request_log


def test_install_script_installs_latest_memories_release_when_repo_has_newer_unrelated_release(
    tmp_path: Path,
) -> None:
    latest_memories_tag = f"{TAG_PREFIX}0.2.0"
    older_memories_tag = f"{TAG_PREFIX}0.1.0"
    unrelated_tag = "other-tool-v1.2.3"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    latest_binary = "#!/bin/sh\nprintf 'latest-memories\n'\n"
    older_binary = "#!/bin/sh\nprintf 'older-memories\n'\n"

    _write_release_files(
        tmp_path,
        tag=latest_memories_tag,
        platform=platform,
        binary_text=latest_binary,
    )
    _write_release_files(
        tmp_path,
        tag=older_memories_tag,
        platform=platform,
        binary_text=older_binary,
    )
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=unrelated_tag,
        release_tags=[unrelated_tag, latest_memories_tag, older_memories_tag],
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.read_text(encoding="utf-8") == latest_binary
    assert installed_binary.read_text(encoding="utf-8") != older_binary


def test_install_script_finds_latest_memories_release_on_later_release_page(
    tmp_path: Path,
) -> None:
    latest_memories_tag = f"{TAG_PREFIX}0.2.0"
    older_memories_tag = f"{TAG_PREFIX}0.1.0"
    unrelated_tags = [f"other-tool-v1.{index}.0" for index in range(101)]
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    latest_binary = "#!/bin/sh\nprintf 'page-two-latest\n'\n"
    older_binary = "#!/bin/sh\nprintf 'page-two-older\n'\n"

    _write_release_files(
        tmp_path,
        tag=latest_memories_tag,
        platform=platform,
        binary_text=latest_binary,
    )
    _write_release_files(
        tmp_path,
        tag=older_memories_tag,
        platform=platform,
        binary_text=older_binary,
    )
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=unrelated_tags[0],
        release_pages=[
            unrelated_tags[:100],
            [unrelated_tags[100], latest_memories_tag, older_memories_tag],
        ],
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.read_text(encoding="utf-8") == latest_binary
    assert installed_binary.read_text(encoding="utf-8") != older_binary


def test_install_script_skips_newer_memories_prerelease_for_default_install(
    tmp_path: Path,
) -> None:
    prerelease_tag = f"{TAG_PREFIX}0.3.0-beta.1"
    latest_stable_tag = f"{TAG_PREFIX}0.2.0"
    older_stable_tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    prerelease_binary = "#!/bin/sh\nprintf 'prerelease-build\n'\n"
    latest_stable_binary = "#!/bin/sh\nprintf 'stable-build\n'\n"
    older_stable_binary = "#!/bin/sh\nprintf 'older-stable\n'\n"

    _write_release_files(
        tmp_path,
        tag=prerelease_tag,
        platform=platform,
        binary_text=prerelease_binary,
    )
    _write_release_files(
        tmp_path,
        tag=latest_stable_tag,
        platform=platform,
        binary_text=latest_stable_binary,
    )
    _write_release_files(
        tmp_path,
        tag=older_stable_tag,
        platform=platform,
        binary_text=older_stable_binary,
    )
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=prerelease_tag,
        release_pages=[
            [
                {
                    "name": "Memories preview {beta}",
                    "tag_name": prerelease_tag,
                    "prerelease": True,
                },
                _release_entry(latest_stable_tag),
                _release_entry(older_stable_tag),
            ]
        ],
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.read_text(encoding="utf-8") == latest_stable_binary
    assert installed_binary.read_text(encoding="utf-8") != prerelease_binary
    assert installed_binary.read_text(encoding="utf-8") != older_stable_binary


def test_install_script_skips_newer_memories_draft_for_default_install(
    tmp_path: Path,
) -> None:
    draft_tag = f"{TAG_PREFIX}0.3.0"
    latest_stable_tag = f"{TAG_PREFIX}0.2.0"
    older_stable_tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    draft_binary = "#!/bin/sh\nprintf 'draft-build\n'\n"
    latest_stable_binary = "#!/bin/sh\nprintf 'stable-build\n'\n"
    older_stable_binary = "#!/bin/sh\nprintf 'older-stable\n'\n"

    _write_release_files(
        tmp_path,
        tag=draft_tag,
        platform=platform,
        binary_text=draft_binary,
    )
    _write_release_files(
        tmp_path,
        tag=latest_stable_tag,
        platform=platform,
        binary_text=latest_stable_binary,
    )
    _write_release_files(
        tmp_path,
        tag=older_stable_tag,
        platform=platform,
        binary_text=older_stable_binary,
    )
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=draft_tag,
        release_pages=[
            [
                _release_entry(draft_tag, draft=True),
                _release_entry(latest_stable_tag),
                _release_entry(older_stable_tag),
            ]
        ],
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.read_text(encoding="utf-8") == latest_stable_binary
    assert installed_binary.read_text(encoding="utf-8") != draft_binary
    assert installed_binary.read_text(encoding="utf-8") != older_stable_binary


def test_install_script_fails_when_only_unpublished_memories_releases_exist(
    tmp_path: Path,
) -> None:
    prerelease_tag = f"{TAG_PREFIX}0.3.0-beta.1"
    draft_tag = f"{TAG_PREFIX}0.3.0"

    _write_release_files(
        tmp_path,
        tag=prerelease_tag,
        platform="linux-x64",
    )
    _write_release_files(
        tmp_path,
        tag=draft_tag,
        platform="linux-x64",
    )
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=draft_tag,
        release_pages=[
            [
                _release_entry(prerelease_tag, prerelease=True),
                _release_entry(draft_tag, draft=True),
            ]
        ],
    )

    try:
        result = _run_installer(tmp_path, base_url=base_url)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert (
        "memories-cli releases exist, but no published stable releases exist yet"
        in result.stderr
    )


def test_install_script_rejects_checksum_mismatch(tmp_path: Path) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    version = tag.removeprefix(TAG_PREFIX)
    archive_name = release_archive_name(version, platform)
    archive_path = tmp_path / REPO_SLUG / "releases" / "download" / tag / archive_name

    _write_release_files(tmp_path, tag=tag, platform=platform)
    archive_path.write_bytes(archive_path.read_bytes() + b"corruption")
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(tmp_path, base_url=base_url)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode == 1
    assert f"Checksum verification failed for {archive_name}" in result.stderr


def test_install_script_accepts_explicit_version_without_prefix(tmp_path: Path) -> None:
    requested_tag = f"{TAG_PREFIX}0.1.0"
    latest_tag = f"{TAG_PREFIX}0.2.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    requested_binary = "#!/bin/sh\nprintf 'requested-version\\n'\n"
    latest_binary = "#!/bin/sh\nprintf 'latest-version\\n'\n"

    _write_release_files(
        tmp_path,
        tag=requested_tag,
        platform=platform,
        binary_text=requested_binary,
    )
    _write_release_files(
        tmp_path,
        tag=latest_tag,
        platform=platform,
        binary_text=latest_binary,
    )
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=latest_tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--version", "0.1.0", "--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    installed_binary = bin_dir / "memories"

    assert result.returncode == 0, result.stderr or result.stdout
    assert "Installed memories 0.1.0 (linux-x64)" in result.stdout
    assert installed_binary.read_text(encoding="utf-8") == requested_binary
    assert installed_binary.read_text(encoding="utf-8") != latest_binary


def test_install_script_rejects_unsupported_platform(tmp_path: Path) -> None:
    base_url, server, thread = _start_release_server(
        tmp_path, latest_tag=f"{TAG_PREFIX}0.1.0"
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            extra_env={
                "MEMORIES_INSTALL_UNAME_S": "Linux",
                "MEMORIES_INSTALL_UNAME_M": "arm64",
            },
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert "Supported targets: darwin-arm64, linux-x64" in result.stderr


def test_install_script_fails_clearly_for_intel_macos(tmp_path: Path) -> None:
    base_url, server, thread = _start_release_server(
        tmp_path, latest_tag=f"{TAG_PREFIX}0.1.0"
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            extra_env={
                "MEMORIES_INSTALL_UNAME_S": "Darwin",
                "MEMORIES_INSTALL_UNAME_M": "x86_64",
            },
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert (
        "Public Intel macOS release archives are temporarily unavailable"
        in result.stderr
    )


def test_install_script_fails_when_requested_version_does_not_exist(
    tmp_path: Path,
) -> None:
    available_tag = f"{TAG_PREFIX}0.1.0"

    _write_release_files(tmp_path, tag=available_tag, platform="linux-x64")
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=available_tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--version", "0.9.9"],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert "Release memories-cli-v0.9.9 does not exist" in result.stderr


def test_install_script_fails_when_no_release_has_been_published(
    tmp_path: Path,
) -> None:
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag="other-tool-v1.2.3",
        release_tags=["other-tool-v1.2.3"],
    )

    try:
        result = _run_installer(tmp_path, base_url=base_url)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert "No published memories-cli releases exist yet" in result.stderr


def test_install_script_requires_force_to_replace_existing_binary(
    tmp_path: Path,
) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    installed_binary = bin_dir / "memories"

    _write_release_files(tmp_path, tag=tag, platform=platform)
    bin_dir.mkdir(parents=True, exist_ok=True)
    installed_binary.write_text("old-content\n", encoding="utf-8")
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir)],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert "rerun with --force" in result.stderr
    assert installed_binary.read_text(encoding="utf-8") == "old-content\n"


def test_install_script_force_replaces_existing_binary(tmp_path: Path) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    installed_binary = bin_dir / "memories"

    _write_release_files(tmp_path, tag=tag, platform=platform)
    bin_dir.mkdir(parents=True, exist_ok=True)
    installed_binary.write_text("old-content\n", encoding="utf-8")
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir), "--force"],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode == 0, result.stderr or result.stdout
    assert installed_binary.read_text(encoding="utf-8") == FIXTURE_BINARY


def test_install_script_force_keeps_existing_binary_when_copy_fails(
    tmp_path: Path,
) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    bin_dir = tmp_path / "bin"
    installed_binary = bin_dir / "memories"
    wrapper_dir = tmp_path / "wrappers"
    failing_cp = wrapper_dir / "cp"

    _write_release_files(tmp_path, tag=tag, platform=platform)
    bin_dir.mkdir(parents=True, exist_ok=True)
    wrapper_dir.mkdir(parents=True, exist_ok=True)
    installed_binary.write_text("old-content\n", encoding="utf-8")
    failing_cp.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    failing_cp.chmod(0o755)
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir), "--force"],
            extra_env={"PATH": f"{wrapper_dir}:{os.environ['PATH']}"},
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert f"Failed to install memories to {installed_binary}" in result.stderr
    assert installed_binary.read_text(encoding="utf-8") == "old-content\n"


def test_install_script_rejects_directory_destination_even_with_force(
    tmp_path: Path,
) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    bin_dir = tmp_path / "bin"
    installed_binary = bin_dir / "memories"

    _write_release_files(tmp_path, tag=tag, platform="linux-x64")
    installed_binary.mkdir(parents=True, exist_ok=True)
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--bin-dir", str(bin_dir), "--force"],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert (
        f"Destination {installed_binary} exists but is not a regular file"
        in result.stderr
    )
    assert installed_binary.is_dir()


def test_install_script_reports_tag_lookup_transport_failure(tmp_path: Path) -> None:
    tag = f"{TAG_PREFIX}0.1.0"

    _write_release_files(tmp_path, tag=tag, platform="linux-x64")
    base_url, server, thread = _start_release_server(
        tmp_path,
        latest_tag=tag,
        tag_status_codes={tag: 500},
    )

    try:
        result = _run_installer(
            tmp_path,
            base_url=base_url,
            args=["--version", "0.1.0"],
        )
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert "Failed to verify release memories-cli-v0.1.0" in result.stderr


def test_install_script_fails_when_checksum_entry_is_missing(tmp_path: Path) -> None:
    tag = f"{TAG_PREFIX}0.1.0"
    platform = "linux-x64"
    checksum_path = (
        tmp_path / REPO_SLUG / "releases" / "download" / tag / "sha256sums.txt"
    )

    _write_release_files(tmp_path, tag=tag, platform=platform)
    checksum_path.write_text("", encoding="utf-8")
    base_url, server, thread = _start_release_server(tmp_path, latest_tag=tag)

    try:
        result = _run_installer(tmp_path, base_url=base_url)
    finally:
        server.shutdown()
        thread.join()
        server.server_close()

    assert result.returncode != 0
    assert (
        "Checksum entry for memories-v0.1.0-linux-x64.tar.gz is missing"
        in result.stderr
    )
