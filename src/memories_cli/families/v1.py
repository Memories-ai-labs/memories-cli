from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
from typing import Any, Mapping

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.http import send_request


def _response_data(body: Mapping[str, Any]) -> Mapping[str, Any]:
    data = body.get("data")
    return data if isinstance(data, Mapping) else {}


def _response_list(data: Mapping[str, Any], field: str) -> list[Any]:
    value = data.get(field)
    return value if isinstance(value, list) else []


def _normalize_transcription_segment(segment: Any) -> Any:
    if not isinstance(segment, dict):
        return segment

    normalized = dict(segment)
    if normalized.get("text") is None and normalized.get("content") is not None:
        normalized["text"] = normalized.get("content")
    return normalized


def normalize_v1_upload(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    return {
        "videoNo": data.get("videoNo"),
        "videoName": data.get("videoName"),
        "videoStatus": data.get("videoStatus"),
        "uploadTime": data.get("uploadTime"),
    }


def normalize_v1_data_passthrough(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    return dict(data) if data else {}


def normalize_v1_list(body: dict[str, Any], field: str) -> dict[str, Any]:
    data = _response_data(body)
    items = _response_list(data, field)
    return {"items": items, "count": len(items)}


def normalize_v1_task_submission(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    return {"taskId": data.get("taskId")}


def normalize_v1_videos(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    videos = _response_list(data, "videos")
    return {
        "items": videos,
        "videoNos": [
            video.get("video_no")
            for video in videos
            if isinstance(video, dict) and video.get("video_no")
        ],
    }


def normalize_v1_list_videos(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    videos = _response_list(data, "videos")
    return {
        "items": videos,
        "page": {
            "current": data.get("current"),
            "size": data.get("size"),
            "total": data.get("total"),
        },
    }


def normalize_transcriptions(body: dict[str, Any]) -> dict[str, Any]:
    data = _response_data(body)
    segments = [
        _normalize_transcription_segment(segment)
        for segment in _response_list(data, "transcriptions")
    ]
    return {
        "videoNo": data.get("videoNo"),
        "segments": segments,
        "count": len(segments),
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
    return _result_payload(
        command=command,
        request=request,
        normalized=normalized,
        body=body,
    )


def _result_payload(
    *,
    command: str,
    request: dict[str, Any],
    normalized: dict[str, Any],
    body: Any,
) -> dict[str, Any]:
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
    platform: str | None = None,
    creator: str | None = None,
    hashtag: str | None = None,
    task_id: str | None = None,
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
    if platform is not None:
        request["platform"] = platform
    if creator is not None:
        request["creator"] = creator
    if hashtag is not None:
        request["hashtag"] = hashtag
    if task_id is not None:
        request["taskId"] = task_id

    return request


def _content_type(headers: dict[str, Any]) -> str | None:
    return headers.get("content-type") or headers.get("Content-Type")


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
    content_type = _content_type(response.get("headers") or {})
    if content_type is not None:
        details["contentType"] = content_type

    raise CliError("api_error", message, details=details)


def _build_task_submission_body(
    *,
    callback: str | None = None,
    unique_id: str | None = None,
    url: str | None = None,
    platform: str | None = None,
    creator: str | None = None,
    hashtag: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}

    if url is not None:
        body["url"] = url
    if platform is not None:
        body["platform"] = platform
    if creator is not None:
        body["creator"] = creator
    if hashtag is not None:
        body["hashtag"] = hashtag
    if callback is not None:
        body["callback"] = callback
    if unique_id is not None:
        body["unique_id"] = unique_id

    return body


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


def run_v1_upload_platform_url(
    *,
    url: str,
    config: ResolvedConfig,
    callback: str | None = None,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper_url",
        json_body=_build_task_submission_body(
            url=url,
            callback=callback,
            unique_id=unique_id,
        ),
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-platform-url",
        request=_build_wrapped_request(
            url=url,
            callback=callback,
            unique_id=unique_id,
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_upload_creator(
    *,
    creator: str,
    config: ResolvedConfig,
    platform: str | None = None,
    callback: str | None = None,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper",
        json_body=_build_task_submission_body(
            platform=platform,
            creator=creator,
            callback=callback,
            unique_id=unique_id,
        ),
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-creator",
        request=_build_wrapped_request(
            platform=platform,
            creator=creator,
            callback=callback,
            unique_id=unique_id,
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_upload_hashtag(
    *,
    hashtag: str,
    config: ResolvedConfig,
    platform: str | None = None,
    callback: str | None = None,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper_tag",
        json_body=_build_task_submission_body(
            platform=platform,
            hashtag=hashtag,
            callback=callback,
            unique_id=unique_id,
        ),
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-hashtag",
        request=_build_wrapped_request(
            platform=platform,
            hashtag=hashtag,
            callback=callback,
            unique_id=unique_id,
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_videos_by_task_id(
    *,
    task_id: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = {"task_id": task_id}
    if unique_id is not None:
        query["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_ids_by_task_id",
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="videos-by-task-id",
        request=_build_wrapped_request(task_id=task_id, unique_id=unique_id),
        normalized=normalize_v1_videos(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_list_videos(
    *,
    page_no: int = 1,
    page_size: int = 20,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    request = {"pageNo": page_no, "pageSize": page_size}
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/list_videos",
        json_body={"page_no": page_no, "page_size": page_size},
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="list-videos",
        request=request,
        normalized=normalize_v1_list_videos(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_download(
    *,
    video_no: str,
    output_path: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body: dict[str, Any] = {"video_no": video_no}
    if unique_id is not None:
        json_body["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/download",
        json_body=json_body,
        output_path=output_path,
        transport=transport,
    )
    if response.get("body") is not None:
        _raise_download_json_error(response)

    return _result_payload(
        command="download",
        request=_build_wrapped_request(unique_id=unique_id)
        | {"videoNo": video_no, "outputPath": output_path},
        normalized={
            "outputPath": response.get("outputPath"),
            "contentType": _content_type(response.get("headers") or {}),
        },
        body=None,
    )


def run_v1_video_transcription(
    *,
    video_no: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = {"video_no": video_no}
    if unique_id is not None:
        query["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_transcription",
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="video-transcription",
        request=_build_wrapped_request(unique_id=unique_id) | {"videoNo": video_no},
        normalized=normalize_transcriptions(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_audio_transcription(
    *,
    video_no: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = {"video_no": video_no}
    if unique_id is not None:
        query["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/get_audio_transcription",
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="audio-transcription",
        request=_build_wrapped_request(unique_id=unique_id) | {"videoNo": video_no},
        normalized=normalize_transcriptions(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_delete_videos(
    *,
    video_nos: list[str],
    yes: bool,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    if not yes:
        raise CliError(
            "validation_error",
            "delete-videos requires --yes",
            details={"videoNos": video_nos},
        )

    query = {"unique_id": unique_id} if unique_id is not None else None
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/delete_videos",
        json_body=video_nos,
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="delete-videos",
        request=_build_wrapped_request(unique_id=unique_id) | {"videoNos": video_nos},
        normalized={"deletedVideoNos": video_nos, "uniqueId": unique_id},
        body=body,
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


def handle_v1_upload_platform_url(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_platform_url(
        url=args.url,
        callback=args.callback,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_upload_creator(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_creator(
        platform=args.platform,
        creator=args.creator,
        callback=args.callback,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_upload_hashtag(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_hashtag(
        platform=args.platform,
        hashtag=args.hashtag,
        callback=args.callback,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_videos_by_task_id(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_videos_by_task_id(
        task_id=args.task_id,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_list_videos(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_list_videos(
        page_no=args.page_no,
        page_size=args.page_size,
        config=config,
        transport=transport,
    )


def handle_v1_download(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_download(
        video_no=args.video_no,
        output_path=args.output,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_video_transcription(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_video_transcription(
        video_no=args.video_no,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_audio_transcription(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_audio_transcription(
        video_no=args.video_no,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_delete_videos(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_delete_videos(
        video_nos=args.video_nos,
        yes=args.yes,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def _drop_none(values: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}


def _build_image_upload_fields(
    *,
    unique_id: str | None = None,
    datetime_taken: str | None = None,
    camera_model: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    tags: list[str] | None = None,
) -> dict[str, Any]:
    return _drop_none(
        {
            "unique_id": unique_id,
            "datetime_taken": datetime_taken,
            "camera_model": camera_model,
            "latitude": latitude,
            "longitude": longitude,
            "tags": tags if tags else None,
        }
    )


def _multipart_image_upload_fields(
    file_paths: list[Path],
    handles: list[Any],
    fields: dict[str, Any],
) -> list[tuple[str, Any]]:
    multipart: list[tuple[str, Any]] = [
        ("files", (file_path.name, handle, "application/octet-stream"))
        for file_path, handle in zip(file_paths, handles)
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


def run_v1_upload_image(
    *,
    file_paths: list[str],
    config: ResolvedConfig,
    unique_id: str | None = None,
    datetime_taken: str | None = None,
    camera_model: str | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    tags: list[str] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_paths = [Path(file_path) for file_path in file_paths]
    fields = _build_image_upload_fields(
        unique_id=unique_id,
        datetime_taken=datetime_taken,
        camera_model=camera_model,
        latitude=latitude,
        longitude=longitude,
        tags=tags,
    )

    with ExitStack() as stack:
        try:
            handles = [stack.enter_context(path.open("rb")) for path in upload_paths]
        except OSError as exc:
            raise CliError(
                "validation_error",
                "Unable to read image upload file",
                details={"paths": [str(path) for path in upload_paths]},
            ) from exc

        response = send_request(
            config,
            family="v1",
            method="POST",
            path="/serve/api/v1/upload_img",
            files=_multipart_image_upload_fields(upload_paths, handles, fields),
            transport=transport,
        )

    body = response.get("body")
    return _result_payload(
        command="upload-image",
        request=_drop_none(
            {
                "filePaths": file_paths,
                "uniqueId": unique_id,
                "datetimeTaken": datetime_taken,
                "cameraModel": camera_model,
                "latitude": latitude,
                "longitude": longitude,
                "tags": tags,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_get_metadata(
    *,
    video_no: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = {"video_no": video_no}
    if unique_id is not None:
        query["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/get_metadata",
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="get-metadata",
        request=_drop_none({"videoNo": video_no, "uniqueId": unique_id}),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_video_caption(
    *,
    video_no: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    query = {"video_no": video_no}
    if unique_id is not None:
        query["unique_id"] = unique_id

    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_caption",
        query=query,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="video-caption",
        request=_drop_none({"videoNo": video_no, "uniqueId": unique_id}),
        normalized=normalize_transcriptions(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_list_unique_ids(
    *,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/list_unique_ids",
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="list-unique-ids",
        request={},
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_download_by_bucket_blob(
    *,
    bucket: str,
    blob: str,
    output_path: str,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/download",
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
            "contentType": _content_type(response.get("headers") or {}),
        },
        body=None,
    )


def _build_search_body(
    *,
    search_param: str,
    search_type: str | None = None,
    unique_id: str | None = None,
    top_k: int | None = None,
    filtering_level: str | None = None,
    video_nos: list[str] | None = None,
    tag: str | None = None,
    camera_tag: str | None = None,
    datetime_taken: int | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"search_param": search_param}
    body.update(
        _drop_none(
            {
                "search_type": search_type,
                "unique_id": unique_id,
                "top_k": top_k,
                "filtering_level": filtering_level,
                "video_nos": video_nos if video_nos else None,
                "tag": tag,
                "camera_tag": camera_tag,
                "datetime_taken": datetime_taken,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    )
    return body


def run_v1_search(
    *,
    search_param: str,
    config: ResolvedConfig,
    search_type: str | None = None,
    unique_id: str | None = None,
    top_k: int | None = None,
    filtering_level: str | None = None,
    video_nos: list[str] | None = None,
    tag: str | None = None,
    camera_tag: str | None = None,
    datetime_taken: int | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = _build_search_body(
        search_param=search_param,
        search_type=search_type,
        unique_id=unique_id,
        top_k=top_k,
        filtering_level=filtering_level,
        video_nos=video_nos,
        tag=tag,
        camera_tag=camera_tag,
        datetime_taken=datetime_taken,
        latitude=latitude,
        longitude=longitude,
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/search",
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="search",
        request=_drop_none(
            {
                "searchParam": search_param,
                "searchType": search_type,
                "uniqueId": unique_id,
                "topK": top_k,
                "filteringLevel": filtering_level,
                "videoNos": video_nos if video_nos else None,
                "tag": tag,
                "cameraTag": camera_tag,
                "datetimeTaken": datetime_taken,
                "latitude": latitude,
                "longitude": longitude,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_search_similar_images(
    *,
    file_path: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    similarity: float | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_path = Path(file_path)
    fields = _drop_none({"unique_id": unique_id, "similarity": similarity})

    try:
        with upload_path.open("rb") as handle:
            response = send_request(
                config,
                family="v1",
                method="POST",
                path="/serve/api/v1/search_similar_images",
                files=_multipart_upload_fields(upload_path, handle, fields),
                transport=transport,
            )
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read query image at {upload_path}",
            details={"path": str(upload_path)},
        ) from exc

    body = response.get("body")
    return _result_payload(
        command="search-similar-images",
        request=_drop_none(
            {
                "filePath": file_path,
                "uniqueId": unique_id,
                "similarity": similarity,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_search_clips_by_image(
    *,
    file_path: str,
    video_no: str,
    prompt: str,
    config: ResolvedConfig,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_path = Path(file_path)
    fields = _drop_none(
        {"video_no": video_no, "prompt": prompt, "unique_id": unique_id}
    )

    try:
        with upload_path.open("rb") as handle:
            response = send_request(
                config,
                family="v1",
                method="POST",
                path="/serve/api/v1/search_clips_by_image",
                files=_multipart_upload_fields(upload_path, handle, fields),
                transport=transport,
            )
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read query image at {upload_path}",
            details={"path": str(upload_path)},
        ) from exc

    body = response.get("body")
    return _result_payload(
        command="search-clips-by-image",
        request=_drop_none(
            {
                "filePath": file_path,
                "videoNo": video_no,
                "prompt": prompt,
                "uniqueId": unique_id,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_search_audio_transcripts(
    *,
    query: str,
    config: ResolvedConfig,
    page: int | None = None,
    page_size: int | None = None,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    params = _drop_none(
        {
            "query": query,
            "page": page,
            "page_size": page_size,
            "unique_id": unique_id,
        }
    )
    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/search_audio_transcripts",
        query={key: str(value) for key, value in params.items()},
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="search-audio-transcripts",
        request=_drop_none(
            {
                "query": query,
                "page": page,
                "pageSize": page_size,
                "uniqueId": unique_id,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def _build_scraper_url_public_body(
    *,
    video_urls: list[str],
    tiktok_post_urls: list[str] | None = None,
    unique_id: str | None = None,
    callback_url: str | None = None,
    quality: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"video_urls": video_urls}
    body.update(
        _drop_none(
            {
                "tiktok_post_urls": tiktok_post_urls if tiktok_post_urls else None,
                "unique_id": unique_id,
                "callback_url": callback_url,
                "quality": quality,
            }
        )
    )
    return body


def run_v1_upload_platform_url_public(
    *,
    video_urls: list[str],
    config: ResolvedConfig,
    tiktok_post_urls: list[str] | None = None,
    unique_id: str | None = None,
    callback_url: str | None = None,
    quality: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = _build_scraper_url_public_body(
        video_urls=video_urls,
        tiktok_post_urls=tiktok_post_urls,
        unique_id=unique_id,
        callback_url=callback_url,
        quality=quality,
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper_url_public",
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-platform-url-public",
        request=_drop_none(
            {
                "videoUrls": video_urls,
                "tiktokPostUrls": tiktok_post_urls if tiktok_post_urls else None,
                "uniqueId": unique_id,
                "callbackUrl": callback_url,
                "quality": quality,
            }
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_upload_creator_public(
    *,
    username: str,
    config: ResolvedConfig,
    scraper_cnt: int | None = None,
    callback_url: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = _drop_none(
        {
            "username": username,
            "scraper_cnt": scraper_cnt,
            "callback_url": callback_url,
        }
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper_public",
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-creator-public",
        request=_drop_none(
            {
                "username": username,
                "scraperCnt": scraper_cnt,
                "callbackUrl": callback_url,
            }
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_upload_hashtag_public(
    *,
    hash_tags: list[str],
    config: ResolvedConfig,
    scraper_cnt: int | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = _drop_none(
        {
            "hash_tags": hash_tags,
            "scraper_cnt": scraper_cnt,
        }
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/scraper_tag_public",
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="upload-hashtag-public",
        request=_drop_none(
            {
                "hashTags": hash_tags,
                "scraperCnt": scraper_cnt,
            }
        ),
        normalized=normalize_v1_task_submission(body if isinstance(body, dict) else {}),
        body=body,
    )


def _build_search_public_body(
    *,
    search_param: str,
    search_type: str | None = None,
    type: str | None = None,
    top_k: int | None = None,
    filtering_level: str | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {"search_param": search_param}
    body.update(
        _drop_none(
            {
                "search_type": search_type,
                "type": type,
                "top_k": top_k,
                "filtering_level": filtering_level,
            }
        )
    )
    return body


def run_v1_search_public(
    *,
    search_param: str,
    config: ResolvedConfig,
    search_type: str | None = None,
    platform_type: str | None = None,
    top_k: int | None = None,
    filtering_level: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    json_body = _build_search_public_body(
        search_param=search_param,
        search_type=search_type,
        type=platform_type,
        top_k=top_k,
        filtering_level=filtering_level,
    )
    response = send_request(
        config,
        family="v1",
        method="POST",
        path="/serve/api/v1/search_public",
        json_body=json_body,
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="search-public",
        request=_drop_none(
            {
                "searchParam": search_param,
                "searchType": search_type,
                "type": platform_type,
                "topK": top_k,
                "filteringLevel": filtering_level,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_search_public_similar_images(
    *,
    file_path: str,
    config: ResolvedConfig,
    platform_type: str | None = None,
    similarity: float | None = None,
    unique_id: str | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    upload_path = Path(file_path)
    fields = _drop_none(
        {
            "type": platform_type,
            "similarity": similarity,
            "unique_id": unique_id,
        }
    )

    try:
        with upload_path.open("rb") as handle:
            response = send_request(
                config,
                family="v1",
                method="POST",
                path="/serve/api/v1/search_public_similar_images",
                files=_multipart_upload_fields(upload_path, handle, fields),
                transport=transport,
            )
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read query image at {upload_path}",
            details={"path": str(upload_path)},
        ) from exc

    body = response.get("body")
    return _result_payload(
        command="search-public-similar-images",
        request=_drop_none(
            {
                "filePath": file_path,
                "type": platform_type,
                "similarity": similarity,
                "uniqueId": unique_id,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def run_v1_search_public_audio_transcripts(
    *,
    query: str,
    config: ResolvedConfig,
    page: int | None = None,
    page_size: int | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    params = _drop_none(
        {
            "query": query,
            "page": page,
            "page_size": page_size,
        }
    )
    response = send_request(
        config,
        family="v1",
        method="GET",
        path="/serve/api/v1/search_public_audio_transcripts",
        query={key: str(value) for key, value in params.items()},
        transport=transport,
    )
    body = response.get("body")
    return _result_payload(
        command="search-public-audio-transcripts",
        request=_drop_none(
            {
                "query": query,
                "page": page,
                "pageSize": page_size,
            }
        ),
        normalized=normalize_v1_data_passthrough(body if isinstance(body, dict) else {}),
        body=body,
    )


def handle_v1_upload_image(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_image(
        file_paths=args.file_paths,
        unique_id=args.unique_id,
        datetime_taken=args.datetime_taken,
        camera_model=args.camera_model,
        latitude=args.latitude,
        longitude=args.longitude,
        tags=args.tags,
        config=config,
        transport=transport,
    )


def handle_v1_get_metadata(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_get_metadata(
        video_no=args.video_no,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_video_caption(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_video_caption(
        video_no=args.video_no,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_list_unique_ids(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    del args
    return run_v1_list_unique_ids(config=config, transport=transport)


def handle_v1_download_by_bucket_blob(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_download_by_bucket_blob(
        bucket=args.bucket,
        blob=args.blob,
        output_path=args.output,
        config=config,
        transport=transport,
    )


def handle_v1_search(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search(
        search_param=args.search_param,
        search_type=args.search_type,
        unique_id=args.unique_id,
        top_k=args.top_k,
        filtering_level=args.filtering_level,
        video_nos=args.video_nos,
        tag=args.tag,
        camera_tag=args.camera_tag,
        datetime_taken=args.datetime_taken,
        latitude=args.latitude,
        longitude=args.longitude,
        config=config,
        transport=transport,
    )


def handle_v1_search_similar_images(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_similar_images(
        file_path=args.file_path,
        unique_id=args.unique_id,
        similarity=args.similarity,
        config=config,
        transport=transport,
    )


def handle_v1_search_clips_by_image(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_clips_by_image(
        file_path=args.file_path,
        video_no=args.video_no,
        prompt=args.prompt,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_search_audio_transcripts(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_audio_transcripts(
        query=args.query,
        page=args.page,
        page_size=args.page_size,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_upload_platform_url_public(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_platform_url_public(
        video_urls=args.video_urls,
        tiktok_post_urls=args.tiktok_post_urls,
        unique_id=args.unique_id,
        callback_url=args.callback_url,
        quality=args.quality,
        config=config,
        transport=transport,
    )


def handle_v1_upload_creator_public(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_creator_public(
        username=args.username,
        scraper_cnt=args.scraper_cnt,
        callback_url=args.callback_url,
        config=config,
        transport=transport,
    )


def handle_v1_upload_hashtag_public(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_upload_hashtag_public(
        hash_tags=args.hash_tags,
        scraper_cnt=args.scraper_cnt,
        config=config,
        transport=transport,
    )


def handle_v1_search_public(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_public(
        search_param=args.search_param,
        search_type=args.search_type,
        platform_type=args.platform_type,
        top_k=args.top_k,
        filtering_level=args.filtering_level,
        config=config,
        transport=transport,
    )


def handle_v1_search_public_similar_images(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_public_similar_images(
        file_path=args.file_path,
        platform_type=args.platform_type,
        similarity=args.similarity,
        unique_id=args.unique_id,
        config=config,
        transport=transport,
    )


def handle_v1_search_public_audio_transcripts(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_v1_search_public_audio_transcripts(
        query=args.query,
        page=args.page,
        page_size=args.page_size,
        config=config,
        transport=transport,
    )
