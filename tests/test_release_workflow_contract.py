from __future__ import annotations

from pathlib import Path


def test_memories_cli_release_workflow_contains_distribution_contract() -> None:
    workflow_path = (
        Path(__file__).resolve().parents[3]
        / ".github"
        / "workflows"
        / "memories-cli-release.yml"
    )
    workflow_text = workflow_path.read_text(encoding="utf-8")

    required_fragments = [
        "workflow_dispatch",
        "memories-cli-v*",
        "macos-14",
        "ubuntu-22.04",
        'MACOSX_DEPLOYMENT_TARGET: "13.0"',
        "python -m pytest tools/memories-cli/tests -q",
        "tools/memories-cli/scripts/build_binary.py",
        "tools/memories-cli/scripts/smoke_test_binary.py",
        "tools/memories-cli/scripts/package_release.py",
        "Intel macOS archive is not attached on standard public tags.",
        "publishing unsigned macOS binary",
        "xcrun notarytool submit",
        "sha256sums.txt",
        "gh release create",
    ]

    for fragment in required_fragments:
        assert fragment in workflow_text

    assert "xcrun stapler staple" not in workflow_text
    assert "macos-13" not in workflow_text
    assert "Missing required secret:" not in workflow_text
    assert workflow_text.count("uses: actions/checkout@v4") >= 2
    assert "spctl --assess --type execute" in workflow_text
    assert (
        'gh release upload "${GITHUB_REF_NAME}" publish/*.tar.gz publish/sha256sums.txt --clobber'
        in workflow_text
    )
    assert (
        'gh release create "${GITHUB_REF_NAME}" publish/*.tar.gz publish/sha256sums.txt --notes-file publish/release-notes.md --title "${GITHUB_REF_NAME}"'
        in workflow_text
    )
