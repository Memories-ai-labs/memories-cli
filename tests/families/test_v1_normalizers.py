from __future__ import annotations

from typing import Any, Callable

import httpx
import pytest

import memories_cli.families.v1 as v1_module
from memories_cli.config import ResolvedConfig


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


@pytest.mark.parametrize(
    ("runner", "expected_result"),
    [
        pytest.param(
            lambda config, transport: v1_module.run_v1_upload_url(
                url="https://example.com/demo.mp4",
                config=config,
                transport=transport,
            ),
            {
                "videoNo": None,
                "videoName": None,
                "videoStatus": None,
                "uploadTime": None,
            },
            id="upload-url",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_upload_platform_url(
                url="https://example.com/demo.mp4",
                config=config,
                transport=transport,
            ),
            {"taskId": None},
            id="upload-platform-url",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_videos_by_task_id(
                task_id="task-123",
                config=config,
                transport=transport,
            ),
            {"items": [], "videoNos": []},
            id="videos-by-task-id",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_list_videos(
                config=config,
                transport=transport,
            ),
            {"items": [], "page": {"current": None, "size": None, "total": None}},
            id="list-videos",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_video_transcription(
                video_no="VI568102998803353600",
                config=config,
                transport=transport,
            ),
            {"videoNo": None, "segments": [], "count": 0},
            id="video-transcription",
        ),
    ],
)
def test_v1_commands_preserve_raw_payload_when_data_is_not_an_object(
    runner: Callable[[ResolvedConfig, httpx.BaseTransport], dict[str, Any]],
    expected_result: dict[str, Any],
) -> None:
    payload = {"data": ["unexpected", "shape"], "message": "shape changed"}

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    result = runner(make_config(), httpx.MockTransport(handler))

    assert result["result"] == expected_result
    assert result["raw"] == payload


@pytest.mark.parametrize(
    "runner",
    [
        pytest.param(
            lambda config, transport: v1_module.run_v1_videos_by_task_id(
                task_id="task-123",
                config=config,
                transport=transport,
            ),
            id="videos-by-task-id",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_list_videos(
                config=config,
                transport=transport,
            ),
            id="list-videos",
        ),
    ],
)
def test_v1_video_commands_ignore_non_list_video_collections(
    runner: Callable[[ResolvedConfig, httpx.BaseTransport], dict[str, Any]],
) -> None:
    payload = {
        "data": {"videos": {"video_no": "VI568102998803353600"}, "current": 2},
        "message": "shape changed",
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    result = runner(make_config(), httpx.MockTransport(handler))

    assert result["result"]["items"] == []
    assert result["raw"] == payload


@pytest.mark.parametrize(
    "runner",
    [
        pytest.param(
            lambda config, transport: v1_module.run_v1_video_transcription(
                video_no="VI568102998803353600",
                config=config,
                transport=transport,
            ),
            id="video-transcription",
        ),
        pytest.param(
            lambda config, transport: v1_module.run_v1_audio_transcription(
                video_no="VI568102998803353600",
                config=config,
                transport=transport,
            ),
            id="audio-transcription",
        ),
    ],
)
def test_v1_transcription_commands_ignore_non_list_segments(
    runner: Callable[[ResolvedConfig, httpx.BaseTransport], dict[str, Any]],
) -> None:
    payload = {
        "data": {
            "videoNo": "VI568102998803353600",
            "transcriptions": {"start": 0, "text": "hello"},
        },
        "message": "shape changed",
    }

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    result = runner(make_config(), httpx.MockTransport(handler))

    assert result["result"] == {
        "videoNo": "VI568102998803353600",
        "segments": [],
        "count": 0,
    }
    assert result["raw"] == payload
