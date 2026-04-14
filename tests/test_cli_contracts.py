from __future__ import annotations

import json

import httpx
import pytest

import memories_cli.cli as cli_module
from memories_cli.cli import main
from memories_cli.config import ResolvedConfig


def make_config() -> ResolvedConfig:
    return ResolvedConfig(
        api_key="sk-test",
        v1_base_url="https://api.memories.ai",
        v2_base_url="https://mavi-backend.memories.ai/serve/api/v2",
        timeout_ms=30000,
    )


def test_main_writes_structured_auth_errors_to_stderr(capsys) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"message": "Unauthorized"})

    exit_code = main(
        [
            "raw",
            "request",
            "--family",
            "v1",
            "--method",
            "GET",
            "--path",
            "/serve/api/v1/get_video_transcription",
        ],
        config_override=make_config(),
        transport=httpx.MockTransport(handler),
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.err)

    assert exit_code != 0
    assert captured.out == ""
    assert payload["ok"] is False
    assert payload["error"]["code"] == "auth_error"
    assert payload["error"]["details"]["httpStatus"] == 401


def test_main_reports_validation_errors_for_incomplete_download_command(capsys) -> None:
    exit_code = main(["v1", "download"], config_override=make_config())

    captured = capsys.readouterr()
    payload = json.loads(captured.err)

    assert exit_code != 0
    assert captured.out == ""
    assert payload["ok"] is False
    assert payload["error"]["code"] == "validation_error"
    assert "required" in payload["error"]["message"]


def test_main_reports_download_validation_errors_without_config(
    capsys, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MEMORIES_API_KEY", raising=False)
    monkeypatch.delenv("MEMORIES_AI_API_KEY", raising=False)
    monkeypatch.setattr(cli_module, "load_file_config", lambda: {})

    exit_code = main(["v1", "download"])

    captured = capsys.readouterr()
    payload = json.loads(captured.err)

    assert exit_code != 0
    assert captured.out == ""
    assert payload["ok"] is False
    assert payload["error"]["code"] == "validation_error"
    assert "required" in payload["error"]["message"]


def test_main_reports_unexpected_failures_as_request_errors(capsys) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        raise RuntimeError("boom")

    exit_code = main(
        [
            "raw",
            "request",
            "--family",
            "v1",
            "--method",
            "GET",
            "--path",
            "/serve/api/v1/get_video_transcription",
        ],
        config_override=make_config(),
        transport=httpx.MockTransport(handler),
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.err)

    assert exit_code != 0
    assert payload["ok"] is False
    assert payload["error"]["code"] == "request_error"


def test_main_returns_zero_and_keeps_stderr_clean_on_success(capsys) -> None:
    def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"videoId": "vid-123"})

    exit_code = main(
        [
            "raw",
            "request",
            "--family",
            "v1",
            "--method",
            "GET",
            "--path",
            "/serve/api/v1/get_video_transcription",
        ],
        config_override=make_config(),
        transport=httpx.MockTransport(handler),
    )

    captured = capsys.readouterr()
    payload = json.loads(captured.out)

    assert exit_code == 0
    assert captured.err == ""
    assert payload["ok"] is True
    assert payload["command"] == "raw-request"
