from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.families.v1 import run_v1_upload_file, run_v1_upload_url

FIXTURE_PATH = (
    Path(__file__).resolve().parents[1] / "fixtures" / "v1" / "upload_url_success.json"
)


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def load_fixture() -> dict[str, object]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_v1_upload_file_builds_multipart_request_and_preserves_raw_payload(
    tmp_path: Path,
) -> None:
    fixture_json = load_fixture()
    video_path = tmp_path / "demo.mp4"
    video_path.write_bytes(b"demo-video")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["content_type"] = request.headers["content-type"]
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(200, json=fixture_json)

    result = run_v1_upload_file(
        file_path=str(video_path),
        callback="https://example.com/callback",
        unique_id="upload-123",
        config=make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/upload"
    assert str(captured["content_type"]).startswith("multipart/form-data; boundary=")
    assert 'name="file"; filename="demo.mp4"' in str(captured["body"])
    assert 'name="callback"' in str(captured["body"])
    assert "https://example.com/callback" in str(captured["body"])
    assert 'name="unique_id"' in str(captured["body"])
    assert "upload-123" in str(captured["body"])
    assert result["family"] == "v1"
    assert result["command"] == "upload-file"
    assert result["request"] == {
        "filePath": str(video_path),
        "callback": "https://example.com/callback",
        "uniqueId": "upload-123",
    }
    assert result["result"]["videoNo"] == "VI568102998803353600"
    assert result["result"]["videoName"] == "demo.mp4"
    assert result["result"]["videoStatus"] == "UNPARSE"
    assert result["result"]["uploadTime"] == "2026-04-10 12:34:56"
    assert result["raw"] == fixture_json


def test_v1_upload_url_returns_normalized_upload_fields() -> None:
    fixture_json = load_fixture()
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    result = run_v1_upload_url(
        url="https://example.com/demo.mp4",
        callback="https://example.com/callback",
        unique_id="upload-123",
        datetime_taken="2026-04-10T12:34:56Z",
        camera_model="Sony A7",
        latitude=37.7749,
        longitude=-122.4194,
        tags=["launch", "demo"],
        retain_original_video=True,
        video_transcription_prompt="Summarize the highlights",
        config=make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/upload_url"
    assert captured["json"] == {
        "url": "https://example.com/demo.mp4",
        "callback": "https://example.com/callback",
        "unique_id": "upload-123",
        "datetime_taken": "2026-04-10T12:34:56Z",
        "camera_model": "Sony A7",
        "latitude": 37.7749,
        "longitude": -122.4194,
        "tags": ["launch", "demo"],
        "retain_original_video": True,
        "video_transcription_prompt": "Summarize the highlights",
    }
    assert result["family"] == "v1"
    assert result["command"] == "upload-url"
    assert result["request"] == {
        "url": "https://example.com/demo.mp4",
        "callback": "https://example.com/callback",
        "uniqueId": "upload-123",
    }
    assert result["result"]["videoNo"] == "VI568102998803353600"
    assert result["result"]["videoName"] == "demo.mp4"
    assert result["result"]["videoStatus"] == "UNPARSE"
    assert result["result"]["uploadTime"] == "2026-04-10 12:34:56"
    assert result["raw"] == fixture_json


def test_v1_upload_file_requires_file_flag() -> None:
    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(["v1", "upload-file"])

    assert exc_info.value.code == "validation_error"
    assert "the following arguments are required: --file" in exc_info.value.message


def test_v1_upload_url_requires_url_flag() -> None:
    with pytest.raises(CliError) as exc_info:
        build_parser().parse_args(["v1", "upload-url"])

    assert exc_info.value.code == "validation_error"
    assert "the following arguments are required: --url" in exc_info.value.message
