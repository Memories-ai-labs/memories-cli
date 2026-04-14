from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Mapping, Sequence

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.http import send_request


def _parse_query_pairs(values: list[str]) -> list[tuple[str, str]] | None:
    if not values:
        return None

    query: list[tuple[str, str]] = []
    for value in values:
        key, separator, item_value = value.partition("=")
        if not separator or not key:
            raise CliError(
                "validation_error",
                "Query parameters must use key=value syntax",
                details={"value": value},
            )
        query.append((key, item_value))

    return query


def _load_json_file(path: str | None) -> Any | None:
    if path is None:
        return None

    payload_path = Path(path)
    try:
        return json.loads(payload_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise CliError(
            "validation_error",
            f"Invalid JSON in request body file at {payload_path}",
            details={"path": str(payload_path)},
        ) from exc
    except OSError as exc:
        raise CliError(
            "validation_error",
            f"Unable to read request body file at {payload_path}",
            details={"path": str(payload_path)},
        ) from exc


def run_raw_request(
    family: str,
    method: str,
    path: str,
    config: ResolvedConfig,
    json_body: Any | None = None,
    query: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
    files: Any | None = None,
    output_path: str | Path | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    result = send_request(
        config,
        family=family,
        method=method,
        path=path,
        json_body=json_body,
        query=query,
        files=files,
        output_path=output_path,
        transport=transport,
    )

    return {
        "ok": True,
        "family": family,
        "command": "raw-request",
        "request": {"method": method, "path": path},
        "result": result,
        "raw": result.get("body"),
    }


def handle_raw_request(
    args: Any,
    config: ResolvedConfig,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    return run_raw_request(
        family=args.target_family,
        method=args.method,
        path=args.path,
        config=config,
        json_body=_load_json_file(args.json_file),
        query=_parse_query_pairs(args.query),
        output_path=args.output,
        transport=transport,
    )
