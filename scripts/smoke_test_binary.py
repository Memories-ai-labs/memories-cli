from __future__ import annotations

import argparse
import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


def _run_binary(
    binary: Path, *args: str, env: dict[str, str]
) -> subprocess.CompletedProcess[str]:
    run_env = env.copy()
    run_env.pop("PYTHONPATH", None)
    return subprocess.run(
        [str(binary), *args],
        capture_output=True,
        text=True,
        check=False,
        env=run_env,
    )


def _parse_json(stream: str) -> Any:
    return json.loads(stream)


def _assert(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


class _RecordingHandler(BaseHTTPRequestHandler):
    records: list[dict[str, Any]] = []

    def do_GET(self) -> None:  # noqa: N802
        self._record_and_respond()

    def do_POST(self) -> None:  # noqa: N802
        self._record_and_respond()

    def log_message(self, format: str, *args: object) -> None:
        del format, args

    def _record_and_respond(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        record = {
            "method": self.command,
            "path": self.path,
            "headers": dict(self.headers.items()),
            "body": body.decode("utf-8") if body else "",
        }
        type(self).records.append(record)

        if self.path.startswith("/serve/api/v1/get_video_ids_by_task_id"):
            payload = {"code": "0000", "data": {"videos": [{"video_no": "video-123"}]}}
        elif self.path == "/serve/api/v2/transcriptions/sync-generate-audio":
            payload = {"code": "0000", "data": {"items": [{"text": "ok"}]}}
        else:
            payload = {"code": "0000", "data": {}}

        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def _start_server() -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    _RecordingHandler.records = []
    server = ThreadingHTTPServer(("127.0.0.1", 0), _RecordingHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address
    return server, thread, f"http://{host}:{port}"


def _base_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("MEMORIES_API_KEY", None)
    env.pop("MEMORIES_AI_API_KEY", None)
    env.pop("MEMORIES_V1_BASE_URL", None)
    env.pop("MEMORIES_V2_BASE_URL", None)
    env.pop("MEMORIES_TIMEOUT_MS", None)
    return env


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve()

    help_result = _run_binary(binary, "--help", env=_base_env())
    _assert(help_result.returncode == 0, help_result.stderr or help_result.stdout)
    _assert("usage: memories" in help_result.stdout, help_result.stdout)
    _assert("v1" in help_result.stdout, help_result.stdout)
    _assert("v2" in help_result.stdout, help_result.stdout)
    _assert("raw" in help_result.stdout, help_result.stdout)

    v2_help_result = _run_binary(binary, "v2", "--help", env=_base_env())
    _assert(
        v2_help_result.returncode == 0, v2_help_result.stderr or v2_help_result.stdout
    )
    _assert("transcribe" in v2_help_result.stdout, v2_help_result.stdout)
    _assert("social" in v2_help_result.stdout, v2_help_result.stdout)

    missing_key_result = _run_binary(
        binary,
        "v1",
        "videos-by-task-id",
        "--task-id",
        "task-123",
        env=_base_env(),
    )
    _assert(missing_key_result.returncode != 0, missing_key_result.stdout)
    missing_key_error = _parse_json(missing_key_result.stderr)
    _assert(
        missing_key_error["error"]["code"] == "config_error", missing_key_result.stderr
    )

    server, thread, server_url = _start_server()
    try:
        env_override = _base_env()
        env_override["MEMORIES_API_KEY"] = "env-key"
        env_override["MEMORIES_V1_BASE_URL"] = server_url
        v1_result = _run_binary(
            binary,
            "v1",
            "videos-by-task-id",
            "--task-id",
            "task-123",
            env=env_override,
        )
        _assert(v1_result.returncode == 0, v1_result.stderr or v1_result.stdout)

        env_override["MEMORIES_V2_BASE_URL"] = f"{server_url}/serve/api/v2"
        v2_result = _run_binary(
            binary,
            "v2",
            "transcribe",
            "sync-audio",
            "--asset-id",
            "asset-123",
            env=env_override,
        )
        _assert(v2_result.returncode == 0, v2_result.stderr or v2_result.stdout)

        with tempfile.TemporaryDirectory(prefix="memories-home-") as temp_home:
            home_dir = Path(temp_home)
            config_path = home_dir / ".openclaw" / "memories" / "config.json"
            config_path.parent.mkdir(parents=True, exist_ok=True)
            config_path.write_text(
                json.dumps(
                    {
                        "api_key": "file-key",
                        "v1_base_url": server_url,
                    }
                ),
                encoding="utf-8",
            )
            file_env = _base_env()
            file_env["HOME"] = str(home_dir)
            file_result = _run_binary(
                binary,
                "v1",
                "videos-by-task-id",
                "--task-id",
                "task-file",
                env=file_env,
            )
            _assert(
                file_result.returncode == 0, file_result.stderr or file_result.stdout
            )
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()

    records = list(_RecordingHandler.records)
    _assert(len(records) >= 3, str(records))
    _assert(records[0]["headers"].get("Authorization") == "env-key", str(records[0]))
    _assert(
        records[1]["path"] == "/serve/api/v2/transcriptions/sync-generate-audio",
        str(records[1]),
    )
    _assert(records[1]["headers"].get("Authorization") == "env-key", str(records[1]))
    _assert(records[1]["body"] == '{"asset_id":"asset-123"}', str(records[1]))
    _assert(records[2]["headers"].get("Authorization") == "file-key", str(records[2]))

    print(json.dumps({"ok": True, "binary": str(binary)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
