from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from memories_cli.config import ResolvedConfig
from memories_cli.errors import CliError
from memories_cli.http import send_request


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def test_send_request_uses_raw_api_key_authorization_header() -> None:
    seen_headers: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers["authorization"] = request.headers["Authorization"]
        return httpx.Response(200, json={"videoId": "vid-123"})

    result = send_request(
        make_config(),
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_transcription",
        transport=httpx.MockTransport(handler),
    )

    assert seen_headers["authorization"] == "sk-test"
    assert result["body"] == {"videoId": "vid-123"}


def test_send_request_preserves_repeated_query_parameters() -> None:
    seen_query: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_query.extend(request.url.params.multi_items())
        return httpx.Response(200, json={"ok": True})

    send_request(
        make_config(),
        family="v1",
        method="GET",
        path="/serve/api/v1/get_video_transcription",
        query=[("video_id", "vid-123"), ("tag", "one"), ("tag", "two")],
        transport=httpx.MockTransport(handler),
    )

    assert seen_query == [
        ("video_id", "vid-123"),
        ("tag", "one"),
        ("tag", "two"),
    ]


@pytest.mark.parametrize(
    ("method", "response"),
    [
        pytest.param("POST", httpx.Response(201), id="201-created"),
        pytest.param(
            "POST",
            httpx.Response(202, headers={"content-type": "application/json"}),
            id="202-accepted-json-header",
        ),
        pytest.param("HEAD", httpx.Response(200), id="head-200"),
    ],
)
def test_send_request_accepts_empty_body_success_responses(
    method: str, response: httpx.Response
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == method
        return response

    result = send_request(
        make_config(),
        family="v1",
        method=method,
        path="/serve/api/v1/get_video_transcription",
        transport=httpx.MockTransport(handler),
    )

    assert result == {
        "status": response.status_code,
        "headers": dict(response.headers),
        "body": None,
    }


def test_send_request_requires_output_path_for_binary_response() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"binary-data",
            headers={"content-type": "application/octet-stream"},
        )

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "validation_error"


def test_send_request_maps_request_layer_failures_to_request_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("dns failed", request=request)

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "request_error"
    assert exc_info.value.retryable is False
    assert "dns failed" in exc_info.value.details["reason"]


@pytest.mark.parametrize(
    ("response", "expected_api_code"),
    [
        (httpx.Response(401, json={"message": "Unauthorized"}), None),
        (httpx.Response(403, json={"message": "Forbidden"}), None),
        (httpx.Response(200, json={"code": "0401", "message": "Unauthorized"}), "0401"),
    ],
)
def test_send_request_maps_auth_failures(
    response: httpx.Response, expected_api_code: str | None
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return response

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "auth_error"
    assert exc_info.value.details["httpStatus"] == response.status_code
    assert exc_info.value.details.get("apiCode") == expected_api_code


def test_send_request_follows_redirects_for_binary_downloads(tmp_path: Path) -> None:
    output_path = tmp_path / "download.bin"
    seen_paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen_paths.append(request.url.path)
        if request.url.path == "/serve/api/v1/download_video":
            return httpx.Response(
                302,
                content=b"redirect-body",
                headers={"location": "/files/demo.bin"},
            )

        assert request.url.path == "/files/demo.bin"
        return httpx.Response(
            200,
            content=b"final-binary",
            headers={"content-type": "application/octet-stream"},
        )

    result = send_request(
        make_config(),
        family="v1",
        method="GET",
        path="/serve/api/v1/download_video",
        output_path=output_path,
        transport=httpx.MockTransport(handler),
    )

    assert seen_paths == ["/serve/api/v1/download_video", "/files/demo.bin"]
    assert result["status"] == 200
    assert output_path.read_bytes() == b"final-binary"


def test_send_request_maps_http_404_to_not_found() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(404, json={"message": "Missing"})

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "not_found"
    assert exc_info.value.details["httpStatus"] == 404


@pytest.mark.parametrize(
    ("response", "expected_api_code"),
    [
        (httpx.Response(429, json={"message": "Slow down"}), None),
        (httpx.Response(200, json={"code": "0429", "message": "Slow down"}), "0429"),
    ],
)
def test_send_request_marks_rate_limits_as_retryable(
    response: httpx.Response, expected_api_code: str | None
) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return response

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "api_error"
    assert exc_info.value.retryable is True
    assert exc_info.value.details["httpStatus"] == response.status_code
    assert exc_info.value.details.get("apiCode") == expected_api_code


def test_send_request_raises_api_error_for_non_success_json_body() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "0500", "message": "Server error"})

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "api_error"
    assert exc_info.value.retryable is False
    assert exc_info.value.details["httpStatus"] == 200
    assert exc_info.value.details["apiCode"] == "0500"


def test_send_request_accepts_numeric_200_api_code_as_success() -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200, json={"code": 200, "msg": "success", "data": {"ok": True}}
        )

    result = send_request(
        make_config(),
        family="v2",
        method="POST",
        path="/youtube/video/transcript",
        transport=httpx.MockTransport(handler),
    )

    assert result["status"] == 200
    assert result["body"] == {"code": 200, "msg": "success", "data": {"ok": True}}


@pytest.mark.parametrize(
    "content",
    [b"", b"not-json"],
)
def test_send_request_rejects_malformed_json_responses(content: bytes) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=content,
            headers={"content-type": "application/json"},
        )

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/get_video_transcription",
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "request_error"
    assert exc_info.value.details["httpStatus"] == 200
    assert exc_info.value.details["contentType"] == "application/json"


def test_send_request_raises_api_error_for_json_download_failure(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "download.bin"

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"code": "0401", "message": "Unauthorized"},
            headers={"content-type": "application/json"},
        )

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/download_video",
            output_path=output_path,
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "auth_error"
    assert exc_info.value.details["apiCode"] == "0401"
    assert not output_path.exists()


def test_send_request_maps_download_output_write_failures_to_validation_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_path = tmp_path / "download.bin"
    original_open = Path.open

    def failing_open(self: Path, *args: object, **kwargs: object):
        mode = args[0] if args else kwargs.get("mode")
        if self.parent == tmp_path and self != output_path and mode == "wb":
            raise OSError("disk full")
        return original_open(self, *args, **kwargs)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"binary-data",
            headers={"content-type": "application/octet-stream"},
        )

    monkeypatch.setattr(Path, "open", failing_open)

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/download_video",
            output_path=output_path,
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "validation_error"
    assert exc_info.value.message == f"Unable to write download output at {output_path}"
    assert exc_info.value.details == {"path": str(output_path)}
    assert list(tmp_path.iterdir()) == []


def test_send_request_removes_partial_temp_file_after_stream_failure(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "download.bin"

    class FailingStream(httpx.SyncByteStream):
        def __iter__(self):
            yield b"partial"
            raise httpx.ReadError("stream broke")

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            stream=FailingStream(),
            headers={"content-type": "application/octet-stream"},
        )

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/download_video",
            output_path=output_path,
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "request_error"
    assert "stream broke" in exc_info.value.details["reason"]
    assert not output_path.exists()
    assert list(tmp_path.iterdir()) == []


def test_send_request_removes_partial_download_file_after_midstream_write_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_path = tmp_path / "download.bin"
    original_open = Path.open

    class FailingWriter:
        def __init__(self, path: Path) -> None:
            self._handle = original_open(path, "wb")

        def __enter__(self) -> "FailingWriter":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            self._handle.close()

        def write(self, data: bytes) -> int:
            self._handle.write(data[:4])
            self._handle.flush()
            raise OSError("disk full")

    def failing_open(self: Path, *args: object, **kwargs: object):
        mode = args[0] if args else kwargs.get("mode")
        if self.parent == tmp_path and self != output_path and mode == "wb":
            return FailingWriter(self)
        return original_open(self, *args, **kwargs)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"binary-data",
            headers={"content-type": "application/octet-stream"},
        )

    monkeypatch.setattr(Path, "open", failing_open)

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/download_video",
            output_path=output_path,
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "validation_error"
    assert exc_info.value.message == f"Unable to write download output at {output_path}"
    assert exc_info.value.details == {"path": str(output_path)}
    assert not output_path.exists()
    assert list(tmp_path.iterdir()) == []


def test_send_request_preserves_existing_destination_file_on_write_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    output_path = tmp_path / "download.bin"
    output_path.write_bytes(b"existing-data")
    original_open = Path.open

    class FailingWriter:
        def __init__(self, path: Path) -> None:
            self._handle = original_open(path, "wb")

        def __enter__(self) -> "FailingWriter":
            return self

        def __exit__(self, exc_type, exc, tb) -> None:
            self._handle.close()

        def write(self, data: bytes) -> int:
            self._handle.write(data[:4])
            self._handle.flush()
            raise OSError("disk full")

    def failing_open(self: Path, *args: object, **kwargs: object):
        mode = args[0] if args else kwargs.get("mode")
        if self.parent == tmp_path and self != output_path and mode == "wb":
            return FailingWriter(self)
        return original_open(self, *args, **kwargs)

    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            content=b"binary-data",
            headers={"content-type": "application/octet-stream"},
        )

    monkeypatch.setattr(Path, "open", failing_open)

    with pytest.raises(CliError) as exc_info:
        send_request(
            make_config(),
            family="v1",
            method="GET",
            path="/serve/api/v1/download_video",
            output_path=output_path,
            transport=httpx.MockTransport(handler),
        )

    assert exc_info.value.code == "validation_error"
    assert exc_info.value.message == f"Unable to write download output at {output_path}"
    assert exc_info.value.details == {"path": str(output_path)}
    assert output_path.read_bytes() == b"existing-data"
    assert list(tmp_path.iterdir()) == [output_path]
