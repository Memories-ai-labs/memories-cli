from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def run(argv: list[str], handler: httpx.MockTransport) -> dict:
    args = build_parser().parse_args(argv)
    return args.handler(args, make_config(), transport=handler)


@pytest.mark.parametrize("platform", ["tiktok", "instagram", "twitter"])
def test_v2_social_metadata_accepts_non_youtube_platforms(platform: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path.removeprefix("/serve/api/v2")
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {"items": [{"id": 1}]}})

    result = run(
        [
            "v2",
            "social",
            "metadata",
            "--platform",
            platform,
            "--video-url",
            "https://example.com/v",
            "--channel",
            "apify",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == f"/{platform}/video/metadata"
    assert captured["json"] == {
        "video_url": "https://example.com/v",
        "channel": "apify",
    }
    assert result["result"]["platform"] == platform


def test_v2_social_rejects_invalid_channel() -> None:
    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(
            [
                "v2",
                "social",
                "metadata",
                "--platform",
                "youtube",
                "--video-url",
                "https://example.com/v",
                "--channel",
                "invalid",
            ]
        )

    assert exc_info.value.code == "validation_error"
    assert "unsupported channel" in exc_info.value.message


def test_v2_asset_upload_posts_multipart(tmp_path: Path) -> None:
    file_path = tmp_path / "clip.mp4"
    file_path.write_bytes(b"\x00\x01")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["content_type"] = request.headers["content-type"]
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(
            200, json={"code": 200, "data": {"asset_id": "A1"}}
        )

    result = run(
        ["v2", "asset", "upload", "--file", str(file_path)],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v2/upload"
    assert str(captured["content_type"]).startswith("multipart/form-data")
    assert 'name="file"; filename="clip.mp4"' in str(captured["body"])
    assert result["result"] == {"asset_id": "A1"}


def test_v2_asset_metadata_uses_path_param() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        return httpx.Response(
            200, json={"code": 200, "data": {"duration": 60}}
        )

    result = run(
        ["v2", "asset", "metadata", "--asset-id", "A1"],
        httpx.MockTransport(handler),
    )

    assert captured["method"] == "GET"
    assert captured["path"] == "/serve/api/v2/metadata/A1"
    assert result["result"] == {"duration": 60}


def test_v2_asset_delete_requires_yes_and_uses_delete_method() -> None:
    called = False

    def handler(_: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"code": 200})

    args = build_parser().parse_args(["v2", "asset", "delete", "--asset-id", "A1"])
    with pytest.raises(CliError) as exc_info:
        args.handler(args, make_config(), transport=httpx.MockTransport(handler))
    assert exc_info.value.code == "validation_error"
    assert called is False

    captured: dict[str, object] = {}

    def confirm_handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        return httpx.Response(200, json={"code": 200, "data": {}})

    result = run(
        ["v2", "asset", "delete", "--asset-id", "A1", "--yes"],
        httpx.MockTransport(confirm_handler),
    )
    assert captured["method"] == "DELETE"
    assert captured["path"] == "/serve/api/v2/A1"
    assert result["command"] == "delete-asset"


def test_v2_asset_download_streams_binary(tmp_path: Path) -> None:
    output = tmp_path / "video.mp4"

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/serve/api/v2/download/A1"
        return httpx.Response(
            200, content=b"bytes", headers={"content-type": "video/mp4"}
        )

    result = run(
        ["v2", "asset", "download", "--asset-id", "A1", "--output", str(output)],
        httpx.MockTransport(handler),
    )

    assert output.read_bytes() == b"bytes"
    assert result["result"]["contentType"] == "video/mp4"


def test_v2_caption_image_posts_asset_id_and_prompt() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {"caption": "ok"}})

    result = run(
        [
            "v2",
            "caption",
            "image",
            "--asset-id",
            "A1",
            "--prompt",
            "describe",
            "--model",
            "gemini-2.5",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v2/caption/image"
    assert captured["json"] == {
        "asset_id": "A1",
        "prompt": "describe",
        "model": "gemini-2.5",
    }
    assert result["result"] == {"caption": "ok"}


def test_v2_caption_video_includes_persons() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {}})

    run(
        [
            "v2",
            "caption",
            "video",
            "--asset-id",
            "A1",
            "--person",
            "alice",
            "--person",
            "bob",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["json"] == {
        "asset_id": "A1",
        "persons": ["alice", "bob"],
    }


def test_v2_caption_video_frame_description_routes_correctly() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {}})

    run(
        [
            "v2",
            "caption",
            "video-frame-description",
            "--asset-id",
            "A1",
            "--model",
            "gemini-2.5-flash-lite",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v2/caption/video-frame-description"
    assert captured["json"] == {
        "asset_id": "A1",
        "model": "gemini-2.5-flash-lite",
    }


def test_v2_summary_video_returns_task_id() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        return httpx.Response(
            200, json={"code": 200, "data": {"task_id": "T1"}}
        )

    result = run(
        ["v2", "summary", "video", "--asset-id", "A1"],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v2/summary/video"
    assert result["result"] == {"taskId": "T1"}


@pytest.mark.parametrize("kind", ["image", "text", "video"])
def test_v2_embeddings_routes(kind: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        return httpx.Response(200, json={"code": 200, "data": {"vector": [0.1]}})

    argv = ["v2", "embeddings", kind]
    if kind == "text":
        argv += ["--text", "hello"]
    else:
        argv += ["--asset-id", "A1"]

    result = run(argv, httpx.MockTransport(handler))

    assert captured["path"] == f"/serve/api/v2/embeddings/{kind}"
    assert result["command"] == f"embeddings-{kind}"


def test_v2_speech_to_text_passes_provider_and_flags() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {"text": "hi"}})

    run(
        [
            "v2",
            "speech-to-text",
            "--provider",
            "elevenlabs",
            "--asset-id",
            "A1",
            "--diarize",
            "--num-speakers",
            "2",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v2/transcriptions/speech-to-text"
    assert captured["json"] == {
        "provider": "elevenlabs",
        "asset_id": "A1",
        "diarize": True,
        "num_speakers": 2,
    }


@pytest.mark.parametrize(
    "platform,kind",
    [
        ("tiktok", "video-detail"),
        ("tiktok", "comments"),
        ("tiktok", "comment-replies"),
        ("youtube", "video-detail"),
        ("youtube", "comments"),
        ("youtube", "comment-replies"),
    ],
)
def test_v2_scraper_routes(platform: str, kind: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        return httpx.Response(200, json={"code": 200, "data": []})

    run(
        [
            "v2",
            "scraper",
            platform,
            kind,
            "--video-url",
            "https://example.com/v",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["method"] == "GET"
    assert captured["path"] == f"/serve/api/v2/scraper/{platform}/{kind}"


@pytest.mark.parametrize(
    "family,kind",
    [
        ("gemini", "image"),
        ("gemini", "video"),
        ("gpt", "image"),
        ("nova", "image"),
        ("nova", "video"),
        ("qwen", "image"),
        ("qwen", "video"),
    ],
)
def test_v2_model_chat_routes(family: str, kind: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {"text": "hi"}})

    result = run(
        [
            "v2",
            "model",
            family,
            kind,
            "--prompt",
            "what is in this?",
            "--asset-id",
            "A1",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == f"/serve/api/v2/{family}/{kind}"
    assert captured["json"] == {"asset_id": "A1", "prompt": "what is in this?"}
    assert result["command"] == f"{family}-{kind}"


def test_v2_model_chat_accepts_messages_file(tmp_path: Path) -> None:
    messages_file = tmp_path / "msgs.json"
    messages_file.write_text(
        json.dumps([{"role": "user", "content": "hi"}]), encoding="utf-8"
    )
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {}})

    run(
        [
            "v2",
            "model",
            "gemini",
            "image",
            "--messages-file",
            str(messages_file),
        ],
        httpx.MockTransport(handler),
    )

    assert captured["json"] == {"messages": [{"role": "user", "content": "hi"}]}


@pytest.mark.parametrize(
    "kind", ["audio", "video-moderation", "video-understanding"]
)
def test_v2_stream_start_routes(kind: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {"task_id": "T1"}})

    result = run(
        [
            "v2",
            "stream",
            kind,
            "start",
            "--stream-url",
            "rtmp://example/x",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == f"/serve/api/v2/stream/{kind}-start"
    assert captured["json"] == {"stream_url": "rtmp://example/x"}
    assert result["result"] == {"taskId": "T1"}


@pytest.mark.parametrize(
    "kind", ["audio", "video-moderation", "video-understanding"]
)
def test_v2_stream_stop_routes(kind: str) -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": 200, "data": {}})

    result = run(
        ["v2", "stream", kind, "stop", "--task-id", "T1"],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == f"/serve/api/v2/stream/{kind}-stop"
    assert captured["json"] == {"task_id": "T1"}
    assert result["command"] == f"stream-{kind}-stop"
