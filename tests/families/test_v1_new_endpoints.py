from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from memories_cli.cli import build_parser
from memories_cli.config import ResolvedConfig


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


def test_v1_get_metadata_uses_query_params() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(
            200,
            json={"code": "0000", "data": {"videoNo": "VI1", "duration": 30}},
        )

    result = run(
        ["v1", "get-metadata", "--video-no", "VI1", "--unique-id", "ns"],
        httpx.MockTransport(handler),
    )

    assert captured["method"] == "GET"
    assert captured["path"] == "/serve/api/v1/get_metadata"
    assert captured["query"] == {"video_no": "VI1", "unique_id": "ns"}
    assert result["result"] == {"videoNo": "VI1", "duration": 30}
    assert result["command"] == "get-metadata"


def test_v1_video_caption_normalizes_segments() -> None:
    fixture = {
        "code": "0000",
        "data": {
            "videoNo": "VI1",
            "transcriptions": [
                {"index": 0, "content": "scene", "startTime": "0", "endTime": "5"}
            ],
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/serve/api/v1/get_video_caption"
        return httpx.Response(200, json=fixture)

    result = run(
        ["v1", "video-caption", "--video-no", "VI1"], httpx.MockTransport(handler)
    )

    assert result["result"]["count"] == 1
    assert result["result"]["segments"][0]["text"] == "scene"


def test_v1_list_unique_ids_returns_passthrough_data() -> None:
    fixture = {"code": "0000", "data": {"unique_ids": ["default", "ns"]}}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.path == "/serve/api/v1/list_unique_ids"
        return httpx.Response(200, json=fixture)

    result = run(["v1", "list-unique-ids"], httpx.MockTransport(handler))

    assert result["result"] == {"unique_ids": ["default", "ns"]}


def test_v1_download_by_bucket_blob_writes_binary(tmp_path: Path) -> None:
    output_path = tmp_path / "clip.mp4"
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["query"] = dict(request.url.params)
        return httpx.Response(
            200,
            content=b"bytes",
            headers={"content-type": "video/mp4"},
        )

    result = run(
        [
            "v1",
            "download-by-bucket-blob",
            "--bucket",
            "mavi",
            "--blob",
            "x.mp4",
            "--output",
            str(output_path),
        ],
        httpx.MockTransport(handler),
    )

    assert captured["query"] == {"bucket": "mavi", "blob": "x.mp4"}
    assert output_path.read_bytes() == b"bytes"
    assert result["result"]["contentType"] == "video/mp4"


def test_v1_upload_image_posts_multipart(tmp_path: Path) -> None:
    img_path = tmp_path / "a.png"
    img_path.write_bytes(b"\x89PNG")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["content_type"] = request.headers["content-type"]
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(200, json={"code": "0000", "data": {"ids": ["IMG1"]}})

    result = run(
        [
            "v1",
            "upload-image",
            "--file",
            str(img_path),
            "--unique-id",
            "ns",
            "--tag",
            "demo",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/upload_img"
    assert str(captured["content_type"]).startswith("multipart/form-data")
    body = str(captured["body"])
    assert 'name="files"; filename="a.png"' in body
    assert 'name="unique_id"' in body
    assert "ns" in body
    assert 'name="tags"' in body
    assert "demo" in body
    assert result["result"] == {"ids": ["IMG1"]}


def test_v1_search_posts_json_body() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": "0000", "data": {"results": []}})

    result = run(
        [
            "v1",
            "search",
            "--search-param",
            "red car",
            "--search-type",
            "BY_CLIP",
            "--top-k",
            "10",
            "--video-no",
            "VI1",
            "--video-no",
            "VI2",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search"
    assert captured["json"] == {
        "search_param": "red car",
        "search_type": "BY_CLIP",
        "top_k": 10,
        "video_nos": ["VI1", "VI2"],
    }
    assert result["command"] == "search"


def test_v1_search_similar_images_posts_multipart(tmp_path: Path) -> None:
    img_path = tmp_path / "q.png"
    img_path.write_bytes(b"\x89PNG")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(200, json={"code": "0000", "data": {"matches": []}})

    result = run(
        [
            "v1",
            "search-similar-images",
            "--file",
            str(img_path),
            "--similarity",
            "0.9",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_similar_images"
    body = str(captured["body"])
    assert 'name="file"; filename="q.png"' in body
    assert 'name="similarity"' in body
    assert "0.9" in body
    assert result["command"] == "search-similar-images"


def test_v1_search_clips_by_image_requires_video_no_prompt(tmp_path: Path) -> None:
    img_path = tmp_path / "q.png"
    img_path.write_bytes(b"x")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(200, json={"code": "0000", "data": {"clips": []}})

    result = run(
        [
            "v1",
            "search-clips-by-image",
            "--file",
            str(img_path),
            "--video-no",
            "VI1",
            "--prompt",
            "red shirt",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_clips_by_image"
    body = str(captured["body"])
    assert "VI1" in body
    assert "red shirt" in body
    assert result["command"] == "search-clips-by-image"


def test_v1_search_audio_transcripts_uses_query_params() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json={"code": "0000", "data": {"hits": []}})

    result = run(
        [
            "v1",
            "search-audio-transcripts",
            "--query",
            "hello world",
            "--page",
            "2",
            "--page-size",
            "50",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_audio_transcripts"
    assert captured["query"] == {
        "query": "hello world",
        "page": "2",
        "page_size": "50",
    }
    assert result["command"] == "search-audio-transcripts"


def test_v1_upload_platform_url_public_posts_video_urls_array() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": "0000", "data": {"taskId": "T1"}})

    result = run(
        [
            "v1",
            "upload-platform-url-public",
            "--video-url",
            "https://a/x",
            "--video-url",
            "https://b/y",
            "--quality",
            "1080",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/scraper_url_public"
    assert captured["json"] == {
        "video_urls": ["https://a/x", "https://b/y"],
        "quality": "1080",
    }
    assert result["result"] == {"taskId": "T1"}


def test_v1_upload_creator_public_uses_username_field() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": "0000", "data": {"taskId": "T1"}})

    result = run(
        [
            "v1",
            "upload-creator-public",
            "--username",
            "https://www.tiktok.com/@x",
            "--scraper-cnt",
            "5",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/scraper_public"
    assert captured["json"] == {
        "username": "https://www.tiktok.com/@x",
        "scraper_cnt": 5,
    }
    assert result["result"] == {"taskId": "T1"}


def test_v1_upload_hashtag_public_uses_hash_tags_array() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": "0000", "data": {"taskId": "T1"}})

    result = run(
        [
            "v1",
            "upload-hashtag-public",
            "--hashtag",
            "cats",
            "--hashtag",
            "dogs",
            "--scraper-cnt",
            "10",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/scraper_tag_public"
    assert captured["json"] == {
        "hash_tags": ["cats", "dogs"],
        "scraper_cnt": 10,
    }
    assert result["result"] == {"taskId": "T1"}


def test_v1_search_public_posts_json_body_with_type() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["json"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(200, json={"code": "0000", "data": {"items": []}})

    result = run(
        [
            "v1",
            "search-public",
            "--search-param",
            "hi",
            "--type",
            "TIKTOK",
            "--top-k",
            "5",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_public"
    assert captured["json"] == {
        "search_param": "hi",
        "type": "TIKTOK",
        "top_k": 5,
    }
    assert result["command"] == "search-public"


def test_v1_search_public_similar_images_uses_type_param(tmp_path: Path) -> None:
    img_path = tmp_path / "q.png"
    img_path.write_bytes(b"x")
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = request.read().decode("utf-8", errors="ignore")
        return httpx.Response(200, json={"code": "0000", "data": {"items": []}})

    result = run(
        [
            "v1",
            "search-public-similar-images",
            "--file",
            str(img_path),
            "--type",
            "YOUTUBE",
        ],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_public_similar_images"
    assert 'name="type"' in str(captured["body"])
    assert "YOUTUBE" in str(captured["body"])
    assert result["command"] == "search-public-similar-images"


def test_v1_search_public_audio_transcripts_uses_query_only() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["query"] = dict(request.url.params)
        return httpx.Response(200, json={"code": "0000", "data": {"hits": []}})

    result = run(
        ["v1", "search-public-audio-transcripts", "--query", "hi"],
        httpx.MockTransport(handler),
    )

    assert captured["path"] == "/serve/api/v1/search_public_audio_transcripts"
    assert captured["query"] == {"query": "hi"}
    assert result["command"] == "search-public-audio-transcripts"
