from __future__ import annotations

import argparse
from typing import Any

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.http import send_request

SUPPORTED_SOCIAL_PLATFORMS = {"youtube"}


def normalize_v2_async_submission(body: dict[str, Any]) -> dict[str, Any]:
    data = body.get("data")
    if not isinstance(data, dict):
        return {}

    task_id = data.get("task_id") or data.get("taskId")
    result = {}
    if task_id:
        result["taskId"] = task_id
    return result


def normalize_v2_sync_result(body: dict[str, Any]) -> dict[str, Any]:
    data = body.get("data")
    if not isinstance(data, dict):
        return {}

    result: dict[str, Any] = {}
    items = data.get("items")

    if data.get("model") is not None:
        result["model"] = data.get("model")

    if isinstance(items, list):
        result["items"] = items
        result["count"] = len(items)

    return result


def validate_platform(platform: str) -> str:
    normalized = platform.strip().lower()
    if normalized not in SUPPORTED_SOCIAL_PLATFORMS:
        raise argparse.ArgumentTypeError(f"unsupported platform: {platform}")
    return normalized


def social_path(platform: str, kind: str) -> str:
    return f"/{platform}/video/{kind}"


def normalize_social_items(body: dict[str, Any]) -> list[Any] | None:
    data = body.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return None


def _build_asset_request(asset_id: str) -> dict[str, Any]:
    return {"assetId": asset_id}


def _build_asset_body(asset_id: str) -> dict[str, Any]:
    return {"asset_id": asset_id}


def _build_social_request(
    *,
    platform: str,
    video_url: str,
    channel: str | None = None,
) -> dict[str, Any]:
    request = {"platform": platform, "videoUrl": video_url}
    if channel is not None:
        request["channel"] = channel
    return request


def _build_social_body(video_url: str, channel: str | None = None) -> dict[str, Any]:
    body = {"video_url": video_url}
    if channel is not None:
        body["channel"] = channel
    return body


def _normalize_social_result(
    *,
    platform: str,
    kind: str,
    body: dict[str, Any],
) -> dict[str, Any]:
    data = body.get("data")
    if isinstance(data, dict):
        nested_items = data.get("items")
        if isinstance(nested_items, list):
            return {
                "platform": platform,
                "kind": kind,
                "items": nested_items,
                "count": len(nested_items),
            }

    if kind == "transcript" and isinstance(data, dict):
        content = data.get("content")
        if isinstance(content, list):
            result = {
                "platform": platform,
                "kind": kind,
                "items": content,
                "count": len(content),
            }
            if data.get("lang") is not None:
                result["lang"] = data.get("lang")
            if isinstance(data.get("availableLangs"), list):
                result["availableLangs"] = data.get("availableLangs")
            return result

    items = normalize_social_items(body)
    if items is None:
        return {}
    return {"platform": platform, "kind": kind, "items": items}


def _result_payload(
    *,
    command: str,
    request: dict[str, Any],
    normalized: dict[str, Any],
    body: Any,
) -> dict[str, Any]:
    return {
        "ok": True,
        "family": "v2",
        "command": command,
        "request": request,
        "result": normalized,
        "raw": body,
    }


def run_v2_transcribe(
    *,
    command: str,
    path: str,
    asset_id: str,
    is_async: bool,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="POST",
        path=path,
        json_body=_build_asset_body(asset_id),
        transport=transport,
    )
    body = response.get("body")
    normalized = (
        normalize_v2_async_submission(body if isinstance(body, dict) else {})
        if is_async
        else normalize_v2_sync_result(body if isinstance(body, dict) else {})
    )
    return _result_payload(
        command=command,
        request=_build_asset_request(asset_id),
        normalized=normalized,
        body=body,
    )


def run_v2_social_metadata(
    *,
    platform: str,
    video_url: str,
    channel: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="POST",
        path=social_path(platform, "metadata"),
        json_body=_build_social_body(video_url, channel),
        transport=transport,
    )
    body = response.get("body")
    normalized = _normalize_social_result(
        platform=platform,
        kind="metadata",
        body=body if isinstance(body, dict) else {},
    )
    return _result_payload(
        command="metadata",
        request=_build_social_request(
            platform=platform,
            video_url=video_url,
            channel=channel,
        ),
        normalized=normalized,
        body=body,
    )


def run_v2_social_transcript(
    *,
    platform: str,
    video_url: str,
    channel: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="POST",
        path=social_path(platform, "transcript"),
        json_body=_build_social_body(video_url, channel),
        transport=transport,
    )
    body = response.get("body")
    normalized = _normalize_social_result(
        platform=platform,
        kind="transcript",
        body=body if isinstance(body, dict) else {},
    )
    return _result_payload(
        command="transcript",
        request=_build_social_request(
            platform=platform,
            video_url=video_url,
            channel=channel,
        ),
        normalized=normalized,
        body=body,
    )


def run_v2_social_mai_transcript(
    *,
    platform: str,
    video_url: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="POST",
        path=social_path(platform, "mai/transcript"),
        json_body=_build_social_body(video_url),
        transport=transport,
    )
    body = response.get("body")
    normalized = normalize_v2_async_submission(body if isinstance(body, dict) else {})
    return _result_payload(
        command="mai-transcript",
        request=_build_social_request(platform=platform, video_url=video_url),
        normalized=normalized,
        body=body,
    )


def handle_v2_transcribe(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_transcribe(
        command=args.command_name,
        path=args.v2_path,
        asset_id=args.asset_id,
        is_async=args.v2_async,
        config=config,
        transport=transport,
    )


def handle_v2_social_metadata(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_social_metadata(
        platform=args.platform,
        video_url=args.video_url,
        channel=args.channel,
        config=config,
        transport=transport,
    )


def handle_v2_social_transcript(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_social_transcript(
        platform=args.platform,
        video_url=args.video_url,
        channel=args.channel,
        config=config,
        transport=transport,
    )


def handle_v2_social_mai_transcript(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_social_mai_transcript(
        platform=args.platform,
        video_url=args.video_url,
        config=config,
        transport=transport,
    )
