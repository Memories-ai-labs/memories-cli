from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

import memories_cli.families.v1 as v1_module
from memories_cli.cli import build_parser, main
from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "v1"
VIDEO_NO = "VI568102998803353600"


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
    ("argv", "expected_message"),
    [
        (["v1", "download", "--output", "demo.mp4"], "--video-no"),
        (["v1", "download", "--video-no", VIDEO_NO], "--output"),
    ],
)
def test_v1_download_requires_video_no_and_output(
    argv: list[str], expected_message: str
) -> None:
    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(argv)

    assert exc_info.value.code == "validation_error"
    assert expected_message in exc_info.value.message


def test_v1_download_writes_binary_output_and_prints_metadata(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output_path = tmp_path / "demo.mp4"

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/serve/api/v1/download"
        assert json.loads(request.content.decode("utf-8")) == {"video_no": VIDEO_NO}
        return httpx.Response(
            200,
            content=b"demo-video",
            headers={"content-type": "video/mp4"},
        )

    exit_code = main(
        [
            "v1",
            "download",
            "--video-no",
            VIDEO_NO,
            "--output",
            str(output_path),
        ],
        config_override=make_config(),
        transport=httpx.MockTransport(handler),
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert captured.err == ""
    assert output_path.read_bytes() == b"demo-video"
    assert payload["family"] == "v1"
    assert payload["command"] == "download"
    assert payload["request"] == {"videoNo": VIDEO_NO, "outputPath": str(output_path)}
    assert payload["result"] == {
        "outputPath": str(output_path),
        "contentType": "video/mp4",
    }
    assert payload["raw"] is None


def test_v1_download_sends_unique_id_in_request_body(tmp_path: Path) -> None:
    output_path = tmp_path / "demo.mp4"
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = dict(request.url.params)
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            content=b"demo-video",
            headers={"content-type": "video/mp4"},
        )

    args = build_parser().parse_args(
        [
            "v1",
            "download",
            "--video-no",
            VIDEO_NO,
            "--output",
            str(output_path),
            "--unique-id",
            "rewind-123",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["query"] == {}
    assert captured["json"] == {
        "video_no": VIDEO_NO,
        "unique_id": "rewind-123",
    }
    assert result["request"] == {
        "videoNo": VIDEO_NO,
        "outputPath": str(output_path),
        "uniqueId": "rewind-123",
    }


def test_v1_download_treats_json_bodies_as_api_failures(tmp_path: Path) -> None:
    output_path = tmp_path / "download.mp4"

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"message": "Video is still processing"},
            headers={"content-type": "application/json"},
        )

    with pytest.raises(CliError) as exc_info:
        v1_module.run_v1_download(
            video_no=VIDEO_NO,
            output_path=str(output_path),
            config=make_config(),
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "api_error"
    assert exc_info.value.message == "Video is still processing"
    assert not output_path.exists()


@pytest.mark.parametrize(
    ("command", "path", "fixture_name"),
    [
        (
            "video-transcription",
            "/serve/api/v1/get_video_transcription",
            "video_transcription.json",
        ),
        (
            "audio-transcription",
            "/serve/api/v1/get_audio_transcription",
            "audio_transcription.json",
        ),
    ],
)
def test_v1_transcription_commands_forward_unique_id_query_param(
    command: str, path: str, fixture_name: str
) -> None:
    fixture_json = load_fixture(fixture_name)
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        ["v1", command, "--video-no", VIDEO_NO, "--unique-id", "rewind-123"]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["path"] == path
    assert captured["query"] == {"video_no": VIDEO_NO, "unique_id": "rewind-123"}
    assert result["request"] == {"videoNo": VIDEO_NO, "uniqueId": "rewind-123"}


@pytest.mark.parametrize(
    ("command", "path", "fixture_name"),
    [
        (
            "video-transcription",
            "/serve/api/v1/get_video_transcription",
            "video_transcription.json",
        ),
        (
            "audio-transcription",
            "/serve/api/v1/get_audio_transcription",
            "audio_transcription.json",
        ),
    ],
)
def test_v1_transcription_commands_normalize_segments(
    command: str, path: str, fixture_name: str
) -> None:
    fixture_json = load_fixture(fixture_name)
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(["v1", command, "--video-no", VIDEO_NO])

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "GET"
    assert captured["path"] == path
    assert captured["query"] == {"video_no": VIDEO_NO}
    assert result["family"] == "v1"
    assert result["command"] == command
    assert result["result"] == {
        "videoNo": fixture_json["data"]["videoNo"],
        "segments": fixture_json["data"]["transcriptions"],
        "count": len(fixture_json["data"]["transcriptions"]),
    }
    assert result["raw"] == fixture_json


def test_v1_video_transcription_normalizes_live_content_field_to_text() -> None:
    fixture_json = {
        "message": "Success",
        "data": {
            "videoNo": VIDEO_NO,
            "transcriptions": [
                {
                    "index": 0,
                    "content": "A narrator describes the clip.",
                    "startTime": "0",
                    "endTime": "6",
                }
            ],
        },
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        ["v1", "video-transcription", "--video-no", VIDEO_NO]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert result["result"] == {
        "videoNo": VIDEO_NO,
        "segments": [
            {
                "index": 0,
                "content": "A narrator describes the clip.",
                "text": "A narrator describes the clip.",
                "startTime": "0",
                "endTime": "6",
            }
        ],
        "count": 1,
    }


def test_v1_delete_videos_requires_explicit_yes_confirmation() -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"message": "unexpected"})

    with pytest.raises(CliError) as error:
        v1_module.run_v1_delete_videos(
            video_nos=["VI1"],
            yes=False,
            config=make_config(),
            transport=httpx.MockTransport(handler),
        )

    assert error.value.code == "validation_error"
    assert called is False


def test_v1_delete_videos_posts_ids_and_normalizes_response() -> None:
    fixture_json = load_fixture("delete_videos.json")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v1",
            "delete-videos",
            "--video-no",
            "VI1",
            "--video-no",
            "VI2",
            "--unique-id",
            "rewind-123",
            "--yes",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/delete_videos"
    assert captured["query"] == {"unique_id": "rewind-123"}
    assert captured["json"] == ["VI1", "VI2"]
    assert result["family"] == "v1"
    assert result["command"] == "delete-videos"
    assert result["result"] == {
        "deletedVideoNos": ["VI1", "VI2"],
        "uniqueId": "rewind-123",
    }
    assert result["raw"] == fixture_json
