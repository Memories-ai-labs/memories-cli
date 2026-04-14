from __future__ import annotations

import json
from pathlib import Path

import httpx

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "v1"
TASK_ID = "31b0fccb-d6f9-4135-922d-1e8828499812"


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def load_fixture(name: str) -> dict[str, object]:
    return json.loads((FIXTURE_DIR / name).read_text(encoding="utf-8"))


def test_v1_upload_platform_url_posts_scraper_url_and_normalizes_task_id() -> None:
    fixture_json = {
        "message": "Success",
        "data": {"taskId": TASK_ID},
        "requestId": "req-platform-123",
    }
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v1",
            "upload-platform-url",
            "--url",
            "https://www.tiktok.com/@openai/video/624126275711397888",
            "--callback",
            "https://example.com/callback",
            "--unique-id",
            "platform-123",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/scraper_url"
    assert captured["json"] == {
        "url": "https://www.tiktok.com/@openai/video/624126275711397888",
        "callback": "https://example.com/callback",
        "unique_id": "platform-123",
    }
    assert result["family"] == "v1"
    assert result["command"] == "upload-platform-url"
    assert result["result"]["taskId"] == TASK_ID
    assert result["raw"] == fixture_json


def test_v1_upload_creator_posts_scraper_and_normalizes_task_id() -> None:
    fixture_json = {
        "message": "Success",
        "data": {"taskId": TASK_ID},
        "requestId": "req-creator-123",
    }
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v1",
            "upload-creator",
            "--platform",
            "youtube",
            "--creator",
            "openai",
            "--callback",
            "https://example.com/callback",
            "--unique-id",
            "creator-123",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/scraper"
    assert captured["json"] == {
        "platform": "youtube",
        "creator": "openai",
        "callback": "https://example.com/callback",
        "unique_id": "creator-123",
    }
    assert result["family"] == "v1"
    assert result["command"] == "upload-creator"
    assert result["result"]["taskId"] == TASK_ID
    assert result["raw"] == fixture_json


def test_v1_upload_hashtag_posts_scraper_tag_and_normalizes_task_id() -> None:
    fixture_json = {
        "message": "Success",
        "data": {"taskId": TASK_ID},
        "requestId": "req-hashtag-123",
    }
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v1",
            "upload-hashtag",
            "--platform",
            "tiktok",
            "--hashtag",
            "openai",
            "--callback",
            "https://example.com/callback",
            "--unique-id",
            "hashtag-123",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/scraper_tag"
    assert captured["json"] == {
        "platform": "tiktok",
        "hashtag": "openai",
        "callback": "https://example.com/callback",
        "unique_id": "hashtag-123",
    }
    assert result["family"] == "v1"
    assert result["command"] == "upload-hashtag"
    assert result["result"]["taskId"] == TASK_ID
    assert result["raw"] == fixture_json


def test_v1_videos_by_task_id_uses_query_params_and_normalizes_video_ids() -> None:
    fixture_json = load_fixture("videos_by_task_id.json")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        [
            "v1",
            "videos-by-task-id",
            "--task-id",
            TASK_ID,
            "--unique-id",
            "rewind-123",
        ]
    )

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "GET"
    assert captured["path"] == "/serve/api/v1/get_video_ids_by_task_id"
    assert captured["query"] == {"task_id": TASK_ID, "unique_id": "rewind-123"}
    assert result["family"] == "v1"
    assert result["command"] == "videos-by-task-id"
    assert result["result"]["videoNos"] == [
        "VI624126275711397888",
        "VI624126275900141568",
    ]
    assert result["result"]["items"][1]["video_status"] == "MYSTERY"
    assert result["raw"] == fixture_json


def test_v1_list_videos_posts_explicit_default_pagination_and_normalizes_result() -> (
    None
):
    fixture_json = load_fixture("list_videos.json")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(["v1", "list-videos"])

    result = args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["method"] == "POST"
    assert captured["path"] == "/serve/api/v1/list_videos"
    assert captured["json"] == {"page_no": 1, "page_size": 20}
    assert result["family"] == "v1"
    assert result["command"] == "list-videos"
    assert result["result"]["items"][1]["video_status"] == "MYSTERY"
    assert result["result"]["page"]["current"] == 1
    assert result["result"]["page"]["size"] == 20
    assert result["result"]["page"]["total"] == 2
    assert result["raw"] == fixture_json


def test_v1_list_videos_sends_requested_page_arguments() -> None:
    fixture_json = load_fixture("list_videos.json")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json=fixture_json)

    args = build_parser().parse_args(
        ["v1", "list-videos", "--page-no", "3", "--page-size", "50"]
    )

    args.handler(args, make_config(), transport=httpx.MockTransport(handler))

    assert captured["json"] == {"page_no": 3, "page_size": 50}
