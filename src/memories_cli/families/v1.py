from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.http import send_request


def normalize_v1_upload(body: dict[str, Any]) -> dict[str, Any]:
    data = body.get("data") or {}
    return {
        "videoNo": data.get("videoNo"),
        "videoName": data.get("videoName"),
        "videoStatus": data.get("videoStatus"),
        "uploadTime": data.get("uploadTime"),
    }


def _build_upload_fields(
    *,
    callback: str | None = None,
    unique_id: str | None = None,
    datetime_taken: str | None = None,
    camera_model: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    tags: list[str] | None = None,
    retain_original_video: bool | None = None,
    video_transcription_prompt: str | None = None,
) -> dict[str, Any]:
    fields: dict[str, Any] = {}

    if callback is not None:
        fields["callback"] = callback
    if unique_id is not None:
        fields["unique_id"] = unique_id
    if datetime_taken is not None:
        fields["datetime_taken"] = datetime_taken
    if camera_model is not None:
        fields["camera_model"] = camera_model
    if latitude is not None:
        fields["latitude"] = latitude
    if longitude is not None:
        fields["longitude"] = longitude
    if tags:
        fields["tags"] = tags
    if retain_original_video is not None:
        fields["retain_original_video"] = retain_original_video
    if video_transcription_prompt is not None:
        fields["video_transcription_prompt"] = video_transcription_prompt

    return fields


def _multipart_upload_fields(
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


def _upload_result(
    *,
    command: str,
    request: dict[str, Any],
    response: dict[str, Any],
) -> dict[str, Any]:
    body = response.get("body")
    normalized = normalize_v1_upload(body if isinstance(body, dict) else {})
    return {
        "ok": True,
        "family": "v1",
        "command": command,
        "request": request,
        "result": normalized,
        "raw": body,
    }


def _build_wrapped_request(
    *,
    url: str | None = None,
    file_path: str | None = None,
    callback: str | None = None,
    unique_id: str | None = None,
) -> dict[str, Any]:
    request: dict[str, Any] = {}

    if url is not None:
        request["url"] = url
    if file_path is not None:
        request["filePath"] = file_path
    if callback is not None:
        request["callback"] = callback
    if unique_id is not None:
        request["uniqueId"] = unique_id

    return request


def run_v1_upload_file(
    *,
    file_path: str,
    config: ResolvedConfig,
    callback: str | None = None,
    unique_id: str | None = None,
    datetime_taken: str | None = None,
    camera_model: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    tags: list[str] | None = None,
    retain_original_video: bool | None = None,
    video_transcription_prompt: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_path = Path(file_path)
    fields = _build_upload_fields(
        callback=callback,
        unique_id=unique_id,
        datetime_taken=datetime_taken,
        camera_model=camera_model,
        latitude=latitude,
        longitude=longitude,
        tags=tags,
        retain_original_video=retain_original_video,
        video_transcription_prompt=video_transcription_prompt,
    )

    try:
        with upload_path.open("rb") as handle:
            response = send_request(
                config,
                family="v1",
                method="POST",
                path="/serve/api/v1/upload",
                files=_multipart_upload_fields(upload_path, handle, fields),
                transport=transport,
            )
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read upload file at {upload_path}",
            details={"path": str(upload_path)},
        ) from exc

    return _upload_result(
        command="upload-file",
        request=_build_wrapped_request(
            file_path=file_path,
            callback=callback,
            unique_id=unique_id,
        ),
        response=response,
    )


def run_v1_upload_url(
    *,
    url: str,
    config: ResolvedConfig,
    callback: str | None = None,
    unique_id: str | None = None,
    datetime_taken: str | None = None,
    camera_model: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    tags: list[str] | None = None,
    retain_original_video: bool | None = None,
    video_transcription_prompt: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = {"url": url}
    json_body.update(
        _build_upload_fields(
            callback=callback,
            unique_id=unique_id,
            datetime_taken=datetime_taken,
            camera_model=camera_model,
            latitude=latitude,
            longitude=longitude,
            tags=tags,
            retain_original_video=retain_original_video,
            video_transcription_prompt=video_transcription_prompt,
        )
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/upload_url",
        json_body=json_body,
        transport=transport,
    )

    return _upload_result(
        command="upload-url",
        request=_build_wrapped_request(
            url=url,
            callback=callback,
            unique_id=unique_id,
        ),
        response=response,
    )


def handle_v1_upload_file(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_file(
        file_path=args.file_path,
        callback=args.callback,
        unique_id=args.unique_id,
        datetime_taken=args.datetime_taken,
        camera_model=args.camera_model,
        latitude=args.latitude,
        longitude=args.longitude,
        tags=args.tags,
        retain_original_video=args.retain_original_video,
        video_transcription_prompt=args.video_transcription_prompt,
        config=config,
        transport=transport,
    )


def handle_v1_upload_url(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_url(
        url=args.url,
        callback=args.callback,
        unique_id=args.unique_id,
        datetime_taken=args.datetime_taken,
        camera_model=args.camera_model,
        latitude=args.latitude,
        longitude=args.longitude,
        tags=args.tags,
        retain_original_video=args.retain_original_video,
        video_transcription_prompt=args.video_transcription_prompt,
        config=config,
        transport=transport,
    )
