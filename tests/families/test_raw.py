from __future__ import annotations

import json

import httpx

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig
from memories_cli.families.raw import run_raw_request


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def test_run_raw_request_reports_target_family_and_command() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"videoId": "vid-123"})

    result = run_raw_request(
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_transcription",
        config=make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert result["ok"] is True
    assert result["family"] == "v1"
    assert result["command"] == "raw-request"
    assert result["request"] == {
        "method": "GET",
        "path": "/serve/api/v1/get_video_transcription",
    }
    assert result["raw"] == {"videoId": "vid-123"}


def test_run_raw_request_uses_v2_base_url_for_relative_paths() -> None:
    seen_url: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_url["value"] = str(request.url)
        return httpx.Response(200, json={"ok": True})

    run_raw_request(
        family="v2",
        method="GET",
        path="/youtube/video/metadata",
        config=make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert (
        seen_url["value"]
        == "https://mavi-backend.memories.ai/serve/api/v2/youtube/video/metadata"
    )


def test_run_raw_request_treats_empty_body_success_as_non_binary() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(204)

    result = run_raw_request(
        family="v1",
        method="DELETE",
        path="/serve/api/v1/delete_videos",
        config=make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert result["ok"] is True
    assert result["result"]["status"] == 204
    assert result["result"]["body"] is None
    assert result["raw"] is None


def test_raw_parser_preserves_repeated_query_pairs_and_loads_json_body(
    tmp_path,
) -> None:
    payload_path = tmp_path / "payload.json"
    payload_path.write_text(json.dumps({"videoId": "vid-123"}), encoding="utf-8")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = list(request.url.params.multi_items())
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"ok": True})

    args = build_parser().parse_args(
        [
            "raw",
            "request",
            "--family",
            "v1",
            "--method",
            "POST",
            "--path",
            "/serve/api/v1/get_video_transcription",
            "--query",
            "video_id=vid-123",
            "--query",
            "tag=one",
            "--query",
            "tag=two",
            "--json-file",
            str(payload_path),
        ]
    )

    result = args.handler(
        args,
        make_config(),
        transport=httpx.MockTransport(handler),
    )

    assert captured["query"] == [
        ("video_id", "vid-123"),
        ("tag", "one"),
        ("tag", "two"),
    ]
    assert captured["json"] == {"videoId": "vid-123"}
    assert result["request"] == {
        "method": "POST",
        "path": "/serve/api/v1/get_video_transcription",
    }
