# Wrapped v2 upload is out of scope for this rewrite.
# All transcription commands start from an existing `asset_id`.

from __future__ import annotations

import argparse
import json
from pathlib import Path

import httpx
import pytest

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "v2"
ASSET_ID = "asset-123"


def child_help(parser: argparse.ArgumentParser, *tokens: str) -> str:
    current = parser
    for token in tokens:
        subparsers = next(
            (
                action
                for action in current._actions
                if isinstance(action, argparse._SubParsersAction)
            ),
            None,
        )
        assert subparsers is not None, f"No subparsers found for {token!r}"
        current = subparsers.choices[token]
    return current.format_help()


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize(
    "command",
    [
        "sync-audio",
        "sync-speaker",
        "async-audio",
        "async-summary",
        "async-video",
        "async-speaker",
        "async-multi-speaker",
    ],
)
def test_v2_transcribe_commands_require_asset_id(command: str) -> None:
    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(["v2", "transcribe", command])

    assert exc_info.value.code == "validation_error"
    assert "the following arguments are required: --asset-id" in exc_info.value.message


def test_v2_transcribe_help_does_not_list_status_or_wait_subcommands() -> None:
    help_text = child_help(build_parser(), "v2", "transcribe")

    assert "status" not in help_text
    assert "wait" not in help_text


@pytest.mark.parametrize(
    ("command", "path", "fixture_name", "expected_model"),
    [
        (
            "sync-audio",
            "/transcriptions/sync-generate-audio",
            "transcribe_sync_audio.json",
            "whisper-1",
        ),
        (
            "sync-speaker",
            "/transcriptions/sync-generate-speaker",
            "transcribe_sync_speaker.json",
            "speaker-diarization-v1",
        ),
    ],
)
def test_v2_sync_transcribe_commands_post_expected_routes_and_normalize_items(
    command: str,
    path: str,
    fixture_name: str,
    expected_model: str,
) -> None:
    fixture_json = load_fixture(fixture_name)
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path.removeprefix("/serve/api/v2")
        seen["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        ["v2", "transcribe", command, "--asset-id", ASSET_ID]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert seen["method"] == "POST"
    assert seen["path"] == path
    assert seen["json"] == {"asset_id": ASSET_ID}
    assert result["family"] == "v2"
    assert result["command"] == command
    assert result["request"] == {"assetId": ASSET_ID}
    assert result["result"]["model"] == expected_model
    assert result["result"]["items"] == fixture_json["data"]["items"]
    assert result["result"]["count"] == len(result["result"]["items"])
    assert result["raw"] == fixture_json


@pytest.mark.parametrize(
    ("command", "path"),
    [
        ("async-audio", "/transcriptions/async-generate-audio"),
        ("async-summary", "/transcriptions/async-summary"),
        ("async-video", "/transcriptions/async-generate-video"),
        ("async-speaker", "/transcriptions/async-generate-speaker"),
        (
            "async-multi-speaker",
            "/transcriptions/async-generate-multi-speaker",
        ),
    ],
)
def test_v2_async_transcribe_commands_post_expected_routes_and_normalize_task_id(
    command: str, path: str
) -> None:
    fixture_json = load_fixture("transcribe_async_submit.json")
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path.removeprefix("/serve/api/v2")
        seen["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        ["v2", "transcribe", command, "--asset-id", ASSET_ID]
    )

    async_result = args.handler(
        args, make_config(), transport=httpx.MockTransport(handler)
    )

    assert seen["method"] == "POST"
    assert seen["path"] == path
    assert seen["json"] == {"asset_id": ASSET_ID}
    assert async_result["family"] == "v2"
    assert async_result["command"] == command
    assert async_result["request"] == {"assetId": ASSET_ID}
    assert async_result["result"]["taskId"] == "task-1"
    assert async_result["raw"] == fixture_json
