from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "social"
VIDEO_URL = "https://youtube.com/watch?v=1"
CHANNEL = "memories.ai"


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def test_v2_social_metadata_posts_expected_route_and_normalizes_collection_result() -> (
    None
):
    fixture_json = load_fixture("metadata.json")
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path.removeprefix("/serve/api/v2")
        seen["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "metadata",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
            "--channel",
            CHANNEL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert seen["method"] == "POST"
    assert seen["path"] == "/youtube/video/metadata"
    assert seen["json"] == {"video_url": VIDEO_URL, "channel": CHANNEL}
    assert result["family"] == "v2"
    assert result["command"] == "metadata"
    assert result["result"]["platform"] == "youtube"
    assert result["result"]["kind"] == "metadata"
    assert result["result"]["items"] == [fixture_json["data"]]
    assert result["raw"] == fixture_json


def test_v2_social_metadata_accepts_code_200_and_flattens_nested_items() -> None:
    fixture_json = {
        "code": 200,
        "msg": "success",
        "data": {
            "items": [
                {
                    "snippet": {"title": "Demo"},
                    "contentDetails": {"duration": "PT1M33S"},
                }
            ]
        },
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "metadata",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
            "--channel",
            CHANNEL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert result["result"] == {
        "platform": "youtube",
        "kind": "metadata",
        "items": fixture_json["data"]["items"],
        "count": 1,
    }
    assert result["raw"] == fixture_json


def test_v2_social_transcript_posts_expected_route_and_normalizes_collection_result() -> (
    None
):
    fixture_json = load_fixture("transcript.json")
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path.removeprefix("/serve/api/v2")
        seen["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "transcript",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
            "--channel",
            CHANNEL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert seen["method"] == "POST"
    assert seen["path"] == "/youtube/video/transcript"
    assert seen["json"] == {"video_url": VIDEO_URL, "channel": CHANNEL}
    assert result["family"] == "v2"
    assert result["command"] == "transcript"
    assert result["result"]["platform"] == "youtube"
    assert result["result"]["kind"] == "transcript"
    assert result["result"]["items"] == fixture_json["data"]
    assert result["raw"] == fixture_json


def test_v2_social_transcript_accepts_code_200_and_flattens_nested_content() -> None:
    fixture_json = {
        "code": 200,
        "msg": "success",
        "data": {
            "lang": "en",
            "availableLangs": ["en"],
            "content": [
                {"lang": "en", "text": "hello", "offset": 0, "duration": 1200},
                {"lang": "en", "text": "world", "offset": 1200, "duration": 1000},
            ],
        },
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "transcript",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
            "--channel",
            CHANNEL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert result["result"] == {
        "platform": "youtube",
        "kind": "transcript",
        "lang": "en",
        "availableLangs": ["en"],
        "items": fixture_json["data"]["content"],
        "count": 2,
    }
    assert result["raw"] == fixture_json


@pytest.mark.parametrize("command", ["metadata", "transcript"])
def test_v2_social_collection_normalization_skips_non_collection_payloads(
    command: str,
) -> None:
    fixture_json = {"platform": "youtube", "data": "processing"}

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            command,
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
            "--channel",
            CHANNEL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert result["result"] == {}
    assert result["raw"] == fixture_json


def test_v2_social_mai_transcript_posts_expected_route_and_normalizes_task_id() -> None:
    fixture_json = {"message": "Success", "data": {"taskId": "task-1"}}
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["method"] = request.method
        seen["path"] = request.url.path.removeprefix("/serve/api/v2")
        seen["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "mai-transcript",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert seen["method"] == "POST"
    assert seen["path"] == "/youtube/video/mai/transcript"
    assert seen["json"] == {"video_url": VIDEO_URL}
    assert result["family"] == "v2"
    assert result["command"] == "mai-transcript"
    assert result["result"]["taskId"] == "task-1"
    assert result["raw"] == fixture_json


def test_v2_social_mai_transcript_accepts_code_200_success_payload() -> None:
    fixture_json = {"code": 200, "msg": "success", "data": {"task_id": "task-1"}}

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "mai-transcript",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert result["result"] == {"taskId": "task-1"}
    assert result["raw"] == fixture_json


@pytest.mark.parametrize("command", ["metadata", "transcript", "mai-transcript"])
def test_v2_social_rejects_invalid_platform_values(command: str) -> None:
    argv = [
        "v2",
        "social",
        command,
        "--platform",
        "vimeo",
        "--video-url",
        VIDEO_URL,
    ]
    if command != "mai-transcript":
        argv.extend(["--channel", CHANNEL])

    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(argv)

    assert exc_info.value.code == "validation_error"
    assert "unsupported platform" in exc_info.value.message
    assert "vimeo" in exc_info.value.message


def test_v2_social_mai_transcript_requires_video_url_but_not_channel() -> None:
    args = build_parser().parse_args(
        [
            "v2",
            "social",
            "mai-transcript",
            "--platform",
            "youtube",
            "--video-url",
            VIDEO_URL,
        ]
    )

    assert args.video_url == VIDEO_URL
    assert getattr(args, "channel", None) is None

    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(
            ["v2", "social", "mai-transcript", "--platform", "youtube"]
        )

    assert exc_info.value.code == "validation_error"
    assert "the following arguments are required: --video-url" in exc_info.value.message
