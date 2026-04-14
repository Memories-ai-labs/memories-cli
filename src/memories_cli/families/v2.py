from __future__ import annotations

from typing import Any

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.http import send_request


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


def _build_asset_request(asset_id: str) -> dict[str, Any]:
    return {"assetId": asset_id}


def _build_asset_body(asset_id: str) -> dict[str, Any]:
    return {"asset_id": asset_id}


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
