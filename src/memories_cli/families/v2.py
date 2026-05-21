from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.http import send_request

SUPPORTED_SOCIAL_PLATFORMS = {"youtube", "tiktok", "instagram", "twitter"}
SUPPORTED_SOCIAL_CHANNELS = {"apify", "rapid", "memories.ai"}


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


def validate_channel(channel: str) -> str:
    normalized = channel.strip()
    if normalized not in SUPPORTED_SOCIAL_CHANNELS:
        raise argparse.ArgumentTypeError(f"unsupported channel: {channel}")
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


def _drop_none(values: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}


def _data_passthrough(body: dict[str, Any]) -> dict[str, Any]:
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, dict):
        return dict(data)
    if isinstance(data, list):
        return {"items": data, "count": len(data)}
    return {}


def _multipart_single_file(
    file_path: Path,
    handle: Any,
    fields: dict[str, Any],
) -> list[tuple[str, Any]]:
    multipart: list[tuple[str, Any]] = [
        ("file", (file_path.name, handle, "application/octet-stream"))
    ]
    for name, value in fields.items():
        if isinstance(value, list):
            for item in value:
                multipart.append((name, (None, item)))
            continue
        if isinstance(value, bool):
            multipart.append((name, (None, "true" if value else "false")))
            continue
        multipart.append((name, (None, str(value))))
    return multipart


def _v2_post_json(
    *,
    command: str,
    path: str,
    json_body: dict[str, Any],
    request: dict[str, Any],
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
    is_async: bool = False,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="POST",
        path=path,
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    body_dict = body if isinstance(body, dict) else {}
    normalized = (
        normalize_v2_async_submission(body_dict)
        if is_async
        else _data_passthrough(body_dict)
    )
    return _result_payload(
        command=command,
        request=request,
        normalized=normalized,
        body=body,
    )


def _v2_get(
    *,
    command: str,
    path: str,
    query: dict[str, str] | None,
    request: dict[str, Any],
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="GET",
        path=path,
        query=query,
        transport=transport,
    )
    body = response.get("body")
    body_dict = body if isinstance(body, dict) else {}
    return _result_payload(
        command=command,
        request=request,
        normalized=_data_passthrough(body_dict),
        body=body,
    )


def run_v2_upload(
    *,
    file_path: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_path = Path(file_path)
    try:
        with upload_path.open("rb") as handle:
            response = send_request(
                config,
                family="v2",
                method="POST",
                path="/upload",
                files=_multipart_single_file(upload_path, handle, {}),
                transport=transport,
            )
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read upload file at {upload_path}",
            details={"path": str(upload_path)},
        ) from exc

    body = response.get("body")
    body_dict = body if isinstance(body, dict) else {}
    return _result_payload(
        command="upload",
        request={"filePath": file_path},
        normalized=_data_passthrough(body_dict),
        body=body,
    )


def run_v2_upload_signed_url(
    *,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return _v2_get(
        command="upload-signed-url",
        path="/upload-signed-url",
        query=None,
        request={},
        config=config,
        transport=transport,
    )


def run_v2_upload_by_signed_url(
    *,
    signed_url: str,
    asset_id: str | None,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none({"signed_url": signed_url, "asset_id": asset_id})
    return _v2_post_json(
        command="upload-by-signed-url",
        path="/upload-by-signed-url",
        json_body=body,
        request=_drop_none({"signedUrl": signed_url, "assetId": asset_id}),
        config=config,
        transport=transport,
    )


def _raise_download_json_error(response: dict[str, Any]) -> None:
    body = response.get("body")
    message = "Download returned JSON instead of binary content"
    if isinstance(body, dict):
        for field in ("message", "msg", "error"):
            value = body.get(field)
            if isinstance(value, str) and value:
                message = value
                break

    details: dict[str, Any] = {"httpStatus": response.get("status")}
    content_type = (response.get("headers") or {}).get("content-type")
    if content_type is not None:
        details["contentType"] = content_type

    raise CliError("api_error", message, details=details)


def run_v2_download_asset(
    *,
    asset_id: str,
    output_path: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="GET",
        path=f"/download/{asset_id}",
        output_path=output_path,
        transport=transport,
    )
    if response.get("body") is not None:
        _raise_download_json_error(response)

    return _result_payload(
        command="download-asset",
        request={"assetId": asset_id, "outputPath": output_path},
        normalized={
            "outputPath": response.get("outputPath"),
            "contentType": (response.get("headers") or {}).get("content-type"),
        },
        body=None,
    )


def run_v2_download_by_bucket_blob(
    *,
    bucket: str,
    blob: str,
    output_path: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v2",
        method="GET",
        path="/download-by-bucket-blob",
        query={"bucket": bucket, "blob": blob},
        output_path=output_path,
        transport=transport,
    )
    if response.get("body") is not None:
        _raise_download_json_error(response)

    return _result_payload(
        command="download-by-bucket-blob",
        request={"bucket": bucket, "blob": blob, "outputPath": output_path},
        normalized={
            "outputPath": response.get("outputPath"),
            "contentType": (response.get("headers") or {}).get("content-type"),
        },
        body=None,
    )


def run_v2_delete_asset(
    *,
    asset_id: str,
    yes: bool,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    if not yes:
        raise CliError(
            "validation_error",
            "delete-asset requires --yes",
            details={"assetId": asset_id},
        )
    response = send_request(
        config,
        family="v2",
        method="DELETE",
        path=f"/{asset_id}",
        transport=transport,
    )
    body = response.get("body")
    body_dict = body if isinstance(body, dict) else {}
    return _result_payload(
        command="delete-asset",
        request={"assetId": asset_id},
        normalized=_data_passthrough(body_dict),
        body=body,
    )


def run_v2_get_metadata(
    *,
    asset_id: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return _v2_get(
        command="get-metadata",
        path=f"/metadata/{asset_id}",
        query=None,
        request={"assetId": asset_id},
        config=config,
        transport=transport,
    )


def run_v2_extract_frames(
    *,
    asset_id: str,
    config: ResolvedConfig,
    interval: int | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query: dict[str, str] = {"asset_id": asset_id}
    if interval is not None:
        query["interval"] = str(interval)
    return _v2_get(
        command="extract-frames",
        path="/extract-frames",
        query=query,
        request=_drop_none({"assetId": asset_id, "interval": interval}),
        config=config,
        transport=transport,
    )


def run_v2_caption_image(
    *,
    asset_id: str,
    config: ResolvedConfig,
    prompt: str | None = None,
    model: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none({"asset_id": asset_id, "prompt": prompt, "model": model})
    return _v2_post_json(
        command="caption-image",
        path="/caption/image",
        json_body=body,
        request=_drop_none({"assetId": asset_id, "prompt": prompt, "model": model}),
        config=config,
        transport=transport,
    )


def run_v2_caption_video(
    *,
    asset_id: str,
    config: ResolvedConfig,
    prompt: str | None = None,
    model: str | None = None,
    persons: list[str] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none(
        {
            "asset_id": asset_id,
            "prompt": prompt,
            "model": model,
            "persons": persons if persons else None,
        }
    )
    return _v2_post_json(
        command="caption-video",
        path="/caption/video",
        json_body=body,
        request=_drop_none(
            {
                "assetId": asset_id,
                "prompt": prompt,
                "model": model,
                "persons": persons if persons else None,
            }
        ),
        config=config,
        transport=transport,
    )


def run_v2_caption_video_frame_description(
    *,
    asset_id: str,
    config: ResolvedConfig,
    model: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none({"asset_id": asset_id, "model": model})
    return _v2_post_json(
        command="caption-video-frame-description",
        path="/caption/video-frame-description",
        json_body=body,
        request=_drop_none({"assetId": asset_id, "model": model}),
        config=config,
        transport=transport,
    )


def run_v2_summary_video(
    *,
    asset_id: str,
    config: ResolvedConfig,
    prompt: str | None = None,
    model: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none({"asset_id": asset_id, "prompt": prompt, "model": model})
    return _v2_post_json(
        command="summary-video",
        path="/summary/video",
        json_body=body,
        request=_drop_none({"assetId": asset_id, "prompt": prompt, "model": model}),
        config=config,
        transport=transport,
        is_async=True,
    )


def run_v2_embeddings(
    *,
    kind: str,
    config: ResolvedConfig,
    asset_id: str | None = None,
    text: str | None = None,
    model: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none(
        {
            "asset_id": asset_id,
            "text": text,
            "model": model,
        }
    )
    return _v2_post_json(
        command=f"embeddings-{kind}",
        path=f"/embeddings/{kind}",
        json_body=body,
        request=_drop_none(
            {
                "assetId": asset_id,
                "text": text,
                "model": model,
            }
        ),
        config=config,
        transport=transport,
    )


def run_v2_speech_to_text(
    *,
    config: ResolvedConfig,
    provider: str,
    asset_id: str | None = None,
    url: str | None = None,
    source_url: str | None = None,
    language_code: str | None = None,
    diarize: bool | None = None,
    timestamps_granularity: str | None = None,
    num_speakers: int | None = None,
    tag_audio_events: bool | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    body = _drop_none(
        {
            "provider": provider,
            "asset_id": asset_id,
            "url": url,
            "source_url": source_url,
            "language_code": language_code,
            "diarize": diarize,
            "timestamps_granularity": timestamps_granularity,
            "num_speakers": num_speakers,
            "tag_audio_events": tag_audio_events,
        }
    )
    return _v2_post_json(
        command="speech-to-text",
        path="/transcriptions/speech-to-text",
        json_body=body,
        request=_drop_none(
            {
                "provider": provider,
                "assetId": asset_id,
                "url": url,
                "sourceUrl": source_url,
            }
        ),
        config=config,
        transport=transport,
    )


def run_v2_scraper(
    *,
    platform: str,
    kind: str,
    config: ResolvedConfig,
    video_url: str | None = None,
    video_id: str | None = None,
    comment_id: str | None = None,
    cursor: str | None = None,
    count: int | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = _drop_none(
        {
            "video_url": video_url,
            "video_id": video_id,
            "comment_id": comment_id,
            "cursor": cursor,
            "count": count,
        }
    )
    string_query = {key: str(value) for key, value in query.items()}
    return _v2_get(
        command=f"scraper-{platform}-{kind}",
        path=f"/scraper/{platform}/{kind}",
        query=string_query or None,
        request=_drop_none(
            {
                "platform": platform,
                "kind": kind,
                "videoUrl": video_url,
                "videoId": video_id,
                "commentId": comment_id,
                "cursor": cursor,
                "count": count,
            }
        ),
        config=config,
        transport=transport,
    )


def run_v2_chat_model(
    *,
    model_family: str,
    kind: str,
    config: ResolvedConfig,
    messages_file: str | None = None,
    messages: list[dict[str, Any]] | None = None,
    asset_id: str | None = None,
    image_url: str | None = None,
    video_url: str | None = None,
    prompt: str | None = None,
    extra_file: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    payload_messages: list[dict[str, Any]] | None = messages
    if payload_messages is None and messages_file is not None:
        path = Path(messages_file)
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CliError(
                "validation_error",
                f"Unable to read messages JSON at {path}",
                details={"path": str(path)},
            ) from exc
        if not isinstance(loaded, list):
            raise CliError(
                "validation_error",
                "messages JSON file must contain a list",
                details={"path": str(path)},
            )
        payload_messages = loaded

    if payload_messages is None and extra_file is not None:
        path = Path(extra_file)
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CliError(
                "validation_error",
                f"Unable to read JSON body file at {path}",
                details={"path": str(path)},
            ) from exc
        body = loaded if isinstance(loaded, dict) else {}
    else:
        body = _drop_none(
            {
                "messages": payload_messages,
                "asset_id": asset_id,
                "image_url": image_url,
                "video_url": video_url,
                "prompt": prompt,
            }
        )

    return _v2_post_json(
        command=f"{model_family}-{kind}",
        path=f"/{model_family}/{kind}",
        json_body=body,
        request=_drop_none(
            {
                "modelFamily": model_family,
                "kind": kind,
                "assetId": asset_id,
                "imageUrl": image_url,
                "videoUrl": video_url,
                "prompt": prompt,
            }
        ),
        config=config,
        transport=transport,
    )


def run_v2_stream_start(
    *,
    kind: str,
    config: ResolvedConfig,
    stream_url: str | None = None,
    callback: str | None = None,
    extra_file: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    if extra_file is not None:
        path = Path(extra_file)
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CliError(
                "validation_error",
                f"Unable to read JSON body file at {path}",
                details={"path": str(path)},
            ) from exc
        body = loaded if isinstance(loaded, dict) else {}
    else:
        body = _drop_none({"stream_url": stream_url, "callback": callback})

    return _v2_post_json(
        command=f"stream-{kind}-start",
        path=f"/stream/{kind}-start",
        json_body=body,
        request=_drop_none(
            {"kind": kind, "streamUrl": stream_url, "callback": callback}
        ),
        config=config,
        transport=transport,
        is_async=True,
    )


def run_v2_stream_stop(
    *,
    kind: str,
    config: ResolvedConfig,
    task_id: str,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return _v2_post_json(
        command=f"stream-{kind}-stop",
        path=f"/stream/{kind}-stop",
        json_body={"task_id": task_id},
        request={"kind": kind, "taskId": task_id},
        config=config,
        transport=transport,
    )


def handle_v2_upload(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_upload(
        file_path=args.file_path,
        config=config,
        transport=transport,
    )


def handle_v2_upload_signed_url(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    del args
    return run_v2_upload_signed_url(config=config, transport=transport)


def handle_v2_upload_by_signed_url(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_upload_by_signed_url(
        signed_url=args.signed_url,
        asset_id=args.asset_id,
        config=config,
        transport=transport,
    )


def handle_v2_download_asset(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_download_asset(
        asset_id=args.asset_id,
        output_path=args.output,
        config=config,
        transport=transport,
    )


def handle_v2_download_by_bucket_blob(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_download_by_bucket_blob(
        bucket=args.bucket,
        blob=args.blob,
        output_path=args.output,
        config=config,
        transport=transport,
    )


def handle_v2_delete_asset(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_delete_asset(
        asset_id=args.asset_id,
        yes=args.yes,
        config=config,
        transport=transport,
    )


def handle_v2_get_metadata(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_get_metadata(
        asset_id=args.asset_id,
        config=config,
        transport=transport,
    )


def handle_v2_extract_frames(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_extract_frames(
        asset_id=args.asset_id,
        interval=args.interval,
        config=config,
        transport=transport,
    )


def handle_v2_caption_image(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_caption_image(
        asset_id=args.asset_id,
        prompt=args.prompt,
        model=args.model,
        config=config,
        transport=transport,
    )


def handle_v2_caption_video(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_caption_video(
        asset_id=args.asset_id,
        prompt=args.prompt,
        model=args.model,
        persons=args.persons,
        config=config,
        transport=transport,
    )


def handle_v2_caption_video_frame_description(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_caption_video_frame_description(
        asset_id=args.asset_id,
        model=args.model,
        config=config,
        transport=transport,
    )


def handle_v2_summary_video(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_summary_video(
        asset_id=args.asset_id,
        prompt=args.prompt,
        model=args.model,
        config=config,
        transport=transport,
    )


def handle_v2_embeddings(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_embeddings(
        kind=args.embeddings_kind,
        asset_id=args.asset_id,
        text=args.text,
        model=args.model,
        config=config,
        transport=transport,
    )


def handle_v2_speech_to_text(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_speech_to_text(
        provider=args.provider,
        asset_id=args.asset_id,
        url=args.url,
        source_url=args.source_url,
        language_code=args.language_code,
        diarize=args.diarize,
        timestamps_granularity=args.timestamps_granularity,
        num_speakers=args.num_speakers,
        tag_audio_events=args.tag_audio_events,
        config=config,
        transport=transport,
    )


def handle_v2_scraper(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_scraper(
        platform=args.scraper_platform,
        kind=args.scraper_kind,
        video_url=args.video_url,
        video_id=args.video_id,
        comment_id=args.comment_id,
        cursor=args.cursor,
        count=args.count,
        config=config,
        transport=transport,
    )


def handle_v2_chat_model(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_chat_model(
        model_family=args.model_family,
        kind=args.model_kind,
        messages_file=args.messages_file,
        asset_id=args.asset_id,
        image_url=args.image_url,
        video_url=args.video_url,
        prompt=args.prompt,
        extra_file=args.json_file,
        config=config,
        transport=transport,
    )


def handle_v2_stream_start(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_stream_start(
        kind=args.stream_kind,
        stream_url=args.stream_url,
        callback=args.callback,
        extra_file=args.json_file,
        config=config,
        transport=transport,
    )


def handle_v2_stream_stop(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v2_stream_stop(
        kind=args.stream_kind,
        task_id=args.task_id,
        config=config,
        transport=transport,
    )
