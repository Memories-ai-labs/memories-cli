from __future__ import annotations

import os
from pathlib import Path
from tempfile import mkstemp
from typing import Any, Mapping, Sequence

import httpx

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError

_API_ERROR_CODES = {
    "0401": "auth_error",
    "0429": "api_error",
}
_SUCCESS_API_CODES = {"0000", "200"}
_HTTP_ERROR_CODES = {
    401: "auth_error",
    403: "auth_error",
    404: "not_found",
    429: "api_error",
}


def base_url_for_family(config: ResolvedConfig, family: str) -> str:
    if family == "v1":
        return config.v1_base_url
    if family == "v2":
        return config.v2_base_url

    raise CliError(
        "validation_error",
        f"Unsupported API family: {family}",
        details={"family": family},
    )


def _build_url(base_url: str, path: str) -> str:
    return f"{base_url.rstrip('/')}/{path.lstrip('/')}"


def _is_json_response(response: httpx.Response) -> bool:
    content_type = response.headers.get("content-type", "")
    return "json" in content_type.lower()


def _extract_api_error_code(body: Any) -> str | None:
    if not isinstance(body, Mapping):
        return None

    code = body.get("code")
    if code is None:
        return None

    return str(code)


def _extract_error_message(body: Any, default: str) -> str:
    if not isinstance(body, Mapping):
        return default

    for field in ("message", "msg", "error"):
        value = body.get(field)
        if isinstance(value, str) and value:
            return value

    return default


def _is_bodyless_success(method: str, response: httpx.Response) -> bool:
    return method.upper() == "HEAD" or response.status_code in {201, 202, 204, 205}


def _success_response(response: httpx.Response) -> dict[str, Any]:
    return {
        "status": response.status_code,
        "headers": dict(response.headers),
        "body": None,
    }


def _raise_api_error(response: httpx.Response, body: Any) -> None:
    api_code = _extract_api_error_code(body)
    error_code = _API_ERROR_CODES.get(api_code) or _HTTP_ERROR_CODES.get(
        response.status_code, "api_error"
    )
    retryable = response.status_code == 429 or api_code == "0429"
    message = _extract_error_message(
        body, f"Request failed with status {response.status_code}"
    )
    details: dict[str, Any] = {"httpStatus": response.status_code}

    if api_code is not None:
        details["apiCode"] = api_code

    raise CliError(error_code, message, retryable=retryable, details=details)


def _json_body_or_none(response: httpx.Response, method: str) -> Any | None:
    if not _is_json_response(response):
        return None

    if _is_bodyless_success(method, response) and not response.content:
        return None

    try:
        return response.json()
    except ValueError as exc:
        raise CliError(
            "request_error",
            "Invalid JSON response",
            details={
                "httpStatus": response.status_code,
                "contentType": response.headers.get("content-type", ""),
            },
        ) from exc


def _handle_json_response(response: httpx.Response, method: str) -> dict[str, Any]:
    body = _json_body_or_none(response, method)
    api_code = _extract_api_error_code(body)

    if response.status_code >= 400 or (
        api_code is not None and api_code not in _SUCCESS_API_CODES
    ):
        _raise_api_error(response, body)

    return {
        "status": response.status_code,
        "headers": dict(response.headers),
        "body": body,
    }


def _cleanup_temporary_output(path: Path | None) -> None:
    if path is None:
        return

    try:
        path.unlink(missing_ok=True)
    except OSError:
        pass


def send_request(
    config: ResolvedConfig,
    family: str,
    method: str,
    path: str,
    json_body: Any | None = None,
    query: Mapping[str, str] | Sequence[tuple[str, str]] | None = None,
    files: Any | None = None,
    output_path: str | Path | None = None,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    url = _build_url(base_url_for_family(config, family), path)
    headers = {"Authorization": config.api_key}
    timeout = config.timeout_ms / 1000

    try:
        with httpx.Client(
            transport=transport,
            timeout=timeout,
            headers=headers,
            follow_redirects=True,
        ) as client:
            if output_path is not None:
                with client.stream(
                    method,
                    url,
                    params=query,
                    json=json_body,
                    files=files,
                ) as response:
                    if _is_json_response(response):
                        response.read()
                        return _handle_json_response(response, method)

                    if response.status_code >= 400:
                        response.read()
                        _raise_api_error(response, None)

                    resolved_output = Path(output_path)
                    temporary_output: Path | None = None
                    try:
                        descriptor, temporary_name = mkstemp(
                            dir=str(resolved_output.parent),
                            prefix=f".{resolved_output.name}.",
                            suffix=".tmp",
                        )
                        os.close(descriptor)
                        temporary_output = Path(temporary_name)

                        with temporary_output.open("wb") as handle:
                            for chunk in response.iter_bytes():
                                handle.write(chunk)
                        temporary_output.replace(resolved_output)
                    except OSError as exc:
                        _cleanup_temporary_output(temporary_output)
                        raise CliError(
                            "validation_error",
                            f"Unable to write download output at {resolved_output}",
                            details={"path": str(resolved_output)},
                        ) from exc
                    except Exception:
                        _cleanup_temporary_output(temporary_output)
                        raise

                    return {
                        "status": response.status_code,
                        "headers": dict(response.headers),
                        "outputPath": str(resolved_output),
                    }

            response = client.request(
                method,
                url,
                params=query,
                json=json_body,
                files=files,
            )
    except httpx.TimeoutException as exc:
        raise CliError(
            "timeout",
            "Request timed out",
            retryable=True,
            details={"timeoutMs": config.timeout_ms},
        ) from exc
    except httpx.RequestError as exc:
        raise CliError(
            "request_error",
            "Request failed",
            retryable=False,
            details={"reason": str(exc)},
        ) from exc

    if _is_json_response(response):
        return _handle_json_response(response, method)

    if response.status_code >= 400:
        _raise_api_error(response, None)

    if _is_bodyless_success(method, response) and not response.content:
        return _success_response(response)

    raise CliError(
        "validation_error",
        "Binary response requires --output",
        details={"httpStatus": response.status_code},
    )
